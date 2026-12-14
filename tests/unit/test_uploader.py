"""
Unit tests for Uploader stage.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pipeline.config import PipelineConfig
from pipeline.models import ScriptData, ScriptLine, RenderOutput, UploadResult
from pipeline.stages.uploader import Uploader, UploaderError, get_youtube_service, upload_short_to_youtube


class TestUploader:
    @pytest.fixture
    def config(self, tmp_path):
        return PipelineConfig(
            google_client_id="test-client-id",
            google_client_secret="test-secret",
            google_refresh_token="test-refresh-token",
            privacy_status="private",
            dry_run=False,
            root_dir=tmp_path,
        )

    @pytest.fixture
    def script_data(self):
        return ScriptData(
            case_id="TRF-001",
            sr_no="1",
            row_number=1,
            topic="Test Topic",
            category="History",
            year="2020",
            coverLineIndex=0,
            youtube_title="Test Topic (2020) #shorts",
            youtube_description="Test description #shorts",
            tags=["test", "history"],
            word_count=80,
            lines=[ScriptLine(text="Line " + "word " * 14, display="Line") for _ in range(5)],
            shots=[],
        )

    @pytest.fixture
    def render_output(self, tmp_path):
        video_path = tmp_path / "short.mp4"
        video_path.write_bytes(b"fake video")
        thumb_path = tmp_path / "thumbnail.jpg"
        thumb_path.write_bytes(b"fake thumb")
        return RenderOutput(
            video_path=str(video_path),
            thumbnail_path=str(thumb_path),
            width=1080,
            height=1920,
            fps=60,
            duration_sec=28.5,
            size_mb=15.2,
        )

    def test_validate_input_ok(self, config, script_data, render_output):
        uploader = Uploader(config)
        ok, err = uploader.validate_input(script_data, render_output)
        assert ok
        assert err is None

    def test_validate_input_missing_video(self, config, script_data):
        output = RenderOutput(video_path="", thumbnail_path="", duration_sec=0, size_mb=0)
        uploader = Uploader(config)
        ok, err = uploader.validate_input(script_data, output)
        assert not ok
        assert "video" in err.lower()

    def test_validate_input_missing_title(self, config, render_output):
        script = ScriptData(
            case_id="TRF-001",
            sr_no="1",
            row_number=1,
            topic="Test",
            category="History",
            year="2020",
            word_count=80,
            lines=[ScriptLine(text="Line " + "word " * 14, display="Line") for _ in range(5)],
            youtube_title="",  # This will be auto-filled with "Untitled #shorts" by model validator
        )
        uploader = Uploader(config)
        ok, err = uploader.validate_input(script, render_output)
        # The model validator will add a default title, so this should pass
        # but we can test with a manually empty title by bypassing the model
        assert ok  # Model validator provides default

    def test_validate_input_skips_in_dry_run(self, config, script_data, render_output):
        config.dry_run = True
        uploader = Uploader(config)
        ok, err = uploader.validate_input(script_data, render_output)
        assert not ok
        assert "dry_run" in err.lower()

    def test_run_dry_run_returns_mock(self, config, script_data, render_output):
        config.dry_run = True
        uploader = Uploader(config)
        result = uploader.run(script_data, render_output, dry_run=True)
        assert isinstance(result, UploadResult)
        assert result.video_id == "DRY_RUN_VIDEO_ID"
        assert result.privacy_status == "private"

    @patch("pipeline.stages.uploader.build")
    @patch("pipeline.stages.uploader.Credentials")
    def test_get_youtube_service(self, mock_creds, mock_build, config):
        mock_service = MagicMock()
        mock_build.return_value = mock_service
        mock_creds.return_value = MagicMock()

        service = get_youtube_service(config)
        assert service == mock_service
        mock_build.assert_called_once_with("youtube", "v3", credentials=mock_creds.return_value, cache_discovery=False)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])