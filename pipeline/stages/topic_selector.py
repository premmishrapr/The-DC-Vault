"""
Topic Selector Stage — Fetches and selects target topic row from Google Sheets.

Extracted from orchestrate.py:158-257
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from google.oauth2 import service_account
from googleapiclient.discovery import build

from pipeline.config import PipelineConfig
from pipeline.models import TopicRow, PipelineContext


IST = ZoneInfo("Asia/Kolkata")

DEFAULT_SHEET_TAB = "Shorts Topics"
VALID_PRESETS = {
    "dossierOpen",
    "warRoomBrief",
    "mapStrike",
    "timelineShift",
    "evidenceSplit",
    "verdictStamp",
}


class TopicSelectorError(Exception):
    """Raised when topic selection fails."""

    pass


def col_to_a1(col_idx: int) -> str:
    """Convert 0-based column index to A1 notation."""
    n = col_idx + 1
    letters = ""
    while n > 0:
        n, rem = divmod(n - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def get_sheets_service(config: PipelineConfig):
    """Build Google Sheets API service from service account JSON."""
    sa_json = config.google_service_account_json.strip()
    if not sa_json:
        raise TopicSelectorError("Missing GOOGLE_SERVICE_ACCOUNT_JSON environment variable.")
    info = json.loads(sa_json)
    creds = service_account.Credentials.from_service_account_info(
        info,
        scopes=["https://www.googleapis.com/auth/spreadsheets"],
    )
    return build("sheets", "v4", credentials=creds, cache_discovery=False)


def fetch_target_topic_row(
    sheets_svc,
    sheet_id: str,
    sr_no_override: str,
    tab_name: str = DEFAULT_SHEET_TAB,
) -> TopicRow:
    """
    Fetch target topic row from sheet.

    Args:
        sheets_svc: Google Sheets API service
        sheet_id: Spreadsheet ID
        sr_no_override: Optional Sr. No. to fetch (blank = first pending)
        tab_name: Sheet tab name

    Returns:
        TopicRow with selected topic data

    Raises:
        TopicSelectorError: If no matching row found
    """
    range_name = f"'{tab_name}'!A:Z"
    resp = sheets_svc.spreadsheets().values().get(spreadsheetId=sheet_id, range=range_name).execute()
    values = resp.get("values") or []
    if len(values) < 2:
        raise TopicSelectorError(f"Sheet tab '{tab_name}' has no data rows.")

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
            raise TopicSelectorError(f"No matching row found for SR_NO='{target_sr}' in '{tab_name}'.")
        raise TopicSelectorError(f"No Pending topic row found in '{tab_name}'.")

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

    cols = {
        "status": status_col,
        "video_id": vid_col,
        "video_url": url_col,
        "published_at": pub_col,
    }

    return TopicRow(
        sheet_id=sheet_id,
        tab_name=tab_name,
        row_number=chosen_row_num,
        sr_no=cell(chosen_row, sr_col) or str(chosen_row_num - 1),
        topic=cell(chosen_row, topic_col),
        category=cell(chosen_row, cat_col) or "Dark History & Geopolitics",
        year=cell(chosen_row, year_col) or "Classified Archive",
        status=cell(chosen_row, status_col) or "Pending",
        mystery=mystery_txt,
        twist=twist_txt,
        hook=hook_txt,
        notes=combined_notes,
        cols=cols,
    )


def count_uploaded_today_ist(entries: list[dict[str, Any]], today_str: str) -> int:
    """
    Count videos uploaded today (IST) from published log.

    Args:
        entries: List of published record dicts
        today_str: Today's date in IST (YYYY-MM-DD)

    Returns:
        Count of non-dry-run uploads today
    """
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


def load_published_log(published_path) -> list[dict[str, Any]]:
    """Load published.json log."""
    import json as _json
    if not published_path.exists():
        return []
    try:
        data = _json.loads(published_path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and isinstance(data.get("entries"), list):
            return data["entries"]
    except Exception as exc:
        print(f"[warn] Could not parse published.json ({exc}); starting fresh list.", file=sys.stderr)
    return []


class TopicSelector:
    """
    Stage: Select target topic from Google Sheets.

    Input: PipelineConfig + optional sr_no_override
    Output: TopicRow
    """

    def __init__(self, config: PipelineConfig):
        self.config = config

    def validate_input(self, sr_no_override: str = "") -> tuple[bool, str | None]:
        """Validate inputs before running."""
        missing = []
        if not self.config.shorts_sheet_id:
            missing.append("SHORTS_SHEET_ID")
        if not self.config.google_service_account_json:
            missing.append("GOOGLE_SERVICE_ACCOUNT_JSON")
        if missing:
            return False, f"Missing required config: {', '.join(missing)}"
        return True, None

    def run(self, sr_no_override: str = "", dry_run: bool = False) -> TopicRow:
        """
        Execute topic selection.

        Args:
            sr_no_override: Optional Sr. No. to fetch
            dry_run: If True, skip daily limit check

        Returns:
            Selected TopicRow

        Raises:
            TopicSelectorError: If selection fails
        """
        # Check daily limit (skip for dry_run or sr_no_override)
        if not dry_run and not sr_no_override:
            published_entries = load_published_log(self.config.published_path)
            now_ist = datetime.now(IST)
            today_ist_str = now_ist.strftime("%Y-%m-%d")
            uploaded_today = count_uploaded_today_ist(published_entries, today_ist_str)
            if uploaded_today >= self.config.max_shorts_per_day:
                raise TopicSelectorError(
                    f"Daily cap reached ({uploaded_today}/{self.config.max_shorts_per_day} for {today_ist_str} IST)."
                )

        sheets_svc = get_sheets_service(self.config)
        sr_no = sr_no_override or self.config.sr_no_override
        tab_name = self.config.sheet_tab or DEFAULT_SHEET_TAB

        return fetch_target_topic_row(sheets_svc, self.config.shorts_sheet_id, sr_no, tab_name)


# CLI entry point for standalone testing
def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Topic Selector Stage CLI")
    parser.add_argument("--sr-no", default="", help="Sr. No. override")
    parser.add_argument("--dry-run", action="store_true", help="Dry run mode")
    parser.add_argument("--config-root", default=".", help="Config root directory")
    args = parser.parse_args()

    try:
        config = load_config(Path(args.config_root))
        selector = TopicSelector(config)
        ok, err = selector.validate_input(args.sr_no)
        if not ok:
            print(f"[error] {err}", file=sys.stderr)
            return 1

        topic_row = selector.run(sr_no_override=args.sr_no, dry_run=args.dry_run)
        print(json.dumps(topic_row.model_dump(), indent=2, ensure_ascii=False))
        return 0
    except Exception as e:
        print(f"[error] {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())