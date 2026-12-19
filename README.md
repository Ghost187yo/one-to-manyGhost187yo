# One-to-Many News

A browser-based news dashboard for global headlines and a configurable local
news snapshot. The application is built for lightweight Chromebook workflows:
GitHub Actions fetches RSS feeds on a schedule, and GitHub Pages serves the
resulting static site. No local Linux installation is required to use the
published site.

## What is in this repository

- `site/index.html` is the dashboard.
- `scripts/build_news.py` fetches configured RSS feeds and writes
  `site/data/news.json`.
- `news_sources.json` lists the global RSS sources.
- `news_config.json` holds the default local search area.
- `mcp_server/server.py` exposes the generated news snapshot as read-only MCP
  tools over stdio.
- `.github/workflows/news.yml` runs tests, refreshes the snapshot every three
  hours, and deploys the site to GitHub Pages.
- `Index.html` is an earlier automation/error-alert draft; it is not the
  running application.

## First-time setup

1. In GitHub, open **Settings → Pages** and set the build and deployment source
   to **GitHub Actions**.
2. Open **Actions → News snapshot and Pages → Run workflow**.
3. Optionally enter a city, region, or country in **local_area** to include a
   local-news search in that snapshot.
4. After the run succeeds, open the repository's **Deployments** or Pages link
   to use the dashboard.

The workflow also runs every three hours. To change the local area, run it
manually again with a new value. The static site shows the local area used for
the latest snapshot; it cannot detect or refresh a different visitor's location
on its own.

## News coverage and source behavior

The initial global collection uses Google News World, BBC World, NPR World, and
Al Jazeera RSS feeds. A local search uses Google News RSS for the city/region
provided to the workflow; results link to the original publishers. Additional
publisher feeds can be added to `news_sources.json`.

This is a configurable aggregator, not a guarantee of every news story or every
local publisher worldwide. Feed availability and licensing vary. The snapshot
records source errors and the dashboard shows them alongside the update time;
if every configured source fails, the build fails instead of publishing an
empty success.

## MCP access to the latest snapshot

The MCP server reads only the generated snapshot and has no write tools. Build
the snapshot first, install the dependencies, then run:

```sh
python -m pip install -r requirements.txt
python scripts/build_news.py --local-area "City, Region"
python -m mcp_server.server
```

The server uses stdio, which is suitable for a local MCP client. GitHub Pages
hosts only the static dashboard and does not host a persistent MCP endpoint.
For remote multi-model MCP access, deploy the server separately behind
authentication rather than exposing this local stdio server directly.

Run the test suite with:

```sh
python -m pytest -q
```

GitHub Actions runs these tests automatically on pushes and pull requests to
`main`.

## Project direction

Practical automation, multi-model AI workflows, and Python tooling built around
lightweight browser-based development. The work has grown from Git and Python
learning into reusable prompts, scheduled automation, and MCP-based access to
structured news data. The next steps are expanding trusted regional source
coverage and choosing a secure host if remote MCP access is needed.
