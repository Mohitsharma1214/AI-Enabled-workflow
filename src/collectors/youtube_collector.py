from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from src.models import ContentItem
from src.utils import enable_httpx_proxy_compat, parse_metric

PRIMARY_PAGE_LIMIT = 20


def _log(message: str) -> None:
    print(f"[collector:youtube] {message}", flush=True)


def collect_youtube(query: str = "crypto news", limit: int = 30) -> list[ContentItem]:
    # Primary: youtube-search-python (best metadata quality)
    items: list[ContentItem] = []
    _log(f"Trying youtube-search-python with query={query!r}, limit={limit}")
    enable_httpx_proxy_compat()
    from youtubesearchpython import VideosSearch

    attempted_limits: list[int] = []
    for primary_limit in [min(limit, PRIMARY_PAGE_LIMIT), 10, 5]:
        if primary_limit <= 0 or primary_limit in attempted_limits:
            continue
        attempted_limits.append(primary_limit)

        try:
            candidate_items: list[ContentItem] = []
            search = VideosSearch(query, limit=primary_limit)
            result = search.result().get("result", [])

            for row in result:
                view_short = (row.get("viewCount") or {}).get("short")
                view_text = (row.get("viewCount") or {}).get("text")
                views = parse_metric(view_short or view_text)

                candidate_items.append(
                    ContentItem(
                        source="youtube",
                        title=row.get("title", ""),
                        url=row.get("link", ""),
                        engagement=views,
                        meta={
                            "channel": (row.get("channel") or {}).get("name"),
                            "published_time": row.get("publishedTime"),
                            "duration": row.get("duration"),
                            "views_text": view_short or view_text,
                            "mode": "youtube-search-python",
                        },
                        created_at=None,
                    )
                )

            if candidate_items:
                items = candidate_items[:primary_limit]
                _log(f"Using youtube-search-python results ({len(items)} items)")
                break
        except Exception as exc:
            _log(f"youtube-search-python failed at limit={primary_limit}: {exc}")

    remaining = max(0, limit - len(items))
    if remaining == 0:
        return items

    _log(f"Using Google News RSS fallback for remaining {remaining} items")
    rss_items = _youtube_from_google_news(query, limit)
    seen_urls = {item.url for item in items}
    for rss_item in rss_items:
        if rss_item.url and rss_item.url in seen_urls:
            continue
        items.append(rss_item)
        if rss_item.url:
            seen_urls.add(rss_item.url)
        if len(items) >= limit:
            break

    return items


def _youtube_from_google_news(query: str, limit: int) -> list[ContentItem]:
    rss_query = quote_plus(f"site:youtube.com {query}")
    url = f"https://news.google.com/rss/search?q={rss_query}&hl=en-IN&gl=IN&ceid=IN:en"

    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=20) as response:
        xml_data = response.read()

    root = ET.fromstring(xml_data)
    channel = root.find("channel")
    entries = channel.findall("item") if channel is not None else []

    items: list[ContentItem] = []
    for idx, node in enumerate(entries, start=1):
        title = _text(node.find("title")) or ""
        link = _text(node.find("link")) or ""
        pub_raw = _text(node.find("pubDate"))
        published = _parse_date(pub_raw)

        # RSS does not include public view counts; rank by recency order.
        engagement = float(max(1, limit - idx + 1))

        items.append(
            ContentItem(
                source="youtube",
                title=title,
                url=link,
                engagement=engagement,
                meta={
                    "published_time": pub_raw,
                    "mode": "google-news-rss-fallback",
                },
                created_at=published,
            )
        )
        if len(items) >= limit:
            break

    _log(f"RSS fallback returned {len(items)} items")
    return items


def _parse_date(value: str | None) -> datetime | None:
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
