"""
Publisher Stage — Updates Google Sheet and published.json log.

Extracted from orchestrate.py:269-312, 96-100
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from google.oauth2 import service_account
from googleapiclient.discovery import build

from pipeline.config import PipelineConfig
from pipeline.models import TopicRow, UploadResult, PublishedRecord, PipelineContext


IST = ZoneInfo("Asia/Kolkata")


class PublisherError(Exception):
    """Raised when publishing fails."""

    pass


def get_sheets_service(config: PipelineConfig):
    """Build Google Sheets API service from service account JSON."""
    sa_json = config.google_service_account_json.strip()
    if not sa_json:
        raise PublisherError("Missing GOOGLE_SERVICE_ACCOUNT_JSON environment variable.")
    info = json.loads(sa_json)
    creds = service_account.Credentials.from_service_account_info(
        info,
        scopes=["https://www.googleapis.com/auth/spreadsheets"],
    )
    return build("sheets", "v4", credentials=creds, cache_discovery=False)


def col_to_a1(col_idx: int) -> str:
    """Convert 0-based column index to A1 notation."""
    n = col_idx + 1
    letters = ""
    while n > 0:
        n, rem = divmod(n - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def load_published_log(published_path: Path) -> list[dict[str, Any]]:
    """Load published.json log."""
    if not published_path.exists():
        return []
    try:
        data = json.loads(published_path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and isinstance(data.get("entries"), list):
            return data["entries"]
    except Exception as exc:
        print(f"[warn] Could not parse published.json ({exc}); starting fresh list.", file=sys.stderr)
    return []


def save_published_log(published_path: Path, entries: list[dict[str, Any]]) -> None:
    """Save published.json log."""
    published_path.write_text(
        json.dumps(entries, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def update_sheet_published(
    sheets_svc,
    row_info: TopicRow,
    video_id: str,
    published_at_ist: str,
) -> None:
    """
    Update Google Sheet row to Published status.

    Args:
        sheets_svc: Google Sheets API service
        row_info: TopicRow with column indices
        video_id: YouTube video ID
        published_at_ist: Publication timestamp in IST
    """
    tab_name = row_info.tab_name
    sheet_id = row_info.sheet_id
    row_num = row_info.row_number
    cols = row_info.cols
    watch_url = f"https://www.youtube.com/shorts/{video_id}"

    updates: list[tuple[int, str]] = []
    if cols.get("status") is not None:
        updates.append((cols["status"], "Published"))
    if cols.get("video_id") is not None:
        updates.append((cols["video_id"], video_id))
    if cols.get("video_url") is not None:
        updates.append((cols["video_url"], watch_url))
    if cols.get("published_at") is not None:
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


class Publisher:
    """
    Stage: Update Sheet and published.json after successful upload.

    Input: TopicRow + UploadResult
    Output: PublishedRecord
    """

    def __init__(self, config: PipelineConfig):
        self.config = config

    def validate_input(self, topic_row: TopicRow, upload_result: UploadResult) -> tuple[bool, str | None]:
        """Validate inputs before publishing."""
        if not topic_row.sheet_id:
            return False, "TopicRow missing sheet_id"
        if not upload_result.video_id:
            return False, "UploadResult missing video_id"
        if self.config.dry_run:
            return False, "Publish skipped in dry_run mode"
        return True, None

    def run(
        self,
        topic_row: TopicRow,
        upload_result: UploadResult,
        dry_run: bool = False,
    ) -> PublishedRecord:
        """
        Update Sheet and published.json.

        Args:
            topic_row: Selected topic row
            upload_result: YouTube upload result
            dry_run: If True, skip actual updates

        Returns:
            PublishedRecord logged to published.json
        """
        if dry_run or self.config.dry_run:
            # Return mock record for dry-run
            return PublishedRecord(
                sr_no=topic_row.sr_no,
                row_number=topic_row.row_number,
                topic=topic_row.topic,
                video_id=upload_result.video_id,
                url=upload_result.url,
                privacy_status=upload_result.privacy_status,
                published_at_ist=upload_result.uploaded_at_ist,
                published_at_utc=upload_result.uploaded_at_utc,
                dry_run=True,
            )

        ok, err = self.validate_input(topic_row, upload_result)
        if not ok:
            raise PublisherError(f"Invalid input: {err}")

        # Update Google Sheet if not private
        if upload_result.privacy_status != "private":
            sheets_svc = get_sheets_service(self.config)
            update_sheet_published(
                sheets_svc=sheets_svc,
                row_info=topic_row,
                video_id=upload_result.video_id,
                published_at_ist=upload_result.uploaded_at_ist,
            )
            print("[publisher] Updated Google Sheet to Published.")

        # Append to published.json
        published_entries = load_published_log(self.config.published_path)
        record = PublishedRecord(
            sr_no=topic_row.sr_no,
            row_number=topic_row.row_number,
            topic=topic_row.topic,
            video_id=upload_result.video_id,
            url=upload_result.url,
            privacy_status=upload_result.privacy_status,
            published_at_ist=upload_result.uploaded_at_ist,
            published_at_utc=upload_result.uploaded_at_utc,
            dry_run=False,
        )
        published_entries.append(record.model_dump())
        save_published_log(self.config.published_path, published_entries)
        print("[publisher] Appended to published.json.")

        return record


# CLI entry point for standalone testing
def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Publisher Stage CLI")
    parser.add_argument("--topic", type=Path, required=True, help="Path to topic row JSON")
    parser.add_argument("--upload", type=Path, required=True, help="Path to upload result JSON")
    parser.add_argument("--dry-run", action="store_true", help="Mock publish")
    parser.add_argument("--config-root", default=".", help="Config root directory")
    args = parser.parse_args()

    try:
        config = load_config(Path(args.config_root))
        # Load data
        import json
        topic_row = TopicRow.model_validate_json(args.topic.read_text(encoding="utf-8"))
        upload_result = UploadResult.model_validate_json(args.upload.read_text(encoding="utf-8"))

        publisher = Publisher(config)
        record = publisher.run(
            topic_row=topic_row,
            upload_result=upload_result,
            dry_run=args.dry_run,
        )
        print(record.model_dump_json(indent=2))
        return 0
    except Exception as e:
        print(f"[error] {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    from pipeline.config import load_config
    from pipeline.models import TopicRow, UploadResult
    from pathlib import Path
    sys.exit(main())