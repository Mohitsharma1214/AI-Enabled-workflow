from dataclasses import dataclass
from datetime import datetime


@dataclass
class ContentItem:
    source: str
    title: str
    url: str
    engagement: float
    meta: dict
    created_at: datetime | None = None


@dataclass
class Idea:
    platform: str
    hook: str
    topic: str
    angle: str
    script_outline: str | None = None
    evidence_source: str | None = None
    evidence_title: str | None = None
    evidence_url: str | None = None
    evidence_summary: str | None = None
    evidence_metrics: dict | None = None
    idea_score: float | None = None
