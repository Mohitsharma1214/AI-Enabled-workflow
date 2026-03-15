from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.request import Request, urlopen
import importlib
import json
import os
import xml.etree.ElementTree as ET

from src.models import ContentItem
from src.utils import enable_py313_filefinder_compat, save_json, slugify

CACHE_TTL_SECONDS = 600


def _log(message: str) -> None:
    print(f"[collector:reddit] {message}", flush=True)


def collect_reddit(subreddit: str = "CryptoCurrency", limit: int = 40) -> list[ContentItem]:
    cached_items = _load_cached_reddit(subreddit, limit)
    if cached_items is not None:
        _log(f"Using cached Reddit data ({len(cached_items)} items)")
        return cached_items

    use_snscrape = os.getenv("USE_SNSCRAPE", "false").lower() == "true"
    if use_snscrape:
        try:
            _log(f"Trying snscrape with subreddit={subreddit!r}, limit={limit}")
            enable_py313_filefinder_compat()
            snreddit = importlib.import_module("snscrape.modules.reddit")
            scraper = snreddit.RedditSubredditScraper(subreddit)

            items: list[ContentItem] = []
            for post in scraper.get_items():
                engagement = float((post.score or 0) + (post.numComments or 0) * 2)
                items.append(
                    ContentItem(
                        source="reddit",
                        title=post.title,
                        url=post.url,
                        engagement=engagement,
                        meta={
                            "score": post.score,
                            "comments": post.numComments,
                            "author": str(post.author) if post.author else None,
                            "mode": "snscrape",
                        },
                        created_at=datetime.fromtimestamp(post.date.timestamp(), tz=timezone.utc)
                        if post.date
                        else None,
                    )
                )
                if len(items) >= limit:
                    break

            if items:
                _log(f"Using snscrape results ({len(items)} items)")
                _save_cached_reddit(subreddit, limit, items)
                return items
        except Exception as exc:
            _log(f"snscrape failed, switching to Reddit JSON: {exc}")
    else:
        _log("Using Reddit JSON as the stable default collector")

    try:
        items = _reddit_from_json(subreddit, limit)
        _save_cached_reddit(subreddit, limit, items)
        return items
    except Exception as exc:
        _log(f"Reddit JSON failed, switching to RSS fallback: {exc}")
        items = _reddit_from_rss(subreddit, limit)
        _save_cached_reddit(subreddit, limit, items)
        return items


def _reddit_from_json(subreddit: str, limit: int) -> list[ContentItem]:
    url = f"https://old.reddit.com/r/{subreddit}/top.json?t=week&raw_json=1&limit={limit}"
    request = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) crypto-ai-assignment/1.0",
            "Accept": "application/json",
        },
    )

    with urlopen(request, timeout=8) as response:
        payload = json.loads(response.read().decode("utf-8"))

    children = (((payload or {}).get("data") or {}).get("children") or [])
    items: list[ContentItem] = []

    for row in children:
        data = row.get("data") or {}
        score = int(data.get("score") or 0)
        comments = int(data.get("num_comments") or 0)
        created_utc = data.get("created_utc")

        items.append(
            ContentItem(
                source="reddit",
                title=str(data.get("title") or ""),
                url="https://www.reddit.com" + str(data.get("permalink") or ""),
                engagement=float(score + comments * 2),
                meta={
                    "score": score,
                    "comments": comments,
                    "author": data.get("author"),
                    "mode": "reddit-json-fallback",
                },
                created_at=datetime.fromtimestamp(float(created_utc), tz=timezone.utc)
                if created_utc
                else None,
            )
        )

    _log(f"JSON fallback returned {len(items)} items")
    return items


def _reddit_from_rss(subreddit: str, limit: int) -> list[ContentItem]:
    url = f"https://www.reddit.com/r/{subreddit}/.rss"
    request = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) crypto-ai-assignment/1.0"
        },
    )

    with urlopen(request, timeout=8) as response:
        xml_data = response.read()

    root = ET.fromstring(xml_data)
    items: list[ContentItem] = []
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    entries = root.findall("atom:entry", ns)

    for idx, entry in enumerate(entries, start=1):
        title = _text(entry.find("atom:title", ns)) or ""
        link_node = entry.find("atom:link[@rel='alternate']", ns)
        link = link_node.attrib.get("href", "") if link_node is not None else ""
        author = _text(entry.find("atom:author/atom:name", ns))
        published_raw = _text(entry.find("atom:updated", ns))
        published_at = _parse_datetime(published_raw)
        engagement = float(max(1, limit - idx + 1))

        items.append(
            ContentItem(
                source="reddit",
                title=title,
                url=link,
                engagement=engagement,
                meta={
                    "author": author,
                    "published": published_raw,
                    "mode": "reddit-rss-fallback",
                },
                created_at=published_at,
            )
        )

        if len(items) >= limit:
            break

    _log(f"RSS fallback returned {len(items)} items")
    return items


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def _text(node: ET.Element | None, ns: dict[str, str] | None = None) -> str | None:
    del ns
    if node is None or node.text is None:
        return None
    return node.text.strip()


def _cache_path(subreddit: str, limit: int) -> Path:
    return Path("data") / "cache" / f"reddit-{slugify(subreddit)}-{limit}.json"


def _load_cached_reddit(subreddit: str, limit: int) -> list[ContentItem] | None:
    path = _cache_path(subreddit, limit)
    if not path.exists():
        return None

    age_seconds = (datetime.now(timezone.utc).timestamp() - path.stat().st_mtime)
    if age_seconds > CACHE_TTL_SECONDS:
        return None

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None

    items: list[ContentItem] = []
    for row in payload:
        created_at = row.get("created_at")
        parsed_created_at = None
        if isinstance(created_at, str) and created_at:
            try:
                parsed_created_at = datetime.fromisoformat(created_at)
            except Exception:
                parsed_created_at = None

        items.append(
            ContentItem(
                source=str(row.get("source") or "reddit"),
                title=str(row.get("title") or ""),
                url=str(row.get("url") or ""),
                engagement=float(row.get("engagement") or 0.0),
                meta=dict(row.get("meta") or {}),
                created_at=parsed_created_at,
            )
        )

    return items


def _save_cached_reddit(subreddit: str, limit: int, items: list[ContentItem]) -> None:
    path = _cache_path(subreddit, limit)
    save_json(path, [asdict(item) for item in items])
