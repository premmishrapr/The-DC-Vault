#!/usr/bin/env python3
"""Standalone cloud orchestrator for The Redacted Files YouTube Shorts pipeline.

Flow:
1. On scheduled runs, enforce count_uploaded_today_ist(yt) < MAX_SHORTS_PER_DAY.
2. Read tab "Shorts Topics" from SHORTS_SHEET_ID; pick first Status == Pending row
   (unless SR_NO override is provided), skipping rows already in published.json.
3. Generate 46-54s documentary script (14-16 short lines, ~110-125 words, cliffhanger +
   seamless loop to line 1), seoTitle (<=95 chars #Shorts), description, tags,
   coverLineIndex, and shots via Gemini (gemini-2.5-flash with fallback models).
4. Run voice.py (edge-tts en-US-ChristopherNeural + word timings + low-pass tension bed).
5. Run render.mjs (1080x1920 @ 24fps dark-anime 2D canvas compositor + cover thumbnail).
6. When DRY_RUN is false: upload MP4 + custom thumbnail (4 retries) via YouTube Data
   API v3 using GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET / GOOGLE_REFRESH_TOKEN;
   when PRIVACY_STATUS != private, update published.json and Sheet Status -> Published.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import load_dotenv
from google import genai
from google.genai import types as genai_types
from google.auth.transport.requests import Request
from google.oauth2 import service_account
from google.oauth2.credentials import Credentials as OAuthCredentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

try:
    IST = ZoneInfo("Asia/Kolkata")
except ZoneInfoNotFoundError:
    IST = timezone(timedelta(hours=5, minutes=30))

ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"
AUDIO_DIR = ROOT_DIR / "audio"
OUTPUT_DIR = ROOT_DIR / "output"
PUBLISHED_PATH = ROOT_DIR / "published.json"

SHEET_TAB_NAME = "Shorts Topics"
VALID_PRESETS = (
    "dossierOpen",
    "warRoomBrief",
    "mapStrike",
    "timelineShift",
    "evidenceSplit",
    "verdictStamp",
)

DEFAULT_GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
]

YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]
SHEETS_SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def parse_bool(val: str | bool | None, default: bool = False) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return default
    return str(val).strip().lower() in {"1", "true", "yes", "y", "on"}


def col_index_to_a1(idx_zero_based: int) -> str:
    n = idx_zero_based + 1
    chars: list[str] = []
    while n > 0:
        n, rem = divmod(n - 1, 26)
        chars.append(chr(65 + rem))
    return "".join(reversed(chars))


def normalize_key(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip().lower())


def load_published_registry(path: Path = PUBLISHED_PATH) -> dict[str, Any]:
    if not path.exists():
        return {"channel": "The Redacted Files", "updated_at_utc": None, "items": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if "items" not in data or not isinstance(data["items"], list):
        data["items"] = []
    return data


def save_published_registry(data: dict[str, Any], path: Path = PUBLISHED_PATH) -> None:
    data["updated_at_utc"] = datetime.now(timezone.utc).isoformat()
    tmp_path = path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp_path, path)


def is_already_published(registry: dict[str, Any], sr_no: str, case_name: str) -> bool:
    norm_sr = normalize_key(sr_no)
    norm_case = normalize_key(case_name)
    for item in registry.get("items", []):
        if norm_sr and normalize_key(item.get("sr_no", "")) == norm_sr:
            return True
        item_name = item.get("case_name") or item.get("topic") or ""
        if norm_case and normalize_key(item_name) == norm_case:
            return True
    return False


def build_sheets_client() -> Any:
    raw = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
    if not raw:
        raise RuntimeError("Missing GOOGLE_SERVICE_ACCOUNT_JSON secret/env var")

    if raw.startswith("{"):
        info = json.loads(raw)
        creds = service_account.Credentials.from_service_account_info(info, scopes=SHEETS_SCOPES)
    else:
        sa_path = Path(raw)
        if not sa_path.exists():
            raise FileNotFoundError(f"Service account file not found: {sa_path}")
        creds = service_account.Credentials.from_service_account_file(str(sa_path), scopes=SHEETS_SCOPES)

    return build("sheets", "v4", credentials=creds, cache_discovery=False)


def build_youtube_client() -> Any:
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    refresh_token = os.getenv("GOOGLE_REFRESH_TOKEN", "").strip()

    if not (client_id and client_secret and refresh_token):
        raise RuntimeError(
            "Missing YouTube OAuth credentials (GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REFRESH_TOKEN)"
        )

    creds = OAuthCredentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=YOUTUBE_SCOPES,
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def count_uploaded_today_ist(yt: Any, now_ist: datetime | None = None) -> int:
    """Count videos uploaded to the authenticated channel on today's IST calendar date."""
    today_ist = (now_ist or datetime.now(IST)).astimezone(IST).date()

    channels_resp = yt.channels().list(part="contentDetails", mine=True).execute()
    channels = channels_resp.get("items") or []
    if not channels:
        raise RuntimeError("Authenticated YouTube account has no channels.")

    uploads_playlist_id = (
        channels[0]
        .get("contentDetails", {})
        .get("relatedPlaylists", {})
        .get("uploads")
    )
    if not uploads_playlist_id:
        return 0

    try:
        playlist_resp = (
            yt.playlistItems()
            .list(part="snippet,contentDetails", playlistId=uploads_playlist_id, maxResults=25)
            .execute()
        )
    except HttpError as err:
        if getattr(err, "status_code", None) == 404 or (err.resp and err.resp.status == 404):
            return 0
        raise

    count = 0
    for item in playlist_resp.get("items") or []:
        published_raw = (
            item.get("contentDetails", {}).get("videoPublishedAt")
            or item.get("snippet", {}).get("publishedAt")
        )
        if not published_raw:
            continue
        ts_utc = datetime.fromisoformat(published_raw.replace("Z", "+00:00"))
        if ts_utc.astimezone(IST).date() == today_ist:
            count += 1
    return count


def _resolve_header_map(headers: list[str]) -> dict[str, int]:
    norm_headers = [normalize_key(h) for h in headers]

    def find_col(aliases: tuple[str, ...]) -> int | None:
        for alias in aliases:
            if alias in norm_headers:
                return norm_headers.index(alias)
        return None

    mapping: dict[str, int] = {}
    candidates = {
        "sr_no": ("sr. no.", "sr no", "sr_no", "sr. no", "sr", "id", "no"),
        "case_name": ("case name", "case", "topic", "subject", "title"),
        "year": ("year", "era", "date", "timeline"),
        "category_region": ("category / region", "category/region", "category", "region", "niche"),
        "core_mystery": ("core mystery / operation", "core mystery", "mystery", "operation", "summary"),
        "key_twist": ("key twist & verified outcome", "key twist", "verified outcome", "twist", "outcome"),
        "video_hook": ("video hook / angle", "video hook", "hook / angle", "hook", "angle", "notes"),
        "status": ("status", "state"),
        "video_id": ("video id", "youtube video id", "yt video id", "video_id"),
        "video_url": ("video url", "youtube url", "url", "link"),
        "published_at": ("published at", "published_at", "timestamp"),
    }
    for key, aliases in candidates.items():
        col_idx = find_col(aliases)
        if col_idx is not None:
            mapping[key] = col_idx

    if "case_name" not in mapping or "status" not in mapping:
        raise RuntimeError(
            f'Sheet tab "{SHEET_TAB_NAME}" must include "Case Name" and "Status" columns. Found headers: {headers}'
        )
    return mapping


def fetch_target_row(
    sheets: Any,
    sheet_id: str,
    registry: dict[str, Any],
    requested_sr_no: str = "",
) -> tuple[dict[str, Any] | None, dict[str, int]]:
    range_name = f"'{SHEET_TAB_NAME}'!A1:Z"
    resp = sheets.spreadsheets().values().get(spreadsheetId=sheet_id, range=range_name).execute()
    rows = resp.get("values") or []
    if len(rows) < 2:
        return None, {}

    headers = rows[0]
    col_map = _resolve_header_map(headers)

    def cell(row: list[str], key: str) -> str:
        idx = col_map.get(key)
        if idx is None or idx >= len(row):
            return ""
        return str(row[idx]).strip()

    req_norm = normalize_key(requested_sr_no)

    for row_num, row in enumerate(rows[1:], start=2):
        case_name = cell(row, "case_name")
        if not case_name:
            continue
        sr_no = cell(row, "sr_no") or str(row_num - 1)
        row_payload = {
            "row_number": row_num,
            "sr_no": sr_no,
            "case_name": case_name,
            "year": cell(row, "year"),
            "category_region": cell(row, "category_region") or "Dark History & Geopolitics",
            "core_mystery": cell(row, "core_mystery"),
            "key_twist": cell(row, "key_twist"),
            "video_hook": cell(row, "video_hook"),
            "status": cell(row, "status"),
        }

        if req_norm:
            if normalize_key(sr_no) == req_norm or (
                sr_no.isdigit() and req_norm.isdigit() and int(sr_no) == int(req_norm)
            ):
                return row_payload, col_map
            continue

        if normalize_key(row_payload["status"]) == "pending":
            if is_already_published(registry, sr_no, case_name):
                print(
                    f"[orchestrate] Skipping Sr. No. {sr_no} ('{case_name}') — already in published.json."
                )
                continue
            return row_payload, col_map

    return None, col_map


def mark_sheet_row_published(
    sheets: Any,
    sheet_id: str,
    row_info: dict[str, Any],
    col_map: dict[str, int],
    video_id: str,
    video_url: str,
    published_at_ist: str,
) -> None:
    row_num = row_info["row_number"]
    updates: list[dict[str, Any]] = []

    def add_update(key: str, value: str) -> None:
        if key in col_map:
            col_a1 = col_index_to_a1(col_map[key])
            updates.append({
                "range": f"'{SHEET_TAB_NAME}'!{col_a1}{row_num}",
                "values": [[value]],
            })

    add_update("status", "Published")
    add_update("video_id", video_id)
    add_update("video_url", video_url)
    add_update("published_at", published_at_ist)

    if updates:
        sheets.spreadsheets().values().batchUpdate(
            spreadsheetId=sheet_id,
            body={"valueInputOption": "USER_ENTERED", "data": updates},
        ).execute()


def build_gemini_prompt(row_info: dict[str, Any], pacing_feedback: str = "") -> str:
    sr_no = str(row_info.get("sr_no") or "1")
    case_name = row_info["case_name"]
    year = row_info.get("year") or "Unknown"
    category_region = row_info.get("category_region") or "Dark History & Geopolitics"
    core_mystery = row_info.get("core_mystery") or ""
    key_twist = row_info.get("key_twist") or ""
    video_hook = row_info.get("video_hook") or ""
    feedback_block = f"\nPACING ADJUSTMENT REQUIRED: {pacing_feedback}" if pacing_feedback else ""
    case_num = sr_no.zfill(3) if sr_no.isdigit() else "001"

    return f"""You are the lead documentary scriptwriter and visual director for the English YouTube Shorts channel "The Redacted Files" (Dark History, Unsolved Mysteries & Geopolitics).

CASE DOSSIER:
- Case Name: {case_name}
- Year: {year}
- Category / Region: {category_region}
- Core Mystery / Operation: {core_mystery}
- Key Twist & Verified Outcome: {key_twist}
- Video Hook / Angle: {video_hook}{feedback_block}

Write a tense, literary, factually grounded 46–54 second documentary Short in strict JSON format.

STRICT FACTUAL & GEOGRAPHY RULES:
- Every sea, harbor, city, country, date, vessel, and historical outcome MUST strictly match the Case Dossier above. Never substitute a different sea, region, or event (for example, never confuse Karachi Harbor / Arabian Sea with the Black Sea).
- If a detail is not in the Case Dossier and not a verified historical fact of this exact case, keep it general rather than inventing specific locations or numbers.

STRICT REQUIREMENTS:
1. "lines": array of 14 to 16 crisp narration strings.
  - Total word count across all lines MUST be ~110–125 words (calibrated for 46–54s runtime with atmospheric pauses).
  - Line 1 must open mid-suspense based on the Video Hook / Angle.
  - Deliver verified dates, geopolitical/historical stakes, and the Key Twist & Verified Outcome with razor-sharp pacing.
  - The final line MUST end on a sharp cliffhanger that loops seamlessly right back into Line 1 (so rewatching feels continuous!).
  - Clean spoken English only (no markdown asterisks, brackets, or visual symbols in spoken lines).
2. "shots": array of shot objects aligned 1-to-1 (`lineIndex` 0 through len(lines)-1).
  - Each "preset" MUST be one of:
     "dossierOpen", "warRoomBrief", "mapStrike", "timelineShift", "evidenceSplit", "verdictStamp"
- Use at least 4 distinct presets. Start with "dossierOpen" or "warRoomBrief" and finish the final shot with "verdictStamp".
- Each shot object has:
  - "lineIndex": integer
  - "preset": preset name
  - "stamp": short uppercase stamp ("CLASSIFIED", "REDACTED", "EYES ONLY", or "DECLASSIFIED")
  - "tag": 3-4 word uppercase tactical label (e.g. "FILE // 1971-HARBOR")
  - "headline": 2-5 word visual title
  - "subline": concise location/year subtitle matching the dossier
  - "data": rich preset-specific metadata tailored to this exact case:
    - dossierOpen: {{ "subject": "...", "date": "...", "location": "...", "status": "...", "snippet": "...", "redactedWord": "..." }}
    - warRoomBrief: {{ "sector": "...", "frequency": "...", "alert": "..." }}
    - mapStrike: {{ "originLabel": "...", "targetLabel": "...", "coords": "...", "bearing": "...", "originX": 190, "originY": 440, "targetX": 680, "targetY": 220 }}
    - timelineShift: {{ "activeIndex": 0..3, "events": [ {{ "year": "...", "title": "...", "note": "..." }} ] }}
    - evidenceSplit: {{ "leftTitle": "...", "leftPoints": ["...", "...", "..."], "rightTitle": "...", "rightPoints": ["...", "...", "..."], "mismatchLabel": "CONFLICT" }}
    - verdictStamp: {{ "status": "...", "finding": "...", "question": "..." }}
3. Packaging metadata:
- "case_id": "TRF-{case_num}"
  - "seoTitle": punchy documentary title <= 95 characters ending with "#Shorts"
  - "description": 2-3 compelling sentences + hashtags (#Shorts #TheRedactedFiles ...)
  - "tags": array of 10-14 search tags (without #)
  - "coverLineIndex": 0-based integer index of the single strongest hook line for the cover thumbnail

Return ONLY valid JSON with keys: case_id, seoTitle, description, tags, coverLineIndex, lines, shots."""


def _build_default_shot_data(
    preset: str,
    line_text: str,
    row_info: dict[str, Any],
    idx: int,
) -> dict[str, Any]:
    case_name = row_info["case_name"]
    year = row_info.get("year") or "CLASSIFIED"
    category = row_info.get("category_region") or "Dark History & Geopolitics"
    twist = row_info.get("key_twist") or line_text

    if preset == "warRoomBrief":
        return {
            "sector": category,
            "frequency": f"CH-{10 + (idx % 9)}.4 MHz // ENCRYPTED",
            "alert": "CONDITION RED" if idx % 2 == 0 else "ACTIVE INTERCEPT",
        }
    if preset == "mapStrike":
        return {
            "originLabel": "LAUNCH SECTOR",
            "targetLabel": case_name[:18].upper(),
            "coords": f"{category[:24].upper()} // {year}",
            "bearing": f"VEC {110 + ((idx * 37) % 220)}° // {year}",
            "originX": 185,
            "originY": 450,
            "targetX": 640,
            "targetY": 230,
        }
    if preset == "timelineShift":
        return {
            "activeIndex": min(3, idx % 4),
            "events": [
                {"year": str(year), "title": case_name[:28].upper(), "note": (row_info.get("core_mystery") or line_text)[:42]},
                {"year": "PHASE II", "title": "TACTICAL ESCALATION", "note": line_text[:42]},
                {"year": "OUTCOME", "title": "VERIFIED IMPACT", "note": twist[:42]},
                {"year": "ARCHIVE", "title": "FILE RECORDED", "note": category[:42]},
            ],
        }
    if preset == "evidenceSplit":
        return {
            "leftTitle": "INITIAL BRIEF",
            "leftPoints": [
                (row_info.get("core_mystery") or line_text)[:60],
                f"Sector: {category[:48]}",
                f"Era: {str(year)[:48]}",
            ],
            "rightTitle": "VERIFIED RECORD",
            "rightPoints": [
                twist[:60],
                line_text[:60],
                "Declassified dossier log",
            ],
            "mismatchLabel": "CONFLICT",
        }
    if preset == "verdictStamp":
        return {
            "status": f"ARCHIVE STATUS // {year}",
            "finding": twist[:120],
            "question": f"HOW DID {case_name[:28].upper()} CHANGE THE BOARD?",
        }
    return {
        "subject": case_name[:32],
        "date": str(year)[:24],
        "location": category[:32],
        "status": "CLASSIFIED DOSSIER",
        "snippet": line_text[:120],
        "redactedWord": case_name[:24].upper(),
    }


def validate_and_normalize_script(
    payload: dict[str, Any],
    row_info: dict[str, Any],
) -> dict[str, Any]:
    case_name = row_info["case_name"]
    category = row_info.get("category_region") or "Dark History & Geopolitics"
    sr_no = str(row_info.get("sr_no") or "1")

    raw_lines = payload.get("lines")
    if not isinstance(raw_lines, list) or not (14 <= len(raw_lines) <= 16):
        raise ValueError(
            f"Expected 14-16 lines, got {len(raw_lines) if isinstance(raw_lines, list) else type(raw_lines)}"
        )

    normalized_lines: list[dict[str, Any]] = []
    word_count = 0
    for idx, entry in enumerate(raw_lines):
        text = entry.get("text", "") if isinstance(entry, dict) else str(entry)
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            raise ValueError(f"Line {idx} is empty")
        word_count += len(text.split())
        normalized_lines.append({"index": idx, "text": text, "display": text})

    if word_count < 85 or word_count > 160:
        raise ValueError(
            f"Word count {word_count} outside expected bounds (85..160) for ~110-125 word target"
        )

    raw_shots = payload.get("shots") or payload.get("scenePlan") or []
    if not isinstance(raw_shots, list) or len(raw_shots) < len(normalized_lines):
        raise ValueError("shots must match line count (14-16 shots)")

    normalized_shots: list[dict[str, Any]] = []
    for idx, line_obj in enumerate(normalized_lines):
        shot = raw_shots[idx] if idx < len(raw_shots) and isinstance(raw_shots[idx], dict) else {}
        preset = str(shot.get("preset", "")).strip()
        if preset not in VALID_PRESETS:
            preset = (
                "verdictStamp"
                if idx == len(normalized_lines) - 1
                else VALID_PRESETS[idx % (len(VALID_PRESETS) - 1)]
            )
        raw_data = shot.get("data") if isinstance(shot.get("data"), dict) else {}
        merged_data = _build_default_shot_data(preset, line_obj["text"], row_info, idx)
        for k, v in raw_data.items():
            if v is not None and v != "":
                merged_data[k] = v

        normalized_shots.append({
            "lineIndex": idx,
            "preset": preset,
            "stamp": str(
                shot.get("stamp") or ("REDACTED" if preset == "verdictStamp" else "CLASSIFIED")
            ).upper(),
            "tag": str(shot.get("tag") or f"EXHIBIT // {idx + 1:02d}").upper(),
            "headline": str(shot.get("headline") or case_name[:42]).strip(),
            "subline": str(shot.get("subline") or category).strip(),
            "data": merged_data,
        })

    normalized_shots[-1]["preset"] = "verdictStamp"
    normalized_shots[-1]["stamp"] = "DECLASSIFIED"

    seo_title = str(payload.get("seoTitle") or payload.get("title") or f"{case_name} #Shorts").strip()
    if "#shorts" not in seo_title.lower():
        seo_title = f"{seo_title[:86].rstrip()} #Shorts"
    if len(seo_title) > 95:
        base = re.sub(r"\s*#shorts\b", "", seo_title, flags=re.IGNORECASE).strip()
        seo_title = f"{base[:86].rstrip()} #Shorts"

    description = str(
        payload.get("description") or f"{case_name}\n\n#Shorts #TheRedactedFiles"
    ).strip()
    if "#shorts" not in description.lower():
        description = f"{description}\n\n#Shorts #TheRedactedFiles"

    raw_tags = payload.get("tags") or [
        "the redacted files",
        "dark history",
        "unsolved mystery",
        "geopolitics",
        "shorts",
    ]
    tags: list[str] = []
    total_tag_chars = 0
    for t in raw_tags:
        clean_t = re.sub(r"^#", "", str(t).strip())
        if clean_t and clean_t.lower() not in {x.lower() for x in tags}:
            if total_tag_chars + len(clean_t) + 1 <= 460:
                tags.append(clean_t)
                total_tag_chars += len(clean_t) + 1

    cover_idx = int(payload.get("coverLineIndex") or 0)
    cover_idx = max(0, min(len(normalized_lines) - 1, cover_idx))

    case_num = sr_no.zfill(3) if sr_no.isdigit() else "001"
    return {
        "sr_no": sr_no,
        "case_id": str(payload.get("case_id") or f"TRF-{case_num}"),
        "year": row_info.get("year", ""),
        "category": category,
        "topic": case_name,
        "seoTitle": seo_title,
        "description": description,
        "tags": tags,
        "coverLineIndex": cover_idx,
        "word_count": word_count,
        "lines": normalized_lines,
        "shots": normalized_shots,
    }


def generate_script_with_gemini(
    row_info: dict[str, Any],
    pacing_feedback: str = "",
) -> dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY secret/env var")

    env_models = os.getenv("GEMINI_MODELS", "").strip()
    models = (
        [m.strip() for m in env_models.split(",") if m.strip()]
        if env_models
        else list(DEFAULT_GEMINI_MODELS)
    )

    client = genai.Client(api_key=api_key)
    prompt = build_gemini_prompt(row_info, pacing_feedback=pacing_feedback)

    errors: list[str] = []
    for model_name in models:
        for attempt in range(1, 3):
            try:
                print(f"[gemini] Generating script with {model_name} (attempt {attempt})...")
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=genai_types.GenerateContentConfig(
                        temperature=0.65,
                        response_mime_type="application/json",
                    ),
                )
                raw_text = (response.text or "").strip()
                if raw_text.startswith("```"):
                    raw_text = re.sub(
                        r"^```(?:json)?\s*|\s*```$", "", raw_text, flags=re.DOTALL
                    ).strip()
                parsed = json.loads(raw_text)
                validated = validate_and_normalize_script(parsed, row_info)
                validated["gemini_model"] = model_name
                print(
                    f"[gemini] Validated ({len(validated['lines'])} lines, "
                    f"{validated['word_count']} words, model={model_name})"
                )
                return validated
            except Exception as exc:  # noqa: BLE001
                err_msg = f"{model_name} attempt {attempt}: {exc}"
                errors.append(err_msg)
                print(f"[gemini] Warning: {err_msg}", file=sys.stderr)
                time.sleep(2 * attempt)

    raise RuntimeError("All Gemini fallback models failed:\n" + "\n".join(errors))


def build_offline_mock_script(row_info: dict[str, Any]) -> dict[str, Any]:
    case_name = row_info["case_name"]
    year = row_info.get("year") or "1962"
    sr_no = str(row_info.get("sr_no") or "1")
    lines = [
        f"That secret vault order regarding {case_name} never truly vanished.",
        f"In {year}, seventeen stamped dispatches disappeared from a defense vault.",
        "At midnight, every northern radar station went dark simultaneously.",
        "Operators logged an encrypted signal pulsing for eleven minutes.",
        "An unmarked aircraft launched under false clearance over open sea.",
        "Its pilot sent zero distress calls before vanishing off radar.",
        "Official briefings blamed a routine weather balloon test.",
        "Yet secret memos placed armed recovery teams onsite within hours.",
        "Forty-two witness pages were sealed under emergency orders.",
        "Years later, a cryptographer traced that frequency to covert broadcasts.",
        "Sonar scans uncovered strange rings beneath the ocean trench.",
        "Before scientists arrived, the corridor became restricted airspace.",
        "No surviving ledger names the crew or recovered cargo.",
        "Every clue still circles back to one chilling truth.",
        "And that explains why someone buried...",
    ]
    presets = [
        "dossierOpen", "dossierOpen", "warRoomBrief", "warRoomBrief",
        "mapStrike", "mapStrike", "evidenceSplit", "evidenceSplit",
        "timelineShift", "timelineShift", "mapStrike", "evidenceSplit",
        "dossierOpen", "warRoomBrief", "verdictStamp",
    ]
    shots = [
        {
            "lineIndex": i,
            "preset": preset,
            "stamp": "DECLASSIFIED" if preset == "verdictStamp" else "CLASSIFIED",
            "tag": f"FILE // {i + 1:02d}",
            "headline": case_name.upper()[:38],
            "subline": f"{row_info.get('category_region', 'ARCHIVE')} // {year}",
            "data": {},
        }
        for i, preset in enumerate(presets)
    ]

    return validate_and_normalize_script(
        {
            "case_id": f"TRF-{sr_no.zfill(3) if sr_no.isdigit() else '001'}",
            "seoTitle": f"{case_name}: The Declassified Dossier #Shorts",
            "description": f"Declassified intelligence briefing on {case_name}.\n\n#Shorts #TheRedactedFiles",
            "tags": ["the redacted files", "dark history", "unsolved mystery", "geopolitics", "shorts"],
            "coverLineIndex": 0,
            "lines": lines,
            "shots": shots,
        },
        row_info=row_info,
    )


def run_subprocess(cmd: list[str], desc: str) -> None:
    print(f"[exec] Running {desc}...")
    proc = subprocess.run(cmd, cwd=str(ROOT_DIR), check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"{desc} failed with exit code {proc.returncode}")


def upload_video_to_youtube(
    yt: Any,
    video_path: Path,
    script_data: dict[str, Any],
    privacy_status: str,
) -> str:
    category_id = os.getenv("YT_CATEGORY_ID", "27")
    body = {
        "snippet": {
            "title": script_data["seoTitle"],
            "description": script_data["description"],
            "tags": script_data["tags"],
            "categoryId": category_id,
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(
        str(video_path),
        mimetype="video/mp4",
        chunksize=8 * 1024 * 1024,
        resumable=True,
    )
    try:
        request = yt.videos().insert(part="snippet,status", body=body, media_body=media)
        response = None
        retry_count = 0
        while response is None:
            try:
                status, response = request.next_chunk()
                if status:
                    print(f"[youtube] Upload progress: {int(status.progress() * 100)}%")
            except HttpError as err:
                if err.resp and err.resp.status in {500, 502, 503, 504} and retry_count < 4:
                    retry_count += 1
                    wait_s = 5 * (2 ** (retry_count - 1))
                    print(f"[youtube] Transient HTTP {err.resp.status}; retrying in {wait_s}s...")
                    time.sleep(wait_s)
                    continue
                raise
    finally:
        if getattr(media, "_fd", None):
            media._fd.close()

    video_id = response.get("id")
    if not video_id:
        raise RuntimeError(f"YouTube upload returned no video id: {response}")
    print(f"[youtube] Uploaded: [https://www.youtube.com/shorts/](https://www.youtube.com/shorts/){video_id} (privacy={privacy_status})")
    return video_id


def upload_thumbnail_with_retries(
    yt: Any,
    video_id: str,
    thumb_path: Path,
    max_retries: int = 4,
) -> bool:
    """Upload custom cover thumbnail with up to 4 retries (5 total attempts)."""
    if not thumb_path.exists():
        print(f"[youtube] Warning: thumbnail missing at {thumb_path}; skipping.", file=sys.stderr)
        return False

    total_attempts = 1 + max_retries
    for attempt in range(1, total_attempts + 1):
        media = MediaFileUpload(str(thumb_path), mimetype="image/jpeg")
        try:
            yt.thumbnails().set(videoId=video_id, media_body=media).execute()
            print(f"[youtube] Thumbnail uploaded on attempt {attempt}/{total_attempts}.")
            return True
        except HttpError as err:
            status_code = err.resp.status if err.resp else None
            if status_code == 403:
                print(
                    "[youtube] Warning: channel lacks custom thumbnail permission (HTTP 403); video remains uploaded.",
                    file=sys.stderr,
                )
                return False
            if attempt < total_attempts:
                wait_s = 5 * (2 ** (attempt - 1))
                print(
                    f"[youtube] Thumbnail attempt {attempt}/{total_attempts} failed (HTTP {status_code}); retrying in {wait_s}s...",
                    file=sys.stderr,
                )
                time.sleep(wait_s)
            else:
                print(f"[youtube] Thumbnail failed after {max_retries} retries: {err}", file=sys.stderr)
        except Exception as exc:  # noqa: BLE001
            if attempt < total_attempts:
                wait_s = 5 * (2 ** (attempt - 1))
                print(
                    f"[youtube] Thumbnail attempt {attempt}/{total_attempts} failed ({exc}); retrying in {wait_s}s...",
                    file=sys.stderr,
                )
                time.sleep(wait_s)
            else:
                print(f"[youtube] Thumbnail failed after {max_retries} retries: {exc}", file=sys.stderr)
        finally:
            if getattr(media, "_fd", None):
                media._fd.close()
    return False


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Orchestrate The Redacted Files Shorts pipeline.")
    parser.add_argument("--sr-no", default=os.getenv("SR_NO", ""), help="Specific Sr. No. row override")
    parser.add_argument(
        "--privacy-status",
        default=os.getenv("PRIVACY_STATUS", "public"),
        choices=["public", "unlisted", "private"],
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=parse_bool(os.getenv("DRY_RUN"), False),
    )
    parser.add_argument("--scheduled", action="store_true", help="Treat run as scheduled cron execution")
    parser.add_argument("--topic", default="", help="Local Case Name override (bypasses Google Sheet)")
    parser.add_argument("--category", default="Dark History & Geopolitics")
    parser.add_argument("--year", default="1962")
    parser.add_argument("--mock-script", action="store_true", help="Offline mock script (skip Gemini)")
    parser.add_argument("--synthetic-audio", action="store_true", help="Pass --synthetic to voice.py")
    return parser.parse_args()


def main() -> int:
    load_dotenv(ROOT_DIR / ".env")
    args = parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    is_scheduled = args.scheduled or (os.getenv("GITHUB_EVENT_NAME") == "schedule")
    max_shorts_per_day = int(os.getenv("MAX_SHORTS_PER_DAY", "2"))
    dry_run = bool(args.dry_run)

    registry = load_published_registry()
    yt = None

    if not dry_run:
        yt = build_youtube_client()
        uploaded_today = count_uploaded_today_ist(yt)
        print(f"[quota] Uploaded today (IST): {uploaded_today}/{max_shorts_per_day}")
        if is_scheduled and uploaded_today >= max_shorts_per_day:
            print(
                f"[quota] Daily cap reached ({uploaded_today} >= {max_shorts_per_day}) on scheduled run. Exiting cleanly."
            )
            return 0

    sheets = None
    sheet_id = os.getenv("SHORTS_SHEET_ID", "").strip()
    col_map: dict[str, int] = {}

    if args.topic:
        row_info = {
            "row_number": 0,
            "sr_no": args.sr_no or "1",
            "case_name": args.topic.strip(),
            "year": args.year,
            "category_region": args.category,
            "core_mystery": "",
            "key_twist": "",
            "video_hook": "",
            "status": "Pending",
        }
    else:
        if not sheet_id:
            raise RuntimeError("Missing SHORTS_SHEET_ID secret/env var")
        sheets = build_sheets_client()
        row_info, col_map = fetch_target_row(sheets, sheet_id, registry, requested_sr_no=args.sr_no)
        if not row_info:
            print(f"[sheet] No Pending rows available in '{SHEET_TAB_NAME}'. Exiting cleanly.")
            return 0

    print(
        f"[orchestrate] Sr. No.={row_info['sr_no']} | Case='{row_info['case_name']}' | "
        f"dry_run={dry_run} | privacy={args.privacy_status}"
    )

    script_path = DATA_DIR / "script.json"
    lines_path = DATA_DIR / "lines.json"
    mix_path = AUDIO_DIR / "mix.m4a"
    video_path = OUTPUT_DIR / "short.mp4"
    thumb_path = OUTPUT_DIR / "thumbnail.jpg"

    if args.mock_script:
        script_data = build_offline_mock_script(row_info)
    else:
        script_data = generate_script_with_gemini(row_info)

    script_path.write_text(json.dumps(script_data, indent=2, ensure_ascii=False), encoding="utf-8")

    voice_cmd = [
        sys.executable,
        str(ROOT_DIR / "voice.py"),
        "--script", str(script_path),
        "--lines-out", str(lines_path),
        "--mix-out", str(mix_path),
    ]
    if args.synthetic_audio:
        voice_cmd.append("--synthetic")
    run_subprocess(voice_cmd, "voice synthesis & low-pass tension bed mix")

    lines_meta = json.loads(lines_path.read_text(encoding="utf-8"))
    duration = float(lines_meta.get("total_duration", 0))

    if not args.mock_script and not args.synthetic_audio and (duration < 42.0 or duration > 57.0):
        direction = "longer (~122 words)" if duration < 42.0 else "tighter (~108 words)"
        feedback = (
            f"Previous draft ran {duration:.1f}s. Adjust {direction} across 14-16 short lines to land in 46-54s."
        )
        print(f"[orchestrate] {feedback}")
        script_data = generate_script_with_gemini(row_info, pacing_feedback=feedback)
        script_path.write_text(json.dumps(script_data, indent=2, ensure_ascii=False), encoding="utf-8")
        run_subprocess(voice_cmd, "voice synthesis & mix (pacing pass)")

    run_subprocess(
        [
            "node",
            str(ROOT_DIR / "render.mjs"),
            "--script", str(script_path),
            "--lines", str(lines_path),
            "--audio", str(mix_path),
            "--out", str(video_path),
            "--thumb", str(thumb_path),
        ],
        "Dark-Anime 2D Canvas compositor & FFmpeg encode",
    )

    if dry_run:
        print(f"[orchestrate] Dry run finished. Video: {video_path} | Cover: {thumb_path}")
        return 0

    assert yt is not None
    video_id = upload_video_to_youtube(yt, video_path, script_data, args.privacy_status)
    video_url = f"[https://www.youtube.com/shorts/](https://www.youtube.com/shorts/){video_id}"
    thumb_ok = upload_thumbnail_with_retries(yt, video_id, thumb_path, max_retries=4)

    if args.privacy_status != "private":
        now_ist_str = datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")
        if sheets is not None and row_info.get("row_number", 0) > 0:
            mark_sheet_row_published(
                sheets=sheets,
                sheet_id=sheet_id,
                row_info=row_info,
                col_map=col_map,
                video_id=video_id,
                video_url=video_url,
                published_at_ist=now_ist_str,
            )
            print(f"[sheet] Updated row {row_info['row_number']} Status -> Published.")

        registry["items"].append({
            "sr_no": row_info["sr_no"],
            "case_name": row_info["case_name"],
            "year": row_info.get("year", ""),
            "category_region": row_info.get("category_region", ""),
            "case_id": script_data["case_id"],
            "video_id": video_id,
            "url": video_url,
            "seoTitle": script_data["seoTitle"],
            "privacy_status": args.privacy_status,
            "thumbnail_uploaded": thumb_ok,
            "published_at_ist": now_ist_str,
            "published_at_utc": datetime.now(timezone.utc).isoformat(),
        })
        save_published_registry(registry)
        print(f"[orchestrate] Updated {PUBLISHED_PATH} and finished.")
    else:
        print("[orchestrate] Privacy is 'private'; skipped Sheet Status update & published.json.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
