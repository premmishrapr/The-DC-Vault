#!/usr/bin/env python3
# Path: orchestrate.py
"""End-to-end cloud orchestrator for The Redacted Files YouTube Shorts pipeline."""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from google import genai
from google.genai import types as genai_types
from google.oauth2 import service_account
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from voice import build_voice_and_timings

IST = ZoneInfo("Asia/Kolkata")
ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"
AUDIO_DIR = ROOT_DIR / "audio"
OUTPUT_DIR = ROOT_DIR / "output"
SHOTS_DIR = ROOT_DIR / "cache" / "episode_shots"
PUBLISHED_PATH = ROOT_DIR / "published.json"

SCRIPT_PATH = DATA_DIR / "script.json"
LINES_PATH = DATA_DIR / "lines.json"
MIX_PATH = AUDIO_DIR / "mix.m4a"
SHORT_MP4_PATH = OUTPUT_DIR / "short.mp4"
THUMB_JPG_PATH = OUTPUT_DIR / "thumbnail.jpg"

DEFAULT_SHEET_TAB = "Shorts Topics"
DEFAULT_MAX_SHORTS_PER_DAY = 2
DEFAULT_GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
    "gemini-3-flash-preview",
    "gemini-3.1-flash-lite-preview",
]

VALID_PRESETS = {
    "dossierOpen",
    "warRoomBrief",
    "mapStrike",
    "timelineShift",
    "evidenceSplit",
    "verdictStamp",
}


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def parse_max_shorts_per_day() -> int:
    raw = (os.getenv("MAX_SHORTS_PER_DAY") or "").strip()
    if not raw:
        return DEFAULT_MAX_SHORTS_PER_DAY
    try:
        val = int(raw)
        return val if val > 0 else DEFAULT_MAX_SHORTS_PER_DAY
    except ValueError:
        return DEFAULT_MAX_SHORTS_PER_DAY


def load_published_log() -> list[dict[str, Any]]:
    if not PUBLISHED_PATH.exists():
        return []
    try:
        data = json.loads(PUBLISHED_PATH.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and isinstance(data.get("entries"), list):
            return data["entries"]
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] Could not parse published.json ({exc}); starting fresh list.", file=sys.stderr)
    return []


def save_published_log(entries: list[dict[str, Any]]) -> None:
    PUBLISHED_PATH.write_text(
        json.dumps(entries, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def count_uploaded_today_ist(entries: list[dict[str, Any]], today_str: str) -> int:
    count = 0
    for item in entries:
        if not isinstance(item, dict):
            continue
        if item.get("dry_run") is True:
            continue
        if not item.get("video_id"):
            continue
        ts_ist = str(item.get("published_at_ist") or "")
        if ts_ist.startswith(today_str):
            count += 1
            continue
        ts_utc = str(item.get("published_at_utc") or "")
        if ts_utc:
            try:
                dt_ist = datetime.fromisoformat(ts_utc.replace("Z", "+00:00")).astimezone(IST)
                if dt_ist.strftime("%Y-%m-%d") == today_str:
                    count += 1
            except ValueError:
                pass
    return count


def get_sheets_service():
    sa_json = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
    if not sa_json:
        raise RuntimeError("Missing GOOGLE_SERVICE_ACCOUNT_JSON environment variable.")
    info = json.loads(sa_json)
    creds = service_account.Credentials.from_service_account_info(
        info,
        scopes=["https://www.googleapis.com/auth/spreadsheets"],
    )
    return build("sheets", "v4", credentials=creds, cache_discovery=False)


def get_youtube_service():
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    refresh_token = os.getenv("GOOGLE_REFRESH_TOKEN", "").strip()
    if not (client_id and client_secret and refresh_token):
        raise RuntimeError(
            "Missing YouTube OAuth credentials (GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REFRESH_TOKEN)."
        )
    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def fetch_target_topic_row(sheets_svc, sheet_id: str, sr_no_override: str) -> dict[str, Any]:
    tab_name = os.getenv("SHORTS_SHEET_TAB", DEFAULT_SHEET_TAB).strip() or DEFAULT_SHEET_TAB
    range_name = f"'{tab_name}'!A:Z"
    resp = sheets_svc.spreadsheets().values().get(spreadsheetId=sheet_id, range=range_name).execute()
    values = resp.get("values") or []
    if len(values) < 2:
        raise RuntimeError(f"Sheet tab '{tab_name}' has no data rows.")

    headers = [str(h).strip() for h in values[0]]
    header_map = {h.lower(): idx for idx, h in enumerate(headers) if h}

    def col_idx(*candidates: str) -> int | None:
        for c in candidates:
            if c.lower() in header_map:
                return header_map[c.lower()]
        return None

    sr_col = col_idx("sr. no.", "sr no", "sr_no", "s.no.", "sno", "id")
    if sr_col is None:
        sr_col = 0
    topic_col = col_idx("case name", "topic", "title", "subject", "case")
    if topic_col is None:
        topic_col = 1
    cat_col = col_idx("category / region", "category", "genre", "type")
    year_col = col_idx("year", "era", "date", "period")
    status_col = col_idx("status", "state")
    mystery_col = col_idx("core mystery / operation", "mystery", "operation", "summary")
    twist_col = col_idx("key twist & verified outcome", "twist", "outcome", "finding")
    hook_col = col_idx("video hook / angle", "notes", "angle", "hook", "context", "details")
    vid_col = col_idx("youtube_id", "video_id", "youtube id", "video id")
    url_col = col_idx("youtube_url", "video_url", "youtube url", "url")
    pub_col = col_idx("published_at", "published at", "published_date")

    def cell(row: list[Any], idx: int | None) -> str:
        if idx is None or idx >= len(row):
            return ""
        return str(row[idx]).strip()

    target_sr = sr_no_override.strip()
    chosen_row_num: int | None = None
    chosen_row: list[Any] | None = None

    for r_offset, row in enumerate(values[1:], start=2):
        if not any(str(c).strip() for c in row):
            continue
        row_sr = cell(row, sr_col)
        row_topic = cell(row, topic_col)
        row_status = cell(row, status_col)

        if target_sr:
            if row_sr == target_sr or row_sr.lstrip("0") == target_sr.lstrip("0"):
                chosen_row_num = r_offset
                chosen_row = row
                break
        else:
            if not row_topic:
                continue
            if row_status.lower() in {"", "pending", "queued", "ready", "draft"}:
                chosen_row_num = r_offset
                chosen_row = row
                break

    if chosen_row is None or chosen_row_num is None:
        if target_sr:
            raise RuntimeError(f"No matching row found for SR_NO='{target_sr}' in '{tab_name}'.")
        raise RuntimeError(f"No Pending topic row found in '{tab_name}'.")

    mystery_txt = cell(row=chosen_row, idx=mystery_col)
    twist_txt = cell(row=chosen_row, idx=twist_col)
    hook_txt = cell(row=chosen_row, idx=hook_col)

    combined_notes_parts = []
    if hook_txt:
        combined_notes_parts.append(f"Hook/Angle: {hook_txt}")
    if mystery_txt:
        combined_notes_parts.append(f"Core Mystery/Facts: {mystery_txt}")
    if twist_txt:
        combined_notes_parts.append(f"Verified Twist/Outcome: {twist_txt}")
    combined_notes = " | ".join(combined_notes_parts)

    return {
        "sheet_id": sheet_id,
        "tab_name": tab_name,
        "row_number": chosen_row_num,
        "sr_no": cell(chosen_row, sr_col) or str(chosen_row_num - 1),
        "topic": cell(chosen_row, topic_col),
        "category": cell(chosen_row, cat_col) or "Dark History & Geopolitics",
        "year": cell(chosen_row, year_col) or "Classified Archive",
        "status": cell(chosen_row, status_col) or "Pending",
        "mystery": mystery_txt,
        "twist": twist_txt,
        "hook": hook_txt,
        "notes": combined_notes,
        "cols": {
            "status": status_col,
            "video_id": vid_col,
            "video_url": url_col,
            "published_at": pub_col,
        },
    }


def col_to_a1(col_idx: int) -> str:
    n = col_idx + 1
    letters = ""
    while n > 0:
        n, rem = divmod(n - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def update_sheet_published(
    sheets_svc,
    row_info: dict[str, Any],
    video_id: str,
    published_at_ist: str,
) -> None:
    tab_name = row_info["tab_name"]
    sheet_id = row_info["sheet_id"]
    row_num = row_info["row_number"]
    cols = row_info["cols"]
    watch_url = f"https://www.youtube.com/shorts/{video_id}"

    updates: list[tuple[int, str]] = []
    if cols["status"] is not None:
        updates.append((cols["status"], "Published"))
    if cols["video_id"] is not None:
        updates.append((cols["video_id"], video_id))
    if cols["video_url"] is not None:
        updates.append((cols["video_url"], watch_url))
    if cols["published_at"] is not None:
        updates.append((cols["published_at"], published_at_ist))

    if not updates:
        range_a1 = f"'{tab_name}'!F{row_num}:I{row_num}"
        body = {"values": [["Published", video_id, watch_url, published_at_ist]]}
        sheets_svc.spreadsheets().values().update(
            spreadsheetId=sheet_id,
            range=range_a1,
            valueInputOption="USER_ENTERED",
            body=body,
        ).execute()
        return

    data_payload = [
        {
            "range": f"'{tab_name}'!{col_to_a1(c_idx)}{row_num}",
            "values": [[val]],
        }
        for c_idx, val in updates
    ]
    sheets_svc.spreadsheets().values().batchUpdate(
        spreadsheetId=sheet_id,
        body={"valueInputOption": "USER_ENTERED", "data": data_payload},
    ).execute()


def build_gemini_prompt(row_info: dict[str, Any]) -> str:
    topic = row_info["topic"]
    category = row_info["category"]
    year = row_info["year"]
    mystery = row_info.get("mystery") or ""
    twist = row_info.get("twist") or ""
    hook = row_info.get("hook") or ""
    notes = row_info.get("notes") or ""

    return f"""You are the lead investigative documentary scriptwriter & visual director for "The Redacted Files", a high-retention 9:16 YouTube Shorts channel.

Case / Topic: {topic}
Category & Region: {category}
Year / Period: {year}
Hook / Angle: {hook or "Lead with the sharpest specific anomaly or turning point."}
Core Mystery / Facts: {mystery or "Documented facts and core anomaly."}
Verified Twist / Outcome: {twist or notes or "What evidence or later investigation revealed."}

Write a tight, fact-packed narration script targeting ~25 to 30 seconds when spoken briskly (~74 to 88 words across 5 or 6 crisp lines). You MUST write at least 5 lines and at least 70 words.

CRITICAL DETAILING RULES:
- Every single line MUST carry concrete historical, geographic, forensic, or documented facts (real places, dates/centuries, numbers, names/documents, or physical evidence).
- STRICTLY BAN vague filler lines like "the biggest question still remains", "nobody expected what happened next", "nothing ends cleanly", or generic clichés.
- Line 0 MUST be a specific, high-curiosity hook (8-13 words) anchored in a real fact or anomaly from this case.
- Line 1 MUST ground the exact setting, region/altitude/location, and year/era.
- Middle lines MUST state exact evidence, mechanisms, documents, or investigations.
- Final line MUST state the verified finding, scientific/historical twist, or concrete unresolved record.
- For EVERY shot, write a detailed `visual_prompt` describing a specific, distinct real-world scene matching that exact line (setting, subjects/objects, atmosphere, camera angle, no text/watermarks) so no two lines repeat the same scene.

Return ONLY valid JSON matching this schema:
{{
  "case_id": "TRF-XXX",
  "topic": "{topic}",
  "category": "{category}",
  "year": "{year}",
  "coverLineIndex": 0,
  "youtube_title": "Specific high-retention title under 85 chars with #shorts",
  "youtube_description": "Fact-rich 2-sentence summary of {topic} ({year}) + #shorts #history #mystery",
  "tags": ["the redacted files", "dark history", "mystery", "investigation", "shorts"],
  "lines": [
    {{
      "text": "Specific factual line here.",
      "display": "Specific factual caption here.",
      "pause_after": 0.05
    }}
  ],
  "shots": [
    {{
      "lineIndex": 0,
      "preset": "mapStrike",
      "headline": "SHORT FACT HEADLINE",
      "visual_prompt": "Detailed scene description matching line 0, no text, no watermarks"
    }}
  ]
}}
"""


def build_fallback_script(row_info: dict[str, Any]) -> dict[str, Any]:
    """Deterministic ~27s fact-anchored script with distinct per-shot scene prompts."""
    topic = row_info["topic"]
    category = row_info["category"]
    year = row_info["year"]
    mystery = row_info.get("mystery") or f"Documented details around {topic} in {year} raised serious questions."
    twist = row_info.get("twist") or f"Later evidence and analysis revised earlier explanations of {topic}."
    hook = row_info.get("hook") or f"Inside {topic} ({year}): what the record actually shows."

    raw_lines = [
        hook[:95],
        f"Recorded around {year} in {category}, {topic} centers on concrete documented evidence.",
        f"Initial accounts faced key gaps: {mystery[:90]}",
        f"Closer examination changed the picture: {twist[:90]}",
        f"Today, {topic} ({year}) remains a closely studied record in {category}.",
    ]
    presets = ["mapStrike", "dossierOpen", "evidenceSplit", "timelineShift", "verdictStamp"]
    scene_angles = [
        f"Wide establishing scene of {category} landscape related to {topic}, moody documentary lighting",
        f"Archival desk scene with vintage papers, brass compass, and map from {year} for {topic}",
        f"Close-up investigation scene examining physical clues and field notes for {mystery[:60]}",
        f"Dramatic atmospheric scene illustrating {twist[:60]} in {category}",
        f"Dawn or twilight wide view over {category} terrain tied to {topic} ({year})",
    ]
    lines_out = [{"text": ln, "display": ln, "pause_after": 0.05} for ln in raw_lines]
    shots_out = [
        {
            "lineIndex": i,
            "preset": presets[i % len(presets)],
            "headline": raw_lines[i][:42].upper(),
            "visual_prompt": scene_angles[i % len(scene_angles)],
        }
        for i in range(len(raw_lines))
    ]
    parsed = {
        "case_id": f"TRF-{str(row_info['sr_no']).zfill(3)}",
        "topic": topic,
        "category": category,
        "year": year,
        "coverLineIndex": 0,
        "youtube_title": f"{topic[:68]} ({year}) #shorts",
        "youtube_description": f"{topic} ({year}) in {category}. {twist} #shorts #history #mystery",
        "tags": ["the redacted files", "dark history", "mystery", "investigation", "shorts"],
        "lines": lines_out,
        "shots": shots_out,
    }
    return validate_and_normalize_script(parsed, row_info)


def validate_and_normalize_script(parsed: dict[str, Any], row_info: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(parsed, dict):
        raise ValueError("Gemini response is not a JSON object.")

    raw_lines = parsed.get("lines")
    if not isinstance(raw_lines, list) or not raw_lines:
        raise ValueError("Script JSON missing non-empty 'lines' array.")

    norm_lines: list[dict[str, Any]] = []
    total_words = 0
    for item in raw_lines[:7]:
        if isinstance(item, str):
            txt = item.strip()
            disp = txt
            pause = 0.05
        elif isinstance(item, dict):
            txt = str(item.get("text") or item.get("display") or "").strip()
            disp = str(item.get("display") or txt).strip()
            pause = item.get("pause_after", 0.05)
            try:
                pause = max(0.02, min(0.12, float(pause)))
            except (TypeError, ValueError):
                pause = 0.05
        else:
            continue
        if not txt:
            continue
        words = txt.split()
        if len(words) > 20:
            txt = " ".join(words[:20])
            disp = txt
        total_words += len(txt.split())
        norm_lines.append({"text": txt, "display": disp or txt, "pause_after": pause})

    if len(norm_lines) < 5 or total_words < 65:
        raise ValueError(
            f"Script too short for 25-30s arc ({len(norm_lines)} lines, {total_words} words)."
        )

    raw_shots = parsed.get("shots")
    shots_by_idx: dict[int, dict[str, Any]] = {}
    if isinstance(raw_shots, list):
        for pos, s in enumerate(raw_shots):
            if not isinstance(s, dict):
                continue
            try:
                l_idx = int(s.get("lineIndex", pos))
            except (TypeError, ValueError):
                l_idx = pos
            shots_by_idx[l_idx] = s

    default_presets = ["mapStrike", "dossierOpen", "evidenceSplit", "timelineShift", "warRoomBrief", "verdictStamp"]
    norm_shots: list[dict[str, Any]] = []
    prev_preset = ""
    topic_val = str(parsed.get("topic") or row_info["topic"]).strip()
    cat_val = str(parsed.get("category") or row_info["category"]).strip()

    for i, line_obj in enumerate(norm_lines):
        s = shots_by_idx.get(i) or {}
        preset = str(s.get("preset") or "").strip()
        if preset not in VALID_PRESETS or preset == prev_preset:
            cand = (
                "verdictStamp"
                if i == len(norm_lines) - 1 and prev_preset != "verdictStamp"
                else default_presets[i % len(default_presets)]
            )
            if cand == prev_preset:
                cand = next((p for p in default_presets if p != prev_preset), "dossierOpen")
            preset = cand
        prev_preset = preset

        headline = str(s.get("headline") or line_obj["display"]).strip()[:44].upper()
        v_prompt = str(s.get("visual_prompt") or "").strip()
        if not v_prompt:
            v_prompt = f"Cinematic documentary scene for {topic_val} ({cat_val}): {line_obj['text']}"
        norm_shots.append({
            "lineIndex": i,
            "preset": preset,
            "headline": headline,
            "visual_prompt": v_prompt,
        })

    topic = topic_val
    category = cat_val
    year = str(parsed.get("year") or row_info["year"]).strip()
    case_id = str(parsed.get("case_id") or f"TRF-{str(row_info['sr_no']).zfill(3)}").strip()

    yt_title = str(parsed.get("youtube_title") or f"{topic} — {year} #shorts").strip()
    if "#shorts" not in yt_title.lower():
        yt_title = f"{yt_title[:90]} #shorts".strip()
    yt_title = yt_title[:100]

    yt_desc = str(
        parsed.get("youtube_description")
        or f"{topic} ({year}). Investigative breakdown from The Redacted Files. #shorts #darkhistory #mystery"
    ).strip()

    tags = parsed.get("tags")
    if not isinstance(tags, list) or not tags:
        tags = ["the redacted files", "dark history", "mystery", "investigation", "shorts"]
    clean_tags = [str(t).strip()[:30] for t in tags if str(t).strip()][:15]

    cover_idx = parsed.get("coverLineIndex", 0)
    try:
        cover_idx = max(0, min(len(norm_lines) - 1, int(cover_idx)))
    except (TypeError, ValueError):
        cover_idx = 0

    return {
        "case_id": case_id,
        "sr_no": row_info["sr_no"],
        "row_number": row_info["row_number"],
        "topic": topic,
        "category": category,
        "year": year,
        "coverLineIndex": cover_idx,
        "youtube_title": yt_title,
        "youtube_description": yt_desc,
        "tags": clean_tags,
        "word_count": total_words,
        "lines": norm_lines,
        "shots": norm_shots,
    }


def generate_script_with_gemini(row_info: dict[str, Any]) -> dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY environment variable.")

    env_models = [m.strip() for m in (os.getenv("GEMINI_MODELS") or "").split(",") if m.strip()]
    models = env_models or DEFAULT_GEMINI_MODELS

    client = genai.Client(api_key=api_key)
    prompt = build_gemini_prompt(row_info)

    errors: list[str] = []
    for model_name in models:
        for attempt in range(1, 3):
            try:
                print(f"[gemini] Generating script with {model_name} (attempt {attempt})...")
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=genai_types.GenerateContentConfig(
                        temperature=0.5,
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
                err_str = str(exc)
                err_msg = f"{model_name} attempt {attempt}: {err_str}"
                errors.append(err_msg)
                print(f"[gemini] Warning: {err_msg}", file=sys.stderr)
                lower_err = err_str.lower()
                if "404" in err_str or "not_found" in lower_err or "not found" in lower_err:
                    break
                if any(tok in lower_err for tok in ("503", "unavailable", "overloaded", "429", "resource_exhausted")):
                    if attempt == 1:
                        time.sleep(1.5)
                        continue
                    break
                time.sleep(1.5 * attempt)

    print("[gemini] All Gemini models unavailable; using deterministic fallback script.", file=sys.stderr)
    fb = build_fallback_script(row_info)
    fb["gemini_model"] = "fallback-deterministic"
    return fb


def run_subprocess(cmd: list[str], desc: str) -> None:
    print(f"[run] {' '.join(cmd)}")
    proc = subprocess.run(cmd, cwd=str(ROOT_DIR), check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"{desc} failed with exit code {proc.returncode}")


def upload_short_to_youtube(youtube_svc, script_data: dict[str, Any], privacy_status: str) -> str:
    if not SHORT_MP4_PATH.exists():
        raise FileNotFoundError(f"Rendered video missing: {SHORT_MP4_PATH}")

    body = {
        "snippet": {
            "title": script_data["youtube_title"],
            "description": script_data["youtube_description"],
            "tags": script_data.get("tags") or ["shorts", "dark history", "mystery"],
            "categoryId": "27",
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(str(SHORT_MP4_PATH), mimetype="video/mp4", resumable=True)
    request = youtube_svc.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        _, response = request.next_chunk()

    video_id = response.get("id")
    if not video_id:
        raise RuntimeError(f"YouTube upload succeeded without returning video id: {response}")

    if THUMB_JPG_PATH.exists():
        try:
            thumb_media = MediaFileUpload(str(THUMB_JPG_PATH), mimetype="image/jpeg", resumable=False)
            youtube_svc.thumbnails().set(videoId=video_id, media_body=thumb_media).execute()
            print(f"[youtube] Uploaded custom thumbnail for video {video_id}")
        except Exception as exc:  # noqa: BLE001
            print(f"[youtube] Warning: custom thumbnail set failed ({exc}); Short is still uploaded.", file=sys.stderr)

    return str(video_id)


def clean_working_artifacts() -> None:
    for p in (DATA_DIR, AUDIO_DIR, OUTPUT_DIR, SHOTS_DIR):
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)


def main() -> int:
    dry_run = env_bool("DRY_RUN", default=False)
    sr_no_override = (os.getenv("SR_NO") or "").strip()
    privacy_status = (os.getenv("PRIVACY_STATUS") or "public").strip().lower()
    if privacy_status not in {"public", "unlisted", "private"}:
        privacy_status = "public"

    max_per_day = parse_max_shorts_per_day()
    now_ist = datetime.now(IST)
    today_ist_str = now_ist.strftime("%Y-%m-%d")

    published_entries = load_published_log()
    uploaded_today = count_uploaded_today_ist(published_entries, today_ist_str)

    print(
        f"[orchestrate] IST={now_ist.strftime('%Y-%m-%d %H:%M:%S %Z')} | "
        f"dry_run={dry_run} | privacy={privacy_status} | "
        f"uploaded_today={uploaded_today}/{max_per_day} | sr_no_override={sr_no_override or 'NONE'}"
    )

    if not dry_run and not sr_no_override and uploaded_today >= max_per_day:
        print(f"[orchestrate] Daily cap reached ({uploaded_today}/{max_per_day} for {today_ist_str} IST). Skipping.")
        return 0

    sheet_id = os.getenv("SHORTS_SHEET_ID", "").strip()
    if not sheet_id:
        raise RuntimeError("Missing SHORTS_SHEET_ID environment variable.")

    clean_working_artifacts()

    sheets_svc = get_sheets_service()
    row_info = fetch_target_topic_row(sheets_svc, sheet_id, sr_no_override)
    print(
        f"[orchestrate] Selected Row #{row_info['row_number']} "
        f"(SR_NO={row_info['sr_no']}): {row_info['topic']}"
    )

    script_data = generate_script_with_gemini(row_info)
    SCRIPT_PATH.write_text(
        json.dumps(script_data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    asyncio.run(
        build_voice_and_timings(
            script_path=SCRIPT_PATH,
            lines_out_path=LINES_PATH,
            mix_out_path=MIX_PATH,
        )
    )

    run_subprocess(
        [
            "python",
            str(ROOT_DIR / "scripts" / "generate_scene_shots.py"),
            "--script",
            str(SCRIPT_PATH),
            "--lines",
            str(LINES_PATH),
            "--out-dir",
            str(SHOTS_DIR),
        ],
        "Per-shot scene image generator",
    )

    run_subprocess(
        [
            "node",
            str(ROOT_DIR / "render.mjs"),
            "--script",
            str(SCRIPT_PATH),
            "--lines",
            str(LINES_PATH),
            "--audio",
            str(MIX_PATH),
            "--shots-dir",
            str(SHOTS_DIR),
            "--out",
            str(SHORT_MP4_PATH),
            "--thumb",
            str(THUMB_JPG_PATH),
        ],
        "Multi-Scene 2D Canvas compositor & FFmpeg encode",
    )

    if dry_run:
        print("[orchestrate] DRY_RUN=true -> skipping YouTube upload, Sheet update, and published.json append.")
        return 0

    youtube_svc = get_youtube_service()
    video_id = upload_short_to_youtube(youtube_svc, script_data, privacy_status=privacy_status)
    published_at_ist = datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")
    watch_url = f"[https://www.youtube.com/shorts/](https://www.youtube.com/shorts/){video_id}"
    print(f"[orchestrate] Uploaded Short: {watch_url} at {published_at_ist}")

    if privacy_status != "private":
        update_sheet_published(sheets_svc, row_info, video_id=video_id, published_at_ist=published_at_ist)
        published_entries.append({
            "sr_no": row_info["sr_no"],
            "row_number": row_info["row_number"],
            "topic": script_data["topic"],
            "video_id": video_id,
            "url": watch_url,
            "privacy_status": privacy_status,
            "published_at_ist": published_at_ist,
            "published_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "dry_run": False,
        })
        save_published_log(published_entries)
        print("[orchestrate] Updated Google Sheet and published.json.")
    else:
        print("[orchestrate] privacy_status=private -> uploaded to YouTube without marking Sheet/published.json as final public publish.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
