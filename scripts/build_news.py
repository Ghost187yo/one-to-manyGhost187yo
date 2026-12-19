import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SOURCES_PATH = ROOT / "news_sources.json"
CONFIG_PATH = ROOT / "news_config.json"
DEFAULT_OUTPUT = ROOT / "site" / "data" / "news.json"
MAX_FEED_BYTES = 2 * 1024 * 1024
MAX_ITEMS_PER_FEED = 30
MAX_TOTAL_ITEMS = 200
USER_AGENT = "OneToManyNews/1.0 (+https://github.com/Ghost187yo/one-to-manyGhost187yo)"


class _TextOnly(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def _plain_text(value: str) -> str:
    parser = _TextOnly()
    parser.feed(value)
    return re.sub(r"\s+", " ", " ".join(parser.parts)).strip()


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _child_text(element: ET.Element, name: str) -> str:
    for child in element:
        if _local_name(child.tag) == name:
            return "".join(child.itertext()).strip()
    return ""


def _item_link(element: ET.Element) -> str:
    for child in element:
        if _local_name(child.tag) != "link":
            continue
        href = child.attrib.get("href")
        if href:
            return href.strip()
        if child.text:
            return child.text.strip()
    return ""


def _published_at(value: str) -> str:
    if not value:
        return ""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        try:
            parsed = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return value[:80]
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat()


def parse_feed(xml_data: bytes, source_name: str, scope: str, area: str = "") -> list[dict[str, str]]:
    root = ET.fromstring(xml_data)
    entries = [node for node in root.iter() if _local_name(node.tag) in {"item", "entry"}]
    items: list[dict[str, str]] = []

    for entry in entries[:MAX_ITEMS_PER_FEED]:
        title = _plain_text(_child_text(entry, "title"))
        link = _item_link(entry)
        if not title or not link or not link.startswith(("https://", "http://")):
            continue
        publisher = _plain_text(_child_text(entry, "source")) or source_name
        items.append(
            {
                "title": title[:500],
                "url": link[:2048],
                "publisher": publisher[:160],
                "source": source_name,
                "scope": scope,
                "area": area,
                "published": _published_at(
                    _child_text(entry, "pubdate")
                    or _child_text(entry, "published")
                    or _child_text(entry, "updated")
                ),
            }
        )
    return items


def _fetch(url: str) -> bytes:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("News feed URLs must use HTTPS")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=15) as response:
        payload = response.read(MAX_FEED_BYTES + 1)
    if len(payload) > MAX_FEED_BYTES:
        raise ValueError(f"Feed exceeds {MAX_FEED_BYTES} byte limit")
    return payload


def _google_news_local_url(area: str) -> str:
    query = urllib.parse.urlencode({"q": f'"{area}" local news', "hl": "en-US", "gl": "US", "ceid": "US:en"})
    return f"https://news.google.com/rss/search?{query}"


def _default_local_area() -> str:
    if os.environ.get("NEWS_LOCAL_AREA") is not None:
        configured = os.environ["NEWS_LOCAL_AREA"].strip()
        if configured:
            return configured
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return str(config.get("default_local_area", "")).strip()


def build_snapshot(local_area: str, now: datetime | None = None) -> dict[str, Any]:
    sources = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    feeds = [(feed, "global", "") for feed in sources.get("global", [])]
    if local_area:
        feeds.append(
            (
                {"name": f"Google News — Local: {local_area}", "url": _google_news_local_url(local_area)},
                "local",
                local_area,
            )
        )

    items: list[dict[str, str]] = []
    errors: list[dict[str, str]] = []
    for feed, scope, area in feeds:
        name = str(feed.get("name", "Unnamed source"))[:160]
        try:
            xml_data = _fetch(str(feed["url"]))
            items.extend(parse_feed(xml_data, name, scope, area))
        except (KeyError, OSError, urllib.error.URLError, ET.ParseError, ValueError) as exc:
            errors.append({"source": name, "error": str(exc)[:300]})
        time.sleep(0.1)

    if not items:
        raise RuntimeError(f"No headlines were retrieved from {len(feeds)} configured feeds")

    unique: dict[str, dict[str, str]] = {}
    for item in items:
        unique.setdefault(item["url"], item)
    ordered = list(unique.values())[:MAX_TOTAL_ITEMS]
    generated_at = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()
    return {
        "generated_at": generated_at,
        "local_area": local_area,
        "items": ordered,
        "feed_errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the static global/local news snapshot.")
    parser.add_argument("--local-area", default=None, help="City, region, or country for the local search.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    local_area = (args.local_area if args.local_area is not None else _default_local_area()).strip()
    if len(local_area) > 100:
        parser.error("--local-area must be 100 characters or fewer")

    snapshot = build_snapshot(local_area)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"Wrote {len(snapshot['items'])} headlines; "
        f"{len(snapshot['feed_errors'])} source errors; local area: {local_area or 'not set'}",
        file=sys.stdout,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
