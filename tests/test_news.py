import json
from datetime import datetime, timezone

import pytest

from scripts import build_news


RSS = b"""<?xml version="1.0"?>
<rss version="2.0"><channel><item>
<title><![CDATA[Local &amp; world <b>update</b>]]></title>
<link>https://news.example/story</link>
<pubDate>Sat, 19 Dec 2026 12:00:00 GMT</pubDate>
<source>Example Publisher</source>
</item></channel></rss>"""


def test_parse_feed_normalizes_headline_and_metadata() -> None:
    items = build_news.parse_feed(RSS, "Example Feed", "local", "My City")

    assert items == [
        {
            "title": "Local & world update",
            "url": "https://news.example/story",
            "publisher": "Example Publisher",
            "source": "Example Feed",
            "scope": "local",
            "area": "My City",
            "published": "2026-12-19T12:00:00+00:00",
        }
    ]


def test_local_google_news_query_includes_area() -> None:
    url = build_news._google_news_local_url("New Town, Example")

    assert "New+Town%2C+Example" in url
    assert url.startswith("https://news.google.com/rss/search?")


def test_build_snapshot_records_partial_source_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        build_news,
        "_fetch",
        lambda url: RSS if "My+City" in url else (_ for _ in ()).throw(OSError("temporary failure")),
    )
    monkeypatch.setattr(build_news.time, "sleep", lambda _: None)
    fixed_now = datetime(2026, 12, 19, tzinfo=timezone.utc)

    snapshot = build_news.build_snapshot("My City", now=fixed_now)

    assert snapshot["generated_at"] == "2026-12-19T00:00:00+00:00"
    assert snapshot["local_area"] == "My City"
    assert snapshot["items"]
    assert snapshot["items"][-1]["scope"] == "local"
    assert snapshot["feed_errors"]


def test_build_snapshot_fails_when_all_sources_fail(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(build_news, "_fetch", lambda _: (_ for _ in ()).throw(OSError("offline")))
    monkeypatch.setattr(build_news.time, "sleep", lambda _: None)

    with pytest.raises(RuntimeError, match="No headlines were retrieved"):
        build_news.build_snapshot("")


def test_output_snapshot_is_json_serializable() -> None:
    snapshot = {
        "generated_at": "2026-12-19T00:00:00+00:00",
        "local_area": "",
        "items": [],
        "feed_errors": [],
    }

    assert json.loads(json.dumps(snapshot)) == snapshot
