from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus
from urllib.request import Request, urlopen
import importlib
import os
import xml.etree.ElementTree as ET

from src.models import ContentItem
from src.utils import enable_py313_filefinder_compat


def _log(message: str) -> None:
    print(f"[collector:twitter] {message}", flush=True)


def collect_twitter(
    query: str = "(crypto OR bitcoin OR ethereum) lang:en", limit: int = 60
) -> list[ContentItem]:
    use_snscrape = os.getenv("USE_SNSCRAPE", "false").lower() == "true"
    if use_snscrape:
        try:
            _log(f"Trying snscrape with query={query!r}, limit={limit}")
            enable_py313_filefinder_compat()
            sntwitter = importlib.import_module("snscrape.modules.twitter")
            items: list[ContentItem] = []

            for tweet in sntwitter.TwitterSearchScraper(query).get_items():
                engagement = float(tweet.likeCount + tweet.retweetCount * 2 + tweet.replyCount)
                items.append(
                    ContentItem(
                        source="twitter",
                        title=tweet.rawContent,
                        url=tweet.url,
                        engagement=engagement,
                        meta={
                            "likes": tweet.likeCount,
                            "retweets": tweet.retweetCount,
                            "replies": tweet.replyCount,
                            "author": tweet.user.username if tweet.user else None,
                            "mode": "snscrape",
                        },
                        created_at=tweet.date,
                    )
                )
                if len(items) >= limit:
                    break

            if items:
                _log(f"Using snscrape results ({len(items)} items)")
                return items
        except Exception as exc:
            _log(f"snscrape failed, switching to RSS fallback: {exc}")
    else:
        _log("Using Google News RSS as the stable default collector")

    return _twitter_from_google_news(query, limit)


def _twitter_from_google_news(query: str, limit: int) -> list[ContentItem]:
    cleaned = query.replace("(", " ").replace(")", " ").replace("lang:en", " ")
    cleaned = cleaned.replace("OR", " ")

    rss_query = quote_plus(f"site:x.com {cleaned}")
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

        engagement = float(max(1, limit - idx + 1))

        items.append(
            ContentItem(
                source="twitter",
                title=title,
                url=link,
                engagement=engagement,
                meta={
                    "mode": "google-news-rss-fallback",
                    "published": pub_raw,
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
