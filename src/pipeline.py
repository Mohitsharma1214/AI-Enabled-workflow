from __future__ import annotations

import argparse
import os
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from dotenv import load_dotenv

from src.analysis import analyze_patterns, is_crypto_relevant
from src.collectors.news_collector import collect_news
from src.collectors.reddit_collector import collect_reddit
from src.collectors.twitter_collector import collect_twitter
from src.collectors.youtube_collector import collect_youtube
from src.generator import generate_ideas
from src.models import ContentItem, Idea
from src.utils import sanitize_title_text, save_json


MIN_ITEMS_PER_SOURCE = 10


def _log(message: str) -> None:
    print(f"[pipeline] {message}", flush=True)


def run_pipeline() -> None:
    load_dotenv()
    args = _build_args()
    started_at = perf_counter()

    _log(
        "Starting run with "
        f"youtube_query={args.youtube_query!r}, twitter_query={args.twitter_query!r}, "
        f"subreddit={args.reddit_subreddit!r}, limits=(yt={args.youtube_limit}, reddit={args.reddit_limit}, "
        f"twitter={args.twitter_limit}, news={args.news_limit}), model={args.model!r}"
    )

    data_dir = Path("data")
    data_dir.mkdir(parents=True, exist_ok=True)
    _log(f"Writing outputs under {data_dir.resolve()}")

    all_items: list[ContentItem] = []
    source_failures: dict[str, str] = {}
    items_by_source: dict[str, list[ContentItem]] = {}

    collectors = [
        ("youtube", lambda: collect_youtube(args.youtube_query, args.youtube_limit)),
        ("reddit", lambda: collect_reddit(args.reddit_subreddit, args.reddit_limit)),
        ("twitter", lambda: collect_twitter(args.twitter_query, args.twitter_limit)),
        ("news", lambda: collect_news(args.news_limit)),
    ]

    for source, collector in collectors:
        source_started = perf_counter()
        _log(f"Collecting {source} items")
        try:
            items = collector()
            for item in items:
                item.title = sanitize_title_text(item.title)
            all_items.extend(items)
            items_by_source[source] = items
            save_json(data_dir / f"{source}_data.json", [asdict(i) for i in items])
            duration = perf_counter() - source_started
            top_engagement = round(max((item.engagement for item in items), default=0.0), 1)
            _log(
                f"Collected {len(items)} {source} items in {duration:.2f}s "
                f"(top engagement={top_engagement})"
            )
        except Exception as exc:
            source_failures[source] = str(exc)
            items_by_source[source] = []
            save_json(data_dir / f"{source}_data.json", {"error": str(exc), "items": []})
            _log(f"Collector {source} failed: {exc}")

    _log(f"Running pattern analysis on {len(all_items)} collected items")
    insights = analyze_patterns(all_items)
    _log(
        "Analysis complete: "
        f"retained={insights.get('engagement_filtering', {}).get('retained_items', 0)}, "
        f"top_topics={', '.join(insights.get('top_topics', [])[:5]) or '-'}, "
        f"sources={insights.get('counts_by_source', {})}"
    )

    generation_items_by_source: dict[str, list[dict]] = {}
    serialized_items_by_source: dict[str, list[dict]] = {}

    for source, items in items_by_source.items():
        sorted_items = sorted(items, key=lambda x: x.engagement, reverse=True)
        relevant_items = [i for i in sorted_items if is_crypto_relevant(i)]

        # If strict relevance leaves a source too sparse, backfill with top engagement
        # items from that same source so UI panels and generation context stay informative.
        if not relevant_items:
            selected_items = sorted_items
        else:
            min_target = min(len(sorted_items), MIN_ITEMS_PER_SOURCE)
            if len(relevant_items) >= min_target:
                selected_items = relevant_items
            else:
                selected_items = list(relevant_items)
                seen_urls = {item.url for item in selected_items}
                for item in sorted_items:
                    if item.url in seen_urls:
                        continue
                    selected_items.append(item)
                    seen_urls.add(item.url)
                    if len(selected_items) >= min_target:
                        break

        generation_items_by_source[source] = [
            {
                "source": i.source,
                "title": i.title,
                "url": i.url,
                "engagement": round(i.engagement, 1),
                "meta": i.meta,
            }
            for i in selected_items[:30]
        ]

        serialized_items_by_source[source] = [
            {
                "title": i.title,
                "url": i.url,
                "engagement": round(i.engagement, 1),
            }
            for i in selected_items[:20]
        ]

        _log(
            f"Prepared {source}: generation_pool={len(generation_items_by_source[source])}, "
            f"ui_pool={len(serialized_items_by_source[source])}, relevant_matches={len(relevant_items)}"
        )

    generation_context = dict(insights)
    generation_context["items_by_source"] = generation_items_by_source

    _log("Generating creator ideas")
    ideas = generate_ideas(generation_context, model=args.model)
    ideas_by_platform = {
        "instagram": sum(1 for idea in ideas if idea.platform == "instagram"),
        "youtube": sum(1 for idea in ideas if idea.platform == "youtube"),
        "twitter": sum(1 for idea in ideas if idea.platform == "twitter"),
    }
    _log(f"Generated {len(ideas)} ideas with distribution {ideas_by_platform}")

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_failures": source_failures,
        "total_items": len(all_items),
        "insights": insights,
        "items_by_source": serialized_items_by_source,
        "ideas": [asdict(i) for i in ideas],
    }

    save_json(data_dir / "viral_ideas_output.json", payload)
    _save_markdown_report(data_dir / "viral_ideas_report.md", insights, ideas)
    duration = perf_counter() - started_at
    _log(f"Saved JSON output to {(data_dir / 'viral_ideas_output.json').resolve()}")
    _log(f"Saved report to {(data_dir / 'viral_ideas_report.md').resolve()}")
    _log(f"Run complete in {duration:.2f}s")

    print("Pipeline complete")
    print(f"Collected items: {len(all_items)}")
    print(f"Failures: {len(source_failures)}")
    print(f"Ideas generated: {len(ideas)}")
    print("Output: data/viral_ideas_output.json")
    print("Report: data/viral_ideas_report.md")


def _build_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="AI-powered viral crypto content idea generator"
    )
    parser.add_argument(
        "--youtube-query",
        default=os.getenv("YOUTUBE_QUERY", "crypto news"),
        help="Search query for YouTube",
    )
    parser.add_argument(
        "--twitter-query",
        default=os.getenv("TWITTER_QUERY", "(crypto OR bitcoin OR ethereum) lang:en"),
        help="Search query for Twitter/X",
    )
    parser.add_argument(
        "--reddit-subreddit",
        default=os.getenv("REDDIT_SUBREDDIT", "CryptoCurrency"),
        help="Subreddit name for Reddit collection",
    )
    parser.add_argument(
        "--youtube-limit",
        type=int,
        default=30,
        help="Max YouTube items",
    )
    parser.add_argument(
        "--reddit-limit",
        type=int,
        default=40,
        help="Max Reddit items",
    )
    parser.add_argument(
        "--twitter-limit",
        type=int,
        default=60,
        help="Max Twitter items",
    )
    parser.add_argument(
        "--news-limit",
        type=int,
        default=30,
        help="Max crypto news/blog items",
    )
    parser.add_argument(
        "--model",
        default=os.getenv("OLLAMA_MODEL", "llama3.2"),
        help="Ollama model for idea generation",
    )
    return parser.parse_args()


def _save_markdown_report(path: Path, insights: dict, ideas: list[Idea]) -> None:
    by_platform: dict[str, list[Idea]] = {"instagram": [], "youtube": [], "twitter": []}
    for idea in ideas:
        by_platform.setdefault(idea.platform, []).append(idea)

    lines: list[str] = []
    lines.append("# Viral Crypto Content Report")
    lines.append("")
    lines.append("## Pattern Insights")
    lines.append(f"- Counts by source: {insights.get('counts_by_source', {})}")
    lines.append(f"- Top topics: {', '.join(insights.get('top_topics', [])[:10])}")
    lines.append(f"- Narrative patterns: {', '.join(insights.get('narrative_patterns', [])[:6])}")
    lines.append("")

    sections = [
        ("instagram", "Instagram Reel Ideas"),
        ("youtube", "YouTube Video Ideas"),
        ("twitter", "Twitter Thread Ideas"),
    ]

    for key, title in sections:
        lines.append(f"## {title}")
        for i, idea in enumerate(by_platform.get(key, []), start=1):
            lines.append(f"{i}. Hook: {idea.hook}")
            lines.append(f"   Topic: {idea.topic}")
            lines.append(f"   Angle: {idea.angle}")
            if idea.script_outline:
                lines.append(f"   Script outline: {idea.script_outline}")
        lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")
