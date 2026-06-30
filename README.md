# IPTV Hub

IPTV Hub is a production-quality, open-source Stremio-compatible add-on server written in Python using FastAPI. It aggregates public IPTV playlists from IPTV-org (and optional custom M3U files) and exposes them through the Stremio Add-on API.

> **Note**: This server **does not proxy or rebroadcast video streams**. It only provides metadata and direct stream URLs.

---

## Features

- **Stremio & Nuvio Support**: Fully compliant with the Stremio Add-on protocol.
- **Curated Streams Ingest**: Uses IPTV-org's structured channel, feed, stream, and logo APIs so alternate streams and language metadata are preserved.
- **Audience Selection**: Includes every Philippine stream plus English-language streams from the rest of the world by default.
- **Client-Friendly Catalogs**: Exposes separate Philippines and International English catalogs, with category, search, and pagination support.
- **Dynamic Search**: Accent-insensitive and case-insensitive fuzzy channel search.
- **Split Catalogs**: Dynamic discover catalogs split by **Category** (dropdown of 26 topics) and **Country** (dropdown of top 30 countries + an "Other" option matching all remaining regions).
- **Background Worker**: Daily playlist updates and database metadata refreshes + 6-hourly asynchronous stream health checks.
- **Smart Stream Resolution**: Playback endpoints prioritize verified online streams, HTTPS URLs, highest resolutions (4K > 1080p > 720p > SD), and low latencies.
- **CORS Middleware**: Pre-configured CORS headers enabling direct video player connections.
- **Proxy Headers**: Injects User-Agent and Referrer headers transparently using Stremio's `behaviorHints.proxyHeaders` proxy.
- **telemetry Status**: Exposes telemetry cache metadata and database metrics on `/status`.

---

## Technology Stack

- **Language**: Python 3.13+
- **Web framework**: FastAPI
- **Database**: SQLite (managed with asynchronous SQLAlchemy 2.0 + aiosqlite)
- **Background Jobs**: APScheduler
- **Logger**: Loguru
- **Testing**: Pytest + HTTPX AsyncClient

---

## Configuration

The application is configured using environment variables. You can copy `.env.example` to `.env` and adjust the variables:

| Variable | Default | Description |
|---|---|---|
| `PORT` | `8000` | Port for the web server to listen on. |
| `DATABASE_URL` | `sqlite+aiosqlite:///iptv_hub.db` | Async database URL. |
| `UPDATE_INTERVAL_HOURS` | `24` | Hours between IPTV-org database refreshes. |
| `HEALTH_INTERVAL_HOURS` | `6` | Hours between stream ping health checks. |
| `ENABLE_EPG` | `false` | Enable Electronic Program Guide placeholder. |
| `LOG_LEVEL` | `INFO` | Standard log level (DEBUG, INFO, WARNING, ERROR). |
| `LOCAL_M3U_PATH` | *(empty)* | Optional local path to an `.m3u` file to import. |
| `REMOTE_M3U_URLS` | *(empty)* | Optional comma-separated list of remote M3U playlist URLs. |
| `IPTV_ORG_COUNTRIES` | `PH` | Comma-separated ISO country codes whose channels are included in every available language. |
| `IPTV_ORG_INTERNATIONAL_LANGUAGES` | `eng` | Comma-separated IPTV-org language codes included from all other countries. |

---

## Installation & Running

### 1. Local Setup

First, install the dependencies:
```bash
pip install -r requirements.txt
```

Run the server locally using Uvicorn:
```bash
uvicorn app.main:app --reload
```
The server will start on `http://localhost:8000`. On boot, the server will create the database tables and start the initial sync task asynchronously in the background.

### 2. Docker Compose (Recommended)

Run the server with Docker Compose in a single command:
```bash
docker-compose up -d --build
```
This mounts the database in a local `./data` folder, keeping the cache persistent across updates.

---

## Stremio / Nuvio Installation

To install the add-on on Stremio or Nuvio:
1. Copy the manifest URL of your deployed IPTV Hub:
   `http://your-server-ip:8000/manifest.json`
2. Open Stremio, go to **Add-ons**, paste the URL into the search bar, and click **Install**.
3. In Nuvio, paste the URL into the **Add-ons/Plugins** field on your dashboard.
