from __future__ import annotations

import difflib
import json
import re
from typing import Any

from src.models import Idea
from src.utils import sanitize_title_text

CURATED_TOPICS = {
    "bitcoin",
    "ethereum",
    "solana",
    "stablecoin",
    "usdc",
    "usdt",
    "xrp",
    "shib",
    "dogecoin",
    "blockchain",
    "etf",
    "regulation",
    "defi",
    "nft",
    "altcoin",
    "blackrock",
    "moonpay",
    "ledger",
    "staking",
    "yield",
    "airdrop",
    "rwa",
    "layer2",
    "memecoin",
    "crypto",
}

FINAL_OUTPUT_TOPICS = {
    "bitcoin",
    "ethereum",
    "solana",
    "stablecoin",
    "usdc",
    "usdt",
    "xrp",
    "shib",
    "blockchain",
    "etf",
    "regulation",
    "defi",
    "altcoin",
    "blackrock",
}

TOPIC_ALIASES = {
    "btc": "bitcoin",
    "eth": "ethereum",
    "ether": "ethereum",
    "ethereuem": "ethereum",
    "ethereum": "ethereum",
    "shiba": "shib",
    "sanction": "regulation",
    "sanctions": "regulation",
    "sec": "regulation",
    "policy": "regulation",
    "policies": "regulation",
    "coin": "crypto",
    "coins": "crypto",
    "coindesk": "crypto",
}

LOW_SIGNAL_TOPICS = {
    "agent",
    "agents",
    "coin",
    "coins",
    "index",
    "investor",
    "investors",
    "finance",
    "market",
    "news",
    "article",
    "company",
    "performance",
    "update",
    "sanction",
    "sanctions",
    "trump",
    "northkorea",
    "coindesk",
}

HOOK_NOISE_PATTERNS = [
    r"https?://",
    r"www\.",
    r"\b\S+\.(?:com|io|co|org|net)\S*",
    r"\{[^}]*\}",
    r"\bmarket pulse\b",
    r"\bprice update\b",
    r"\bcrypto update\b",
    r"\bhow(?:'| i)?s your crypto today\b",
    r"\bmarketswithetnow\b",
]

HOOK_STOPWORDS = {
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
    "your",
    "what",
    "when",
    "from",
    "into",
    "just",
    "will",
    "today",
    "thread",
}


def _log(message: str) -> None:
    print(f"[generator] {message}", flush=True)


def generate_ideas(context: dict, model: str = "llama3.2") -> list[Idea]:
    _log(f"Starting idea generation with model={model!r}")
    _log(
        "Generation context: "
        f"sample_titles={len(context.get('sample_titles', []))}, "
        f"top_topics={len(context.get('top_topics', []))}, "
        f"sources={list((context.get('items_by_source') or {}).keys())}"
    )
    llm_result = _generate_with_ollama(context, model=model)
    if llm_result:
        finalized = _finalize_ideas(llm_result, context, include_backup_pool=True)
        _log(f"Returning {len(finalized)} Ollama-backed ideas")
        return finalized
    _log("Falling back to deterministic idea generation")
    return _finalize_ideas(_generate_fallback(context), context, include_backup_pool=False)


def _generate_with_ollama(context: dict, model: str) -> list[Idea] | None:
    try:
        import ollama
    except Exception:
        _log("Ollama package unavailable; skipping local LLM generation")
        return None

    sample_titles = context.get("sample_titles", [])[:15]
    items_by_source = context.get("items_by_source", {})
    pattern_data = {k: v for k, v in context.items() if k not in {"sample_titles", "items_by_source"}}
    allowed_topics = _allowed_topics(context)[:15]
    _log(
        "Prepared Ollama prompt inputs with "
        f"sample_titles={len(sample_titles)} and "
        f"source_pools={ {source: len(items) for source, items in items_by_source.items()} }"
    )

    prompt = f"""
You are a viral crypto content strategist for India's largest crypto education platform.

REAL collected titles right now:
{json.dumps(sample_titles, indent=2)}

Pattern insights from the same data:
{json.dumps(pattern_data, indent=2)}

Source-indexed items:
{json.dumps(items_by_source, indent=2)}

Preferred crypto topics:
{json.dumps(allowed_topics, indent=2)}

Generate STRICT JSON:
{{
  "instagram_reels": [{{"hook":"", "topic":"", "angle":""}}],
  "youtube_videos": [{{"hook":"", "topic":"", "angle":""}}],
  "twitter_threads": [{{"hook":"", "topic":"", "angle":""}}]
}}

Rules:
- Exactly 5 instagram_reels, 3 youtube_videos, 3 twitter_threads.
- Every hook must be inspired by a concrete collected title above.
- topic is a single crypto keyword. Prefer the listed crypto topics when possible.
- Avoid generic topics like coin, investor, finance, index, company, article, agent.
- angle must be one clear sentence explaining the content strategy.
- No markdown, no extra text, JSON only.
""".strip()

    try:
        _log("Sending prompt to Ollama")
        response = ollama.chat(
            model=model,
            messages=[{"role": "user", "content": prompt}],
        )
        content = response["message"]["content"]
        payload = json.loads(_extract_json(content))
        ideas = _ideas_from_payload(payload, context)
        _log(f"Ollama returned {len(ideas)} raw ideas")
        return _attach_evidence_to_ideas(ideas, context)
    except Exception as exc:
        _log(f"Ollama generation failed: {exc}")
        return None


def _extract_json(text: str) -> str:
    start = text.find("{")
    if start == -1:
        raise ValueError("No JSON found in model output")

    depth = 0
    in_string = False
    escape = False

    for idx in range(start, len(text)):
        char = text[idx]

        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : idx + 1]

    raise ValueError("No complete JSON object found in model output")


def _ideas_from_payload(payload: dict[str, Any], context: dict) -> list[Idea]:
    ideas: list[Idea] = []
    mapping = [
        ("instagram_reels", "instagram"),
        ("youtube_videos", "youtube"),
        ("twitter_threads", "twitter"),
    ]

    for key, platform in mapping:
        for row in payload.get(key, []):
            raw_hook = _polish_hook(str(row.get("hook", "")).strip())
            raw_angle = str(row.get("angle", "")).strip()
            raw_topic = str(row.get("topic", "")).strip().lower()
            narrative = _infer_narrative(raw_hook, raw_angle)
            normalized_topic = _normalize_topic(raw_topic, context, f"{raw_hook} {raw_angle}")
            ideas.append(
                Idea(
                    platform=platform,
                    hook=raw_hook,
                    topic=normalized_topic,
                    angle=raw_angle or _fallback_angle(normalized_topic, narrative, platform),
                )
            )

    return ideas


def _generate_fallback(context: dict) -> list[Idea]:
    topics = _sanitize_topics(context.get("top_topics") or [])
    _log(f"Fallback generator received {len(topics)} candidate topics")
    if len(topics) < 5:
        defaults = ["bitcoin", "ethereum", "solana", "stablecoin", "etf", "regulation"]
        for item in defaults:
            if item not in topics:
                topics.append(item)

    narratives = context.get("narrative_patterns") or ["opportunity", "explainer", "warning"]
    style_prefixes = _style_prefixes_from_patterns(context.get("viral_hook_patterns") or [])
    _log(
        f"Fallback using narratives={narratives[:3]} and style_prefixes={style_prefixes[:4]}"
    )

    def make(platform: str, count: int, offset: int) -> list[Idea]:
        out: list[Idea] = []
        for i in range(count):
            topic = topics[(i + offset) % len(topics)]
            narrative = narratives[(i + offset) % len(narratives)]
            evidence = _find_evidence(context, platform, topic, i, topic)

            if evidence:
                hook = _hook_from_title(evidence.get("title", ""), platform, i, style_prefixes)
            else:
                hook = _fallback_hook(topic, platform, i)

            angle = _fallback_angle(topic, narrative, platform)
            out.append(
                Idea(
                    platform=platform,
                    hook=hook,
                    topic=topic,
                    angle=angle,
                    script_outline=_script_outline(hook, topic, platform),
                    evidence_source=evidence.get("source") if evidence else None,
                    evidence_title=evidence.get("title") if evidence else None,
                    evidence_url=evidence.get("url") if evidence else None,
                    evidence_summary=_summarize_evidence(evidence) if evidence else None,
                    evidence_metrics=_extract_metrics(evidence) if evidence else None,
                    idea_score=_idea_score(topic, hook, context, evidence),
                )
            )
        return out

    ideas: list[Idea] = []
    ideas.extend(make("instagram", 5, 0))
    ideas.extend(make("youtube", 3, 2))
    ideas.extend(make("twitter", 3, 4))
    _log(f"Fallback generator built {len(ideas)} ideas")
    return ideas


def _source_priority(platform: str) -> list[str]:
    if platform == "youtube":
        return ["youtube", "news", "reddit", "twitter"]
    if platform == "twitter":
        return ["twitter", "reddit", "news", "youtube"]
    return ["twitter", "youtube", "reddit", "news"]


def _find_evidence(
    context: dict,
    platform: str,
    topic: str,
    idx: int,
    reference_text: str = "",
) -> dict | None:
    items_by_source = context.get("items_by_source") or {}
    priorities = _source_priority(platform)

    reference = _clean_title(reference_text)
    topic_candidates: list[tuple[float, int, dict, str]] = []
    fallback_candidates: list[tuple[float, int, dict, str]] = []

    for source_order, source in enumerate(priorities):
        for item in items_by_source.get(source, []):
            title = str(item.get("title", ""))
            score = _score_evidence_candidate(title, item, topic, reference, source_order)
            candidate = (score, -source_order, item, source)
            if _topic_matches_text(title, topic):
                topic_candidates.append(candidate)
            else:
                fallback_candidates.append(candidate)

    if topic_candidates:
        topic_candidates.sort(reverse=True, key=lambda row: (row[0], row[1]))
        chosen = topic_candidates[min(idx, len(topic_candidates) - 1)][2]
        source = topic_candidates[min(idx, len(topic_candidates) - 1)][3]
        _log(
            f"Matched topic-specific evidence for platform={platform}, topic={topic!r}, source={source}"
        )
        return {
            "source": source,
            "title": str(chosen.get("title", "")).strip(),
            "url": str(chosen.get("url", "")).strip(),
            "meta": chosen.get("meta") or {},
            "engagement": chosen.get("engagement"),
        }

    if fallback_candidates:
        fallback_candidates.sort(reverse=True, key=lambda row: (row[0], row[1]))
        chosen = fallback_candidates[min(idx, len(fallback_candidates) - 1)][2]
        source = fallback_candidates[min(idx, len(fallback_candidates) - 1)][3]
        _log(
            f"Using fallback evidence for platform={platform}, topic={topic!r}, source={source}"
        )
        return {
            "source": source,
            "title": str(chosen.get("title", "")).strip(),
            "url": str(chosen.get("url", "")).strip(),
            "meta": chosen.get("meta") or {},
            "engagement": chosen.get("engagement"),
        }

    return None


def _attach_evidence_to_ideas(ideas: list[Idea], context: dict) -> list[Idea]:
    out: list[Idea] = []
    platform_counts: dict[str, int] = {"instagram": 0, "youtube": 0, "twitter": 0}
    style_prefixes = _style_prefixes_from_patterns(context.get("viral_hook_patterns") or [])
    attached_count = 0

    for idea in ideas:
        idea.topic = _normalize_topic(idea.topic, context, f"{idea.hook} {idea.angle}")
        idx = platform_counts.get(idea.platform, 0)
        evidence = _find_evidence(
            context,
            idea.platform,
            idea.topic.lower(),
            idx,
            f"{idea.hook} {idea.angle}",
        )
        platform_counts[idea.platform] = idx + 1

        if evidence:
            idea.evidence_source = evidence.get("source")
            idea.evidence_title = evidence.get("title")
            idea.evidence_url = evidence.get("url")
            idea.evidence_summary = _summarize_evidence(evidence)
            idea.evidence_metrics = _extract_metrics(evidence)
            attached_count += 1
            idea.topic = _normalize_topic(
                idea.topic,
                context,
                f"{idea.hook} {idea.angle} {idea.evidence_title or ''}",
            )

            if _is_unfinished_hook(idea.hook) or _is_low_quality_hook(idea.hook):
                idea.hook = _hook_from_title(str(evidence.get("title") or ""), idea.platform, idx, style_prefixes)
        else:
            idea.hook = _polish_hook(idea.hook)
        if _is_low_quality_hook(idea.hook):
            idea.hook = _fallback_hook(idea.topic, idea.platform, idx)
        if not idea.angle.strip():
            idea.angle = _fallback_angle(idea.topic, _infer_narrative(idea.hook, idea.angle), idea.platform)
        if not idea.script_outline:
            idea.script_outline = _script_outline(idea.hook, idea.topic, idea.platform)
        idea.idea_score = _idea_score(idea.topic, idea.hook, context, evidence)

        out.append(idea)

    _log(f"Attached evidence to {attached_count}/{len(ideas)} ideas")
    return out


def _finalize_ideas(ideas: list[Idea], context: dict, include_backup_pool: bool) -> list[Idea]:
    target_counts = {"instagram": 5, "youtube": 3, "twitter": 3}
    candidate_pool = [_repair_idea(idea, context) for idea in ideas]

    if include_backup_pool:
        backup_ideas = [_repair_idea(idea, context) for idea in _generate_fallback(context)]
        candidate_pool.extend(backup_ideas)

    selected: list[Idea] = []
    for platform, count in target_counts.items():
        platform_candidates = [idea for idea in candidate_pool if idea.platform == platform]
        ranked = sorted(
            platform_candidates,
            key=lambda idea: _idea_quality_score(idea, context),
            reverse=True,
        )

        seen: set[tuple[str, str]] = set()
        kept_for_platform: list[Idea] = []
        for idea in ranked:
            key = (_clean_title(idea.hook).lower(), idea.topic)
            if key in seen:
                continue
            seen.add(key)
            if _idea_quality_score(idea, context) < 3.8 and len(kept_for_platform) >= count:
                continue
            kept_for_platform.append(idea)
            if len(kept_for_platform) >= count:
                break

        selected.extend(kept_for_platform[:count])

    _log(
        "Final selection complete with platform counts "
        f"{{'instagram': {sum(1 for idea in selected if idea.platform == 'instagram')}, "
        f"'youtube': {sum(1 for idea in selected if idea.platform == 'youtube')}, "
        f"'twitter': {sum(1 for idea in selected if idea.platform == 'twitter')}}}"
    )
    return selected


def _repair_idea(idea: Idea, context: dict) -> Idea:
    topic_from_evidence = _detect_topic_from_text(idea.evidence_title or "") if idea.evidence_title else ""
    topic_from_hook = _detect_topic_from_text(idea.hook)
    repaired_topic = _normalize_topic(
        idea.topic,
        context,
        f"{idea.hook} {idea.angle} {idea.evidence_title or ''}",
    )

    if topic_from_evidence and topic_from_evidence in FINAL_OUTPUT_TOPICS:
        repaired_topic = topic_from_evidence
    elif topic_from_hook and topic_from_hook in FINAL_OUTPUT_TOPICS:
        repaired_topic = topic_from_hook

    idea.topic = repaired_topic

    if _is_low_quality_hook(idea.hook) and idea.evidence_title:
        idea.hook = _hook_from_title(idea.evidence_title, idea.platform, 0)
    if not idea.angle.strip():
        idea.angle = _fallback_angle(idea.topic, _infer_narrative(idea.hook, idea.angle), idea.platform)
    if not idea.script_outline:
        idea.script_outline = _script_outline(idea.hook, idea.topic, idea.platform)
    return idea


def _sanitize_topics(raw_topics: list[str]) -> list[str]:
    blocked = {
        "but",
        "can",
        "five",
        "three",
        "two",
        "one",
        "new",
        "today",
        "now",
        "token",
        "swap",
    }
    out: list[str] = []
    for topic in raw_topics:
        cleaned = _normalize_basic_topic(str(topic).strip().lower())
        if not cleaned or cleaned in blocked:
            continue
        if cleaned.isdigit():
            continue
        if cleaned not in out:
            out.append(cleaned)
    return out


def _clean_title(raw: str) -> str:
    clean = sanitize_title_text(raw)
    clean = re.sub(r"\s*[-|]\s*(YouTube|Twitter|X\.com|Reddit|r/\w+).*$", "", clean, flags=re.IGNORECASE)
    clean = re.sub(r"^(LIVE|BREAKING|#BREAKING)[:\s]+", "", clean, flags=re.IGNORECASE)
    clean = re.sub(r"https?://\S+|www\.\S+|\b\S+\.(?:com|io|co|org|net)\S*", "", clean)
    clean = re.sub(r"(?<!\w)@\w+", "", clean)
    clean = re.sub(r"\{[^}]*\}", "", clean)
    clean = re.sub(r"\s*#\w+", "", clean)
    clean = clean.replace("\n", " ")
    clean = re.sub(r"\s{2,}", " ", clean).strip(" .-|")
    # If title ends with an unfinished comparison like "A vs", complete it.
    clean = re.sub(r"\bvs\.?$", "vs Blockchain", clean, flags=re.IGNORECASE)
    return clean


def _hook_from_title(raw_title: str, platform: str, idx: int, style_prefixes: list[str] | None = None) -> str:
    clean = _clean_title(raw_title)
    if not clean:
        clean = "Bitcoin narrative is changing fast"
    if len(clean) > 78:
        clean = clean[:75].rsplit(" ", 1)[0].rstrip(" ,-") + "..."

    if platform == "instagram":
        intros = [
            "Nobody told retail: ",
            "Stop scrolling: ",
            "This just happened: ",
            "Your portfolio needs to know: ",
            "Most traders missed: ",
        ]
        for pattern in (style_prefixes or [])[:3]:
            intros.append(f"{pattern}: ")
        return f"{intros[idx % len(intros)]}{clean}"
    if platform == "youtube":
        frames = [
            f"{clean} - what it really means for your portfolio.",
            f"The truth behind: {clean}",
            f"Breaking down: {clean}",
        ]
        return frames[idx % len(frames)]

    frames = [
        f"Thread: {clean} - full breakdown.",
        f"Thread: What '{clean}' really means for retail.",
        f"Thread: {clean} - what nobody told you.",
    ]
    return frames[idx % len(frames)]


def _polish_hook(hook: str) -> str:
    clean = _clean_title(hook)
    clean = re.sub(r"\s*\{[^}]*\}\s*", " ", clean)
    clean = re.sub(r"\s{2,}", " ", clean).strip(" .-|")
    if _is_unfinished_hook(clean):
        clean = re.sub(r"\bvs\.?$", "vs Blockchain", clean, flags=re.IGNORECASE)
    return clean or "Crypto trend you should not ignore right now"


def _is_low_quality_hook(hook: str) -> bool:
    text = hook.strip()
    if not text:
        return True

    lower = text.lower()
    if any(re.search(pattern, lower) for pattern in HOOK_NOISE_PATTERNS):
        return True
    if lower.count("|") >= 2:
        return True
    if lower.endswith(":"):
        return True

    tokens = _keyword_tokens(text)
    if len(tokens) < 3:
        return True
    if len(text) < 18:
        return True
    return False


def _is_unfinished_hook(hook: str) -> bool:
    text = hook.strip().lower()
    if not text:
        return True
    if "{" in text or "}" in text:
        return True
    if text.endswith("vs") or text.endswith("vs."):
        return True
    if len(text.split()) < 4:
        return True
    return False


def _style_prefixes_from_patterns(patterns: list[str]) -> list[str]:
    out: list[str] = []
    for raw in patterns:
        text = str(raw).strip().lower()
        if not text:
            continue
        text = re.sub(r"[^a-z0-9\s]", "", text).strip()
        if not text or len(text.split()) > 6:
            continue
        pretty = " ".join(word.capitalize() for word in text.split())
        if pretty not in out:
            out.append(pretty)
    return out


def _idea_score(topic: str, hook: str, context: dict, evidence: dict | None) -> float:
    topics = [str(t).lower() for t in (context.get("top_topics") or [])]
    rank = topics.index(topic) + 1 if topic in topics else len(topics) + 1
    topic_momentum = max(0.0, 1.0 - ((rank - 1) / max(1, len(topics))))

    hook_strength = 0.45
    lower_hook = hook.lower()
    if any(k in lower_hook for k in ["nobody", "truth", "stop scrolling", "this just happened", "warning", "signal"]):
        hook_strength += 0.2
    if len(hook) >= 50:
        hook_strength += 0.1
    if "?" in hook:
        hook_strength += 0.05

    evidence_strength = 0.0
    metrics = _extract_metrics(evidence) if evidence else None
    if metrics:
        numeric_values = [float(v) for v in metrics.values() if isinstance(v, (int, float))]
        if numeric_values:
            evidence_strength = min(1.0, (sum(numeric_values) / len(numeric_values)) / 5000.0)

    score = 7.2 + topic_momentum * 1.3 + hook_strength * 0.9 + evidence_strength * 0.6
    return round(min(9.9, max(7.0, score)), 2)


def _summarize_evidence(evidence: dict | None) -> str | None:
    if not evidence:
        return None

    source = str(evidence.get("source") or "source").lower()
    title = _clean_title(str(evidence.get("title") or ""))
    topic = _detect_topic_from_text(title)

    if source == "twitter":
        return f"Viral tweet discussing {topic} trend and market narrative shift."
    if source == "youtube":
        return f"High-engagement YouTube video explaining recent {topic} momentum."
    if source == "reddit":
        return f"Top Reddit discussion highlighting community sentiment around {topic}."
    if source == "news":
        return f"Recent crypto news coverage focused on {topic} developments."
    return f"Collected source signal related to {topic}."


def _extract_metrics(evidence: dict | None) -> dict | None:
    if not evidence:
        return None

    meta = evidence.get("meta") or {}
    metrics: dict[str, float] = {}
    likes = meta.get("likes")
    retweets = meta.get("retweets")
    replies = meta.get("replies")
    score = meta.get("score")
    comments = meta.get("comments")
    engagement = evidence.get("engagement")

    if isinstance(likes, (int, float)):
        metrics["likes"] = float(likes)
    if isinstance(retweets, (int, float)):
        metrics["retweets"] = float(retweets)
    if isinstance(replies, (int, float)):
        metrics["comments"] = float(replies)
    if isinstance(score, (int, float)):
        metrics["upvotes"] = float(score)
    if isinstance(comments, (int, float)):
        metrics["comments"] = float(comments)

    views_text = str(meta.get("views_text") or "").strip()
    if views_text:
        metrics["views"] = _parse_count(views_text)
    elif isinstance(engagement, (int, float)):
        metrics["engagement"] = float(engagement)

    return metrics or None


def _parse_count(value: str) -> float:
    text = value.lower().replace(",", "").strip()
    match = re.search(r"(\d+(?:\.\d+)?)\s*([kmb])?", text)
    if not match:
        return 0.0
    base = float(match.group(1))
    suffix = match.group(2)
    multiplier = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000}.get(suffix, 1)
    return base * multiplier


def _detect_topic_from_text(text: str) -> str:
    lower = text.lower()
    phrase_map = [
        ("shiba inu", "shib"),
        ("stablecoins", "stablecoin"),
        ("sanctions", "regulation"),
        ("sanction", "regulation"),
        ("moonpay", "moonpay"),
        ("ledger", "ledger"),
        ("blackrock", "blackrock"),
        ("usdc", "usdc"),
        ("usdt", "usdt"),
        ("bitcoin", "bitcoin"),
        ("ethereum", "ethereum"),
        ("solana", "solana"),
        ("xrp", "xrp"),
        ("stablecoin", "stablecoin"),
        ("etf", "etf"),
        ("blockchain", "blockchain"),
        ("defi", "defi"),
        ("staking", "staking"),
        ("yield", "yield"),
        ("airdrop", "airdrop"),
        ("crypto", "crypto"),
    ]
    for phrase, canonical in phrase_map:
        if phrase in lower:
            return canonical

    tokens = re.findall(r"[a-z0-9]+", lower)
    for token in tokens:
        normalized = _normalize_basic_topic(token)
        if normalized in CURATED_TOPICS and normalized not in LOW_SIGNAL_TOPICS:
            return normalized

    return "crypto"


def _allowed_topics(context: dict) -> list[str]:
    raw_topics = [str(topic).strip().lower() for topic in (context.get("top_topics") or [])]
    allowed: list[str] = []
    for topic in [*raw_topics, *sorted(FINAL_OUTPUT_TOPICS)]:
        normalized = _normalize_basic_topic(topic)
        if not normalized:
            continue
        if normalized not in FINAL_OUTPUT_TOPICS:
            continue
        if normalized not in allowed:
            allowed.append(normalized)
    return allowed


def _normalize_basic_topic(topic: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\-\s]", "", str(topic).strip().lower())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return TOPIC_ALIASES.get(cleaned, cleaned)


def _normalize_topic(topic: str, context: dict, text: str = "") -> str:
    normalized = _normalize_basic_topic(topic)
    allowed_topics = _allowed_topics(context)
    detected = _detect_topic_from_text(text)

    if normalized in LOW_SIGNAL_TOPICS:
        normalized = ""

    if detected in allowed_topics and detected not in LOW_SIGNAL_TOPICS:
        if not normalized or normalized not in text.lower():
            return detected

    if normalized in allowed_topics and normalized not in LOW_SIGNAL_TOPICS:
        return normalized

    if normalized:
        close = difflib.get_close_matches(normalized, allowed_topics, n=1, cutoff=0.84)
        if close:
            return close[0]

    if detected in allowed_topics:
        return detected

    if allowed_topics:
        return allowed_topics[0]
    return "bitcoin"


def _infer_narrative(hook: str, angle: str) -> str:
    text = f"{hook} {angle}".lower()
    if any(token in text for token in ["risk", "warning", "crash", "sanction", "ban"]):
        return "warning"
    if any(token in text for token in ["predict", "scenario", "next", "target"]):
        return "prediction"
    if any(token in text for token in ["what it means", "explained", "breakdown", "how"]):
        return "explainer"
    return "general"


def _idea_quality_score(idea: Idea, context: dict) -> float:
    score = 0.0
    clean_hook = _clean_title(idea.hook)
    detected_hook_topic = _detect_topic_from_text(clean_hook)
    detected_evidence_topic = _detect_topic_from_text(idea.evidence_title or "") if idea.evidence_title else ""

    if idea.topic in FINAL_OUTPUT_TOPICS:
        score += 2.5
    if not _is_low_quality_hook(clean_hook):
        score += 2.0
    if len(_keyword_tokens(clean_hook)) >= 4:
        score += 1.0
    if idea.angle and len(idea.angle.strip()) >= 24:
        score += 1.2
    if idea.evidence_title:
        score += 1.5
    if idea.evidence_source:
        score += 0.4
    if idea.topic == detected_hook_topic:
        score += 2.2
    if detected_evidence_topic and idea.topic == detected_evidence_topic:
        score += 2.6
    if idea.topic in [str(topic).lower() for topic in context.get("top_topics", [])[:6]]:
        score += 1.0

    metrics = idea.evidence_metrics or {}
    numeric_values = [float(v) for v in metrics.values() if isinstance(v, (int, float))]
    if numeric_values:
        score += min(1.6, sum(numeric_values) / max(1, len(numeric_values)) / 5000.0)

    if clean_hook == "Crypto trend you should not ignore right now":
        score -= 1.5
    return score


def _topic_matches_text(text: str, topic: str) -> bool:
    lower = text.lower()
    if topic and topic in lower:
        return True
    return _detect_topic_from_text(text) == topic


def _keyword_tokens(text: str) -> list[str]:
    tokens = [token for token in re.findall(r"[a-z0-9]+", text.lower()) if len(token) > 2]
    return [token for token in tokens if token not in HOOK_STOPWORDS]


def _score_evidence_candidate(
    title: str,
    item: dict,
    topic: str,
    reference_text: str,
    source_order: int,
) -> float:
    lower_title = title.lower()
    detected = _detect_topic_from_text(title)
    reference_tokens = set(_keyword_tokens(reference_text))
    title_tokens = set(_keyword_tokens(title))
    overlap = len(reference_tokens & title_tokens)
    engagement = item.get("engagement")
    engagement_score = 0.0
    if isinstance(engagement, (int, float)):
        engagement_score = min(2.0, float(engagement) / 50000.0)

    score = overlap * 1.6 + engagement_score - source_order * 0.2
    if topic and topic in lower_title:
        score += 5.0
    if detected == topic:
        score += 4.0
    if reference_text and detected == _detect_topic_from_text(reference_text):
        score += 1.5
    return score


def _fallback_hook(topic: str, platform: str, idx: int) -> str:
    templates = {
        "instagram": [
            "90% of traders will miss this {topic} signal this week.",
            "This {topic} setup could flip the market narrative fast.",
            "Nobody told retail what this {topic} move really means.",
            "Your portfolio needs to hear this {topic} truth right now.",
            "The {topic} move institutions made last night changes everything.",
        ],
        "youtube": [
            "Is {topic} the next big breakout or a trap?",
            "What smart money is doing in {topic} right now.",
            "The real reason {topic} is dominating crypto headlines.",
        ],
        "twitter": [
            "Thread: 5 signals that {topic} momentum is building.",
            "Thread: Why most people are misreading {topic} this cycle.",
            "Thread: The hidden {topic} narrative institutions watch first.",
        ],
    }
    arr = templates.get(platform, templates["instagram"])
    return arr[idx % len(arr)].format(topic=topic)


def _fallback_angle(topic: str, narrative: str, platform: str) -> str:
    if narrative == "warning":
        return f"Break down the main {topic} risk signal, who gets hurt first, and one risk-control rule viewers can use today."
    if narrative == "prediction":
        return f"Frame a realistic 30-day {topic} scenario using one macro trigger and one on-chain confirmation metric."
    if narrative == "explainer":
        return f"Explain {topic} in plain language, then show one practical indicator beginners can track without paid tools."

    tone = "short-form high retention" if platform == "instagram" else "depth-first contrarian"
    return f"Build a {tone} story around {topic}: what crowd believes, what data says, and the action takeaway."


def _script_outline(hook: str, topic: str, platform: str = "instagram") -> str:
    if platform == "youtube":
        return (
            f"0-30s Hook & Teaser: {hook} - tease the one stat viewers won't believe.\n"
            f"30s-2min Build: Deep dive into why {topic} is moving - one chart, one on-chain signal, one macro tie-in.\n"
            f"2-5min Analysis: Walk through three scenarios for {topic} and what each means for retail holders.\n"
            "Final 30s CTA: Ask viewers to drop their price target in the comments and subscribe for weekly updates."
        )
    if platform == "twitter":
        return (
            f"Tweet 1 (Hook): {hook}\n"
            f"Tweet 2: Context - what changed in {topic} data in the last 48 hours and why it matters.\n"
            f"Tweet 3: The signal most people are ignoring and the one on-chain metric confirming it.\n"
            f"Tweet 4: What this means for retail - one actionable step and one risk rule for {topic}.\n"
            "Tweet 5 (CTA): Follow for daily thread updates. RT if this helped your trading decision."
        )
    return (
        f"0-5s Hook: {hook}\n"
        f"5-20s Build: Show why {topic} is trending with one surprising data point and one market context line.\n"
        "20-27s Insight: Give one practical action or risk filter retail can apply immediately.\n"
        "27-30s CTA: Ask if the audience wants part 2 with exact indicators and entry/exit checklist."
    )
