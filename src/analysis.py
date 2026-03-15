from __future__ import annotations

import math
import re
from collections import Counter
from datetime import datetime, timedelta, timezone

from src.models import ContentItem

STOPWORDS = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "to",
    "of",
    "in",
    "for",
    "is",
    "are",
    "on",
    "with",
    "this",
    "that",
    "you",
    "your",
    "will",
    "how",
    "why",
    "what",
    "from",
    "about",
    "vs",
    "after",
    "before",
    "at",
    "but",
    "can",
    "just",
    "into",
    "over",
    "under",
    "has",
    "have",
    "had",
    "out",
    "not",
    "than",
    "more",
    "less",
    "new",
    "now",
    "today",
    "tomorrow",
    "big",
    "huge",
    "top",
    "best",
    "worst",
    "five",
    "three",
    "two",
    "one",
}

CRYPTO_PRIORITY_TOPICS = {
    "bitcoin",
    "ethereum",
    "solana",
    "xrp",
    "dogecoin",
    "altcoin",
    "altcoins",
    "stablecoin",
    "stablecoins",
    "etf",
    "defi",
    "nft",
    "layer2",
    "l2",
    "meme",
    "memecoin",
    "airdrop",
    "staking",
    "yield",
    "halving",
    "bullrun",
    "bearmarket",
    "regulation",
    "sec",
    "blackrock",
    "whale",
    "onchain",
    "blockchain",
}

TOPIC_ALIASES: dict[str, str] = {
    "etfs": "etf",
    "stablecoins": "stablecoin",
    "altcoins": "altcoin",
    "tokens": "token",
    "memecoins": "memecoin",
    "bull": "bullrun",
    "bear": "bearmarket",
    "crypto": "bitcoin",  # treat bare 'crypto' as bitcoin signal
}

NARRATIVE_KEYWORDS = {
    "warning": {"crash", "risk", "warning", "ban", "scam", "avoid", "liquidation"},
    "opportunity": {"buy", "undervalued", "opportunity", "next", "100x", "breakout"},
    "explainer": {"explained", "guide", "beginner", "step", "learn", "what", "how"},
    "prediction": {"prediction", "target", "soon", "bull", "bear", "next"},
}

CRYPTO_RELEVANCE_KEYWORDS = {
    "bitcoin",
    "btc",
    "crypto",
    "ethereum",
    "eth",
    "solana",
    "xrp",
    "blockchain",
    "web3",
    "defi",
    "airdrop",
    "stablecoin",
    "altcoin",
    "nft",
    "memecoin",
    "onchain",
    "etf",
    "regulation",
    "sec",
}

TREND_WINDOW_DAYS = 14
DEDUP_COSINE_THRESHOLD = 0.86


def analyze_patterns(items: list[ContentItem]) -> dict:
    if not items:
        return {
            "counts_by_source": {},
            "analysis_method": {},
            "top_topics": [],
            "top_hooks": [],
            "viral_hook_patterns": [],
            "storytelling_structures": [],
            "topic_trends": [],
            "narrative_patterns": [],
            "sample_titles": [],
        }

    recent_items = filter_recent_items(items, days=TREND_WINDOW_DAYS)
    window_items = recent_items or items
    deduped_items, removed_duplicates = deduplicate_items(window_items)

    filtered = filter_high_engagement(deduped_items)
    source_stats = build_source_stats(deduped_items)
    filtered_sorted = sorted(
        filtered,
        key=lambda i: normalized_engagement_score(i, source_stats),
        reverse=True,
    )
    titles = [i.title.strip() for i in filtered if i.title.strip()]

    topic_counts = Counter()
    hook_counts = Counter()
    hook_pattern_counts = Counter()
    structure_counts = Counter()
    narrative_counts = Counter()

    for title in titles:
        topic_counts.update(extract_topic_tokens(title))
        hook_counts.update([extract_hook(title)])
        hook_pattern_counts.update([extract_hook_pattern(title)])
        structure_counts.update([extract_storytelling_structure(title)])
        narrative_counts.update(detect_narrative(title))

    counts_by_source = Counter(i.source for i in filtered)
    top_topics = [w for w, _ in topic_counts.most_common(15)]

    if not top_topics:
        top_topics = ["bitcoin", "ethereum", "etf", "altcoin", "regulation"]

    return {
        "analysis_method": {
            "topic_detection": "keyword extraction with crypto-priority aliases",
            "hook_detection": "rule-based viral hook pattern extraction",
            "narrative_detection": "keyword narrative classification",
            "deduplication": f"cosine similarity filtering on title tokens (threshold={DEDUP_COSINE_THRESHOLD})",
            "engagement_normalization": "per-source normalized weighted engagement",
            "trend_window_days": TREND_WINDOW_DAYS,
            "future_improvements": [
                "Hook detection: embedding clustering for more robust semantic hook families",
                "Topic detection: BERTopic or sentence-transformers clustering for richer emergent themes",
            ],
            "demo_notes": [
                "Twitter engagement can appear lower because API rate limits required a scraping/RSS fallback path in this demo setup.",
            ],
        },
        "counts_by_source": dict(counts_by_source),
        "engagement_filtering": {
            "method": "weighted engagement score",
            "formula": "normalize_by_source(likes*1 + comments*2 + shares_or_retweets*3 + views*0.1) + crypto_relevance_gate",
            "retained_items": len(filtered),
            "windowed_items": len(window_items),
            "deduped_items": len(deduped_items),
            "duplicates_removed": removed_duplicates,
        },
        "top_topics": top_topics,
        "topic_trends": [{"topic": t, "mentions": c} for t, c in topic_counts.most_common(10)],
        "top_hooks": [h for h, _ in hook_counts.most_common(12)],
        "viral_hook_patterns": [h for h, _ in hook_pattern_counts.most_common(10)],
        "storytelling_structures": [s for s, _ in structure_counts.most_common(8)],
        "narrative_patterns": [n for n, _ in narrative_counts.most_common(6)],
        "sample_titles": titles[:20],
        "top_viral_examples": [
            {
                "source": item.source,
                "title": item.title,
                "url": item.url,
                "engagement_score": round(engagement_score(item), 1),
                "normalized_engagement": round(normalized_engagement_score(item, source_stats), 3),
            }
            for item in filtered_sorted[:10]
        ],
    }


def filter_high_engagement(items: list[ContentItem], percentile: float = 0.65) -> list[ContentItem]:
    source_stats = build_source_stats(items)
    by_source: dict[str, list[ContentItem]] = {}
    for item in items:
        by_source.setdefault(item.source, []).append(item)

    kept: list[ContentItem] = []
    for source_items in by_source.values():
        if not source_items:
            continue

        scores = sorted(normalized_engagement_score(i, source_stats) for i in source_items)
        idx = max(0, min(len(scores) - 1, int(len(scores) * percentile) - 1))
        threshold = scores[idx]

        kept.extend([i for i in source_items if normalized_engagement_score(i, source_stats) >= threshold])

    # Keep the strongest signals overall, bounded for predictable model context.
    kept = sorted(kept, key=lambda i: normalized_engagement_score(i, source_stats), reverse=True)[:50]

    crypto_kept = [i for i in kept if is_crypto_relevant(i)]
    if crypto_kept:
        return crypto_kept
    return kept


def filter_recent_items(items: list[ContentItem], days: int = TREND_WINDOW_DAYS) -> list[ContentItem]:
    if days <= 0:
        return items

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    recent: list[ContentItem] = []
    for item in items:
        created_at = item.created_at
        if created_at is None:
            continue
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        if created_at >= cutoff:
            recent.append(item)
    return recent


def deduplicate_items(items: list[ContentItem], threshold: float = DEDUP_COSINE_THRESHOLD) -> tuple[list[ContentItem], int]:
    kept: list[ContentItem] = []
    removed = 0
    seen_urls: set[str] = set()
    token_vectors: list[Counter[str]] = []

    sorted_items = sorted(items, key=engagement_score, reverse=True)
    for item in sorted_items:
        url = (item.url or "").strip()
        if url and url in seen_urls:
            removed += 1
            continue

        vector = _title_token_vector(item.title)
        is_duplicate = False
        for existing_vector in token_vectors:
            if cosine_similarity(vector, existing_vector) >= threshold:
                is_duplicate = True
                break

        if is_duplicate:
            removed += 1
            continue

        kept.append(item)
        token_vectors.append(vector)
        if url:
            seen_urls.add(url)

    return kept, removed


def _title_token_vector(title: str) -> Counter[str]:
    tokens = re.findall(r"[a-z0-9]+", (title or "").lower())
    clean_tokens = [token for token in tokens if token not in STOPWORDS and len(token) >= 3]
    return Counter(clean_tokens)


def cosine_similarity(a: Counter[str], b: Counter[str]) -> float:
    if not a or not b:
        return 0.0

    common = set(a.keys()) & set(b.keys())
    dot = sum(a[token] * b[token] for token in common)
    norm_a = math.sqrt(sum(value * value for value in a.values()))
    norm_b = math.sqrt(sum(value * value for value in b.values()))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def build_source_stats(items: list[ContentItem]) -> dict[str, float]:
    by_source: dict[str, list[float]] = {}
    for item in items:
        by_source.setdefault(item.source, []).append(engagement_score(item))

    stats: dict[str, float] = {}
    for source, scores in by_source.items():
        if not scores:
            stats[source] = 1.0
            continue
        scores = sorted(scores)
        idx = max(0, min(len(scores) - 1, int(len(scores) * 0.9) - 1))
        p90 = scores[idx]
        stats[source] = max(1.0, p90)
    return stats


def normalized_engagement_score(item: ContentItem, source_stats: dict[str, float]) -> float:
    raw = engagement_score(item)
    scale = source_stats.get(item.source, 1.0)
    return raw / max(1.0, scale)


def is_crypto_relevant(item: ContentItem) -> bool:
    title = str(item.title or "")
    summary = str((item.meta or {}).get("summary") or "")
    publisher = str((item.meta or {}).get("publisher") or "")
    text = f"{title} {summary} {publisher}".lower()

    for keyword in CRYPTO_RELEVANCE_KEYWORDS:
        if re.search(rf"\b{re.escape(keyword)}\b", text):
            return True
    return False


def engagement_score(item: ContentItem) -> float:
    meta = item.meta or {}
    likes = _to_float(meta.get("likes"))
    comments = _to_float(meta.get("comments") or meta.get("num_comments") or meta.get("replies"))
    shares = _to_float(meta.get("shares") or meta.get("retweets"))
    views = _to_float(meta.get("views") or _parse_metric_text(meta.get("views_text")))

    weighted = likes * 1.0 + comments * 2.0 + shares * 3.0 + views * 0.1
    # Keep previous engagement proxy as a backstop so RSS/fallback entries still rank.
    return max(weighted, float(item.engagement or 0))


def _to_float(value: object) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        return _parse_metric_text(value)
    return 0.0


def _parse_metric_text(value: object) -> float:
    text = str(value or "").strip().lower().replace(",", "")
    match = re.search(r"(\d+(?:\.\d+)?)\s*([kmb])?", text)
    if not match:
        return 0.0
    base = float(match.group(1))
    suffix = match.group(2)
    mult = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000}.get(suffix, 1)
    return base * mult


def extract_hook_pattern(title: str) -> str:
    title = title.strip().lower()
    if not title:
        return "untitled"

    canonical_patterns = [
        "stop scrolling",
        "this just happened",
        "nobody is talking about",
        "nobody told retail",
        "90% of traders will miss",
        "the truth about",
        "thread",
        "breaking",
        "warning",
    ]
    for pattern in canonical_patterns:
        if pattern in title:
            return pattern

    if any(k in title for k in ["warning", "crash", "risk", "liquidation"]):
        return "warning alert"
    if any(k in title for k in ["truth", "real reason", "actually", "behind"]):
        return "truth reveal"
    if any(ch.isdigit() for ch in title):
        return "number-led hook"
    if any(k in title for k in ["how", "guide", "explained", "what is", "beginner"]):
        return "explainer hook"
    if any(k in title for k in ["why", "because"]):
        return "why-this-matters"

    if ":" in title:
        prefix = title.split(":", 1)[0].strip()
    elif "-" in title:
        prefix = title.split("-", 1)[0].strip()
    else:
        words = title.split()
        prefix = " ".join(words[:3]).strip()

    prefix = re.sub(r"[^a-z0-9\s]", "", prefix)
    return prefix or "untitled"


def extract_storytelling_structure(title: str) -> str:
    lower = title.lower()
    if "?" in lower:
        return "question-led"
    if any(k in lower for k in ["vs", "versus"]):
        return "comparison"
    if any(k in lower for k in ["why", "because"]):
        return "why-analysis"
    if any(k in lower for k in ["how", "guide", "explained", "what is", "beginner"]):
        return "explainer"
    if any(k in lower for k in ["warning", "risk", "avoid", "crash", "liquidation"]):
        return "risk-alert"
    if any(ch.isdigit() for ch in lower):
        return "number-led"
    return "news-reaction"


def extract_topic_tokens(text: str) -> list[str]:
    words = re.findall(r"[a-zA-Z0-9]+", text.lower())
    topics: list[str] = []

    for raw in words:
        alias = TOPIC_ALIASES.get(raw)
        token = alias if alias is not None else raw

        if token in STOPWORDS:
            continue
        if len(token) < 3:
            continue
        if token.isdigit() or re.fullmatch(r"20\d{2}", token):
            continue
        if not re.fullmatch(r"[a-z0-9]+", token):
            continue

        if token in CRYPTO_PRIORITY_TOPICS:
            topics.append(token)
            continue

        # Keep compound domain words (e.g. 'uniswap', 'blockchain', 'trustwallet')
        # but NOT bare suffix words like 'swap', 'token', 'chain', 'coin', 'wallet'.
        _DOMAIN_SUFFIXES = ("coin", "chain", "swap", "token", "wallet", "mining")
        for _sfx in _DOMAIN_SUFFIXES:
            if token.endswith(_sfx) and len(token) > len(_sfx):
                topics.append(token)
                break

    return topics


def extract_hook(text: str) -> str:
    words = text.strip().split()
    hook = " ".join(words[:8]).strip()
    return hook + ("..." if len(words) > 8 else "")


def detect_narrative(text: str) -> list[str]:
    lower = text.lower()
    found: list[str] = []
    for narrative, keywords in NARRATIVE_KEYWORDS.items():
        if any(k in lower for k in keywords):
            found.append(narrative)

    return found or ["general"]
