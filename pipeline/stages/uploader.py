"""
Uploader Stage — Uploads video to YouTube with custom thumbnail.

Extracted from orchestrate.py:612-648
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from pipeline.config import PipelineConfig
from pipeline.models import ScriptData, RenderOutput, UploadResult


class UploaderError(Exception):
    """Raised when upload fails."""

    pass


def get_youtube_service(config: PipelineConfig):
    """Build YouTube API service from OAuth credentials."""
    client_id = config.google_client_id.strip()
    client_secret = config.google_client_secret.strip()
    refresh_token = config.google_refresh_token.strip()
    if not (client_id and client_secret and refresh_token):
        raise UploaderError(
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


def upload_short_to_youtube(
    youtube_svc,
    script_data: ScriptData,
    video_path: Path,
    thumbnail_path: Path | None,
    privacy_status: str,
) -> UploadResult:
    """
    Upload video to YouTube with retries for thumbnail.

    Args:
        youtube_svc: YouTube API service
        script_data: Script metadata for title/description/tags
        video_path: Path to MP4 file
        thumbnail_path: Optional path to thumbnail JPG
        privacy_status: 'public', 'unlisted', or 'private'

    Returns:
        UploadResult with video_id and URLs
    """
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo

    IST = ZoneInfo("Asia/Kolkata")

    if not video_path.exists():
        raise FileNotFoundError(f"Rendered video missing: {video_path}")

    body = {
        "snippet": {
            "title": script_data.youtube_title,
            "description": script_data.youtube_description,
            "tags": script_data.tags or ["shorts", "dc comics", "dc lore", "comic breakdown", "the dc vault"],
            "categoryId": "27",
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True)
    request = youtube_svc.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        _, response = request.next_chunk()

    video_id = response.get("id")
    if not video_id:
        raise UploaderError(f"YouTube upload succeeded without returning video id: {response}")

    # Upload custom thumbnail (4 retries)
    if thumbnail_path and thumbnail_path.exists():
        for attempt in range(1, 5):
            try:
                thumb_media = MediaFileUpload(str(thumbnail_path), mimetype="image/jpeg", resumable=False)
                youtube_svc.thumbnails().set(videoId=video_id, media_body=thumb_media).execute()
                print(f"[youtube] Uploaded custom thumbnail for video {video_id}")
                break
            except Exception as exc:
                if attempt == 4:
                    print(f"[youtube] Warning: custom thumbnail set failed ({exc}); Short is still uploaded.", file=sys.stderr)
                else:
                    import time
                    time.sleep(1.5 * attempt)

    published_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    published_at_ist = datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")
    watch_url = f"https://www.youtube.com/shorts/{video_id}"

    return UploadResult(
        video_id=video_id,
        url=watch_url,
        privacy_status=privacy_status,
        uploaded_at_utc=published_at_utc,
        uploaded_at_ist=published_at_ist,
    )


class Uploader:
    """
    Stage: Upload rendered video to YouTube.

    Input: ScriptData + RenderOutput
    Output: UploadResult
    """

    def __init__(self, config: PipelineConfig):
        self.config = config

    def validate_input(self, script_data: ScriptData, render_output: RenderOutput) -> tuple[bool, str | None]:
        """Validate inputs before upload."""
        if not render_output.video_path:
            return False, "RenderOutput missing video_path"
        if not Path(render_output.video_path).exists():
            return False, f"Video file not found: {render_output.video_path}"
        if not script_data.youtube_title:
            return False, "ScriptData missing youtube_title"
        if self.config.dry_run:
            return False, "Upload skipped in dry_run mode"
        return True, None

    def run(
        self,
        script_data: ScriptData,
        render_output: RenderOutput,
        dry_run: bool = False,
    ) -> UploadResult:
        """
        Upload video to YouTube.

        Args:
            script_data: Script metadata for title/description/tags
            render_output: Rendered video and thumbnail paths
            dry_run: If True, skip actual upload (return mock result)

        Returns:
            UploadResult with video_id and URLs
        """
        if dry_run or self.config.dry_run:
            # Return mock result for dry-run
            from datetime import datetime, timezone
            from zoneinfo import ZoneInfo
            IST = ZoneInfo("Asia/Kolkata")
            return UploadResult(
                video_id="DRY_RUN_VIDEO_ID",
                url="https://www.youtube.com/shorts/DRY_RUN_VIDEO_ID",
                privacy_status=self.config.privacy_status,
                uploaded_at_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                uploaded_at_ist=datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST"),
            )

        ok, err = self.validate_input(script_data, render_output)
        if not ok:
            raise UploaderError(f"Invalid input: {err}")

        youtube_svc = get_youtube_service(self.config)
        video_path = Path(render_output.video_path)
        thumb_path = Path(render_output.thumbnail_path) if render_output.thumbnail_path else None

        return upload_short_to_youtube(
            youtube_svc=youtube_svc,
            script_data=script_data,
            video_path=video_path,
            thumbnail_path=thumb_path,
            privacy_status=self.config.privacy_status,
        )


# CLI entry point for standalone testing
def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Uploader Stage CLI")
    parser.add_argument("--script", type=Path, required=True, help="Path to script.json")
    parser.add_argument("--video", type=Path, required=True, help="Path to short.mp4")
    parser.add_argument("--thumb", type=Path, default=None, help="Path to thumbnail.jpg")
    parser.add_argument("--privacy", choices=["public", "unlisted", "private"], default="private")
    parser.add_argument("--dry-run", action="store_true", help="Mock upload")
    parser.add_argument("--config-root", default=".", help="Config root directory")
    args = parser.parse_args()

    try:
        config = load_config(Path(args.config_root))
        # Load script data
        import json
        script_data = ScriptData.model_validate_json(args.script.read_text(encoding="utf-8"))

        render_output = RenderOutput(
            video_path=str(args.video),
            thumbnail_path=str(args.thumb) if args.thumb else "",
        )

        uploader = Uploader(config)
        result = uploader.run(
            script_data=script_data,
            render_output=render_output,
            dry_run=args.dry_run,
        )
        print(result.model_dump_json(indent=2))
        return 0
    except Exception as e:
        print(f"[error] {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    from pipeline.config import load_config
    from pipeline.models import ScriptData, RenderOutput
    from pathlib import Path
    sys.exit(main())