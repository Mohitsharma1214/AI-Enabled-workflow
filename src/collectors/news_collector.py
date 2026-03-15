from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from src.models import ContentItem

DEFAULT_FEEDS = [
    "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "https://cointelegraph.com/rss",
    "https://decrypt.co/feed",
]


def _log(message: str) -> None:
    print(f"[collector:news] {message}", flush=True)


def collect_news(limit: int = 30, feed_urls: list[str] | None = None) -> list[ContentItem]:
    feeds = feed_urls or DEFAULT_FEEDS
    items: list[ContentItem] = []

    _log(f"Reading {len(feeds)} RSS feeds with limit={limit}")

    for feed_url in feeds:
        if len(items) >= limit:
            break

        _log(f"Fetching feed {feed_url}")

        for idx, entry in enumerate(_parse_feed(feed_url), start=1):
            # RSS feeds usually do not expose standardized engagement metrics.
            # We use recency rank in each feed as a lightweight proxy score.
            engagement = float(max(1, 120 - idx))

            items.append(
                ContentItem(
                    source="news",
                    title=entry.get("title", ""),
                    url=entry.get("link", ""),
                    engagement=engagement,
                    meta={
                        "publisher": entry.get("publisher"),
                        "published": entry.get("published_raw"),
                        "summary": entry.get("summary"),
                    },
                    created_at=entry.get("published_at"),
                )
            )

            if len(items) >= limit:
                break

    _log(f"Collected {len(items)} news items")
    return items


def _parse_feed(feed_url: str) -> list[dict]:
    request = Request(feed_url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=15) as response:
        xml_data = response.read()

    root = ET.fromstring(xml_data)
    channel = root.find("channel")
    if channel is not None:
        source_title = _text(channel.find("title")) or "Unknown Publisher"
        item_nodes = channel.findall("item")
    else:
        source_title = "Unknown Publisher"
        item_nodes = []

    parsed: list[dict] = []
    for node in item_nodes:
        published_raw = _text(node.find("pubDate"))
        published_at = _parse_rfc2822_date(published_raw)
        parsed.append(
            {
                "title": _text(node.find("title")) or "",
                "link": _text(node.find("link")) or "",
                "summary": _text(node.find("description")),
                "publisher": source_title,
                "published_raw": published_raw,
                "published_at": published_at,
            }
        )

    return parsed


def _parse_rfc2822_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def _text(node: ET.Element | None) -> str | None:
    if node is None or node.text is None:
        return None
    return node.text.strip()
