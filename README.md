# The Redacted Files — `redacted-archives-cloud`

Standalone, fast, fault-tolerant GitHub Actions YouTube Shorts automation for **The Redacted Files** (*Dark History, Unsolved Mysteries & Geopolitics*).

## Architecture

- **`.github/workflows/shorts-daily.yml`**: Scheduled twice daily at **1:00 PM IST (`30 7 * * *` UTC)** and **8:00 PM IST (`30 14 * * *` UTC)** plus manual `workflow_dispatch` (`sr_no`, `privacy_status`, `dry_run`), `timeout-minutes: 20`, `MAX_SHORTS_PER_DAY: '2'`, `/dev/shm` 2G remount, `FFmpeg`, `Xvfb :99`, `Google Chrome`, `Node.js 22`, and `Python 3.11`.
- **`assets/plates.mjs` + `compositor.html` + `render.mjs`**: Fast `1080x1920` (`9:16`), `24 FPS` HTML5 2D Canvas compositor over locally cached dark-anime war-room SVG plates (`WORKERS=4` parallel chunk workers inside one persistent Chromium process, piped to `ffmpeg` `libx264 -preset veryfast -crf 22 yuv420p`). Supports all 6 scene presets (`dossierOpen`, `warRoomBrief`, `mapStrike`, `timelineShift`, `evidenceSplit`, `verdictStamp`) and generates `output/thumbnail.jpg`.
- **`voice.py`**: Synthesizes narration with `edge-tts` (`en-US-ChristopherNeural`), writes word timestamps to `data/lines.json`, and mixes a subtle dark low-pass tension bed underneath via `ffmpeg` into `audio/mix.m4a`.
- **`orchestrate.py`**: Reads tab `Shorts Topics` from `SHORTS_SHEET_ID`, checks `count_uploaded_today_ist(yt) < MAX_SHORTS_PER_DAY` on scheduled runs, generates a 46–54s looping cliffhanger script (14–16 lines, ~110–125 words) + `seoTitle`, `description`, `tags`, `coverLineIndex`, and `shots` via Gemini (`gemini-2.5-flash` with fallback to `gemini-2.5-flash-lite` & `gemini-2.0-flash`), uploads video + custom thumbnail (4 retries) using YouTube Data API v3, updates `published.json`, and marks Sheet `Status = Published` (when `DRY_RUN=false` and `PRIVACY_STATUS!=private`).

## GitHub Repository Secrets

| Secret | Description |
| --- | --- |
| `GEMINI_API_KEY` | Google AI Studio API key |
| `SHORTS_SHEET_ID` | Google Spreadsheet ID containing tab `Shorts Topics` |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | Service account JSON string with Editor access to the spreadsheet |
| `GOOGLE_CLIENT_ID` | Google Cloud OAuth 2.0 Client ID |
| `GOOGLE_CLIENT_SECRET` | Google Cloud OAuth 2.0 Client Secret |
| `GOOGLE_REFRESH_TOKEN` | Refresh token authorized for **The Redacted Files** Brand Account (`python scripts/get_youtube_token.py`) |

## Local Verification

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
npm install
python tests/smoke_test.py
```
