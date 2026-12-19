import json

import pytest

from mcp_server import server


def test_list_headlines_filters_by_scope_and_query(tmp_path, monkeypatch) -> None:
    snapshot_path = tmp_path / "news.json"
    snapshot_path.write_text(
        json.dumps(
            {
                "generated_at": "2026-12-19T12:00:00+00:00",
                "local_area": "My City",
                "items": [
                    {"scope": "global", "title": "Global update", "publisher": "World"},
                    {"scope": "local", "title": "Local weather", "publisher": "City Paper", "area": "My City"},
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(server, "SNAPSHOT_PATH", snapshot_path)

    result = server.list_headlines(scope="local", query="weather", limit=20)

    assert result["local_area"] == "My City"
    assert result["count"] == 1
    assert result["items"][0]["title"] == "Local weather"


def test_list_headlines_clamps_limit_and_rejects_long_queries(tmp_path, monkeypatch) -> None:
    snapshot_path = tmp_path / "news.json"
    snapshot_path.write_text(json.dumps({"items": [{"scope": "global"}] * 60}), encoding="utf-8")
    monkeypatch.setattr(server, "SNAPSHOT_PATH", snapshot_path)

    assert server.list_headlines(limit=500)["count"] == 50
    with pytest.raises(ValueError, match="120 characters"):
        server.list_headlines(query="x" * 121)


def test_missing_snapshot_is_reported(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "SNAPSHOT_PATH", tmp_path / "missing.json")

    with pytest.raises(FileNotFoundError, match="Run scripts/build_news.py"):
        server.list_headlines()
