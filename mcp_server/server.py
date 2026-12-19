import json
import os
from pathlib import Path
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP


SNAPSHOT_PATH = Path(
    os.environ.get(
        "NEWS_SNAPSHOT_PATH",
        Path(__file__).resolve().parents[1] / "site" / "data" / "news.json",
    )
).resolve()

mcp = FastMCP("one-to-many-news", stateless_http=False, json_response=False)


def _read_snapshot() -> dict[str, Any]:
    if not SNAPSHOT_PATH.is_file():
        raise FileNotFoundError(
            f"News snapshot not found at {SNAPSHOT_PATH}. "
            "Run scripts/build_news.py first."
        )
    data = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("News snapshot has an invalid format")
    return data


@mcp.tool()
def list_headlines(
    scope: Literal["all", "global", "local"] = "all",
    query: str = "",
    limit: int = 20,
) -> dict[str, Any]:
    """List recent headlines from the latest generated global/local news snapshot."""
    if scope not in {"all", "global", "local"}:
        raise ValueError("scope must be all, global, or local")
    if len(query) > 120:
        raise ValueError("query must be 120 characters or fewer")
    bounded_limit = max(1, min(limit, 50))
    snapshot = _read_snapshot()
    normalized_query = query.casefold()
    results = [
        item
        for item in snapshot["items"]
        if isinstance(item, dict)
        and (scope == "all" or item.get("scope") == scope)
        and (
            not normalized_query
            or normalized_query
            in " ".join(
                str(item.get(key, ""))
                for key in ("title", "publisher", "source", "area")
            ).casefold()
        )
    ]
    return {
        "generated_at": snapshot.get("generated_at", ""),
        "local_area": snapshot.get("local_area", ""),
        "count": min(len(results), bounded_limit),
        "items": results[:bounded_limit],
    }


@mcp.resource("news://latest")
def latest_news() -> dict[str, Any]:
    """Return the latest global/local news snapshot."""
    return _read_snapshot()


if __name__ == "__main__":
    mcp.run(transport="stdio")
