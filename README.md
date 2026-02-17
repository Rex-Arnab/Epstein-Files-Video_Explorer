# Epstein Files - Media Explorer

A browser-based tool for exploring and viewing the 954 media files released by the U.S. Department of Justice as part of the Jeffrey Epstein case. All files are publicly available at [justice.gov/epstein](https://www.justice.gov/epstein/).

This project does not host, store, or redistribute any of the media files. It simply provides a browsable interface that streams content directly from justice.gov via an authenticated proxy.

## Features

- **Playlist View** — Sidebar file list with a YouTube-style video player (custom controls, keyboard shortcuts, seek, speed control)
- **Grid View** — Configurable grid layout (1-8 columns) with lazy-loaded video preview thumbnails
- **Search & Filter** — Filter by file extension (mp4, avi, mov, mp3), dataset (2, 8, 9, 10), watched status. Sort by file number, name, size, dataset, or extension
- **Watch Tracking** — Automatically marks videos as watched using localStorage. Stats modal shows progress per extension and dataset
- **Link Sharing** — Shareable deep links via URL hash (`#v=<file_num>`) that load directly to a specific video
- **Download** — Download individual files through the proxy
- **Age Verification** — Client-side age gate (18+) matching justice.gov's own verification
- **Responsive** — Works on desktop, tablet, and mobile. Sidebar becomes a slide-out drawer on small screens, touch-friendly controls
- **Auto-Cookie Proxy** — Python server automatically acquires Queue-IT cookies from justice.gov on startup, no manual cookie management needed

## File Overview

| File | Description |
|---|---|
| `index.html` | Single-page application (HTML + TailwindCSS + vanilla JS) |
| `server.py` | Python proxy server — serves static files and proxies video requests to justice.gov with auto-acquired cookies |
| `media_files.json` | Metadata for all 954 media files (URL, size, extension, dataset, file number) |
| `data/` | Source CSV and JSON data files from scraping |
| `Dockerfile` | Container image for full-stack deployment |
| `docker-compose.yml` | One-command local/production setup |

## Media Files Breakdown

| Extension | Count | Notes |
|---|---|---|
| .avi | 719 | Not playable in browser — download to view |
| .mp4 | 231 | Plays in browser |
| .mov | 3 | Plays in browser |
| .mp3 | 1 | Plays in browser |

Across 4 datasets: DataSet 2, DataSet 8, DataSet 9, DataSet 10.

## Quick Start

### Docker (recommended)

```bash
docker compose up --build
```

Open http://localhost:8000

### Python (no Docker)

```bash
python3 server.py
```

Open http://localhost:8000

No external dependencies required — `server.py` uses only the Python standard library.

## How It Works

1. On startup, `server.py` sends a request to justice.gov to acquire a Queue-IT cookie (Akamai CDN hands it out via a `Set-Cookie` header on a 302 redirect)
2. The server injects `justiceGovAgeVerified=true` alongside the Queue-IT cookie for all proxied requests
3. Requests to `/video/*` are proxied to `https://www.justice.gov/epstein/files/*` with the acquired cookies
4. Cookies auto-refresh every 20 hours (they expire after ~24 hours)
5. The frontend fetches `media_files.json` on load and renders the UI

## Keyboard Shortcuts

| Key | Action |
|---|---|
| Space / K | Play / Pause |
| J / L | Rewind / Forward 10s |
| Arrow Left / Right | Seek ±5s |
| Arrow Up / Down | Volume ±5% |
| F | Fullscreen |
| M | Mute |
| N / P | Next / Previous video |
| 0-9 | Seek to 0%-90% |
| / | Focus search |
| ? | Show shortcuts |

## Deployment

On push to `main`/`master`, the GitHub Actions workflow builds a Docker image and pushes it to GitHub Container Registry:

```bash
docker pull ghcr.io/rex-arnab/epstein-files-video_explorer:latest
docker run -p 8000:8000 ghcr.io/rex-arnab/epstein-files-video_explorer:latest
```

## Disclaimer

**I do not own any of the videos or resources presented through this tool.** All media files are the property of the U.S. Department of Justice and are publicly hosted at [justice.gov/epstein](https://www.justice.gov/epstein/). This project is solely a browsing and investigation tool that provides a more accessible interface to publicly released files. No content is hosted, modified, or redistributed by this project.

If the U.S. Department of Justice requests the removal of this project, it will be taken down immediately.

This tool is intended for journalists, researchers, and members of the public exercising their right to access public court records.
