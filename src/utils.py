from __future__ import annotations

import html
import json
import re
from dataclasses import asdict, is_dataclass
from datetime import datetime
import importlib.machinery
from pathlib import Path
from typing import Any


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def enable_py313_filefinder_compat() -> None:
    if hasattr(importlib.machinery.FileFinder, "find_module"):
        return

    def _find_module(self: importlib.machinery.FileFinder, fullname: str):
        spec = self.find_spec(fullname)
        return spec.loader if spec else None

    importlib.machinery.FileFinder.find_module = _find_module  # type: ignore[attr-defined]


def enable_httpx_proxy_compat() -> None:
    try:
        import httpx
    except Exception:
        return

    if getattr(httpx, "_crypto_ai_proxy_compat", False):
        return

    def _proxy_value(value: Any) -> Any:
        if isinstance(value, dict):
            return value.get("https://") or value.get("http://") or next(iter(value.values()), None)
        return value

    original_get = httpx.get
    original_post = httpx.post
    original_async_client = httpx.AsyncClient

    def _rewrite_kwargs(kwargs: dict[str, Any]) -> dict[str, Any]:
        updated = dict(kwargs)
        proxies = updated.pop("proxies", None)
        proxy = _proxy_value(proxies)
        if proxy and "proxy" not in updated:
            updated["proxy"] = proxy
        return updated

    def compat_get(*args: Any, **kwargs: Any):
        return original_get(*args, **_rewrite_kwargs(kwargs))

    def compat_post(*args: Any, **kwargs: Any):
        return original_post(*args, **_rewrite_kwargs(kwargs))

    class CompatAsyncClient(original_async_client):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **_rewrite_kwargs(kwargs))

    httpx.get = compat_get  # type: ignore[assignment]
    httpx.post = compat_post  # type: ignore[assignment]
    httpx.AsyncClient = CompatAsyncClient  # type: ignore[assignment]
    httpx._crypto_ai_proxy_compat = True  # type: ignore[attr-defined]


def parse_metric(value: str | int | float | None) -> float:
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)

    cleaned = str(value).lower().replace(",", "").strip()
    match = re.search(r"([0-9]*\.?[0-9]+)\s*([kmb])?", cleaned)
    if not match:
        return 0.0

    number = float(match.group(1))
    suffix = match.group(2)

    if suffix == "k":
        number *= 1_000
    elif suffix == "m":
        number *= 1_000_000
    elif suffix == "b":
        number *= 1_000_000_000

    return number


def sanitize_title_text(text: str) -> str:
    cleaned = html.unescape(str(text or "")).replace("\n", " ").strip()
    cleaned = re.sub(r"^\s*<title\b[^>]*>\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"^\s*<title\s*:\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*</title>\s*$", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"</?[^>]+>", "", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    return cleaned.strip(" \t\r\n\"'")


def _default_serializer(obj: Any) -> Any:
    if is_dataclass(obj) and not isinstance(obj, type):
        return asdict(obj)
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def save_json(path: Path, payload: Any) -> None:
    ensure_dir(path.parent)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, default=_default_serializer)


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
