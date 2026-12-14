"""
Unit tests for pipeline orchestrator.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pipeline.config import PipelineConfig
from pipeline.orchestrator import run_pipeline, run_pipeline_dry_run, OrchestratorError
from pipeline.models import PipelineContext


class TestRunPipeline:
    @pytest.fixture
    def config(self, tmp_path):
        return PipelineConfig(
            gemini_api_key="test-key",
            shorts_sheet_id="test-sheet",
            google_service_account_json='{"type": "service_account"}',
            google_client_id="client-id",
            google_client_secret="secret",
            google_refresh_token="refresh-token",
            root_dir=tmp_path,
            data_dir=tmp_path / "data",
            audio_dir=tmp_path / "audio",
            output_dir=tmp_path / "output",
            shots_dir=tmp_path / "cache" / "episode_shots",
            plates_cache_dir=tmp_path / "cache" / "plates",
            published_path=tmp_path / "published.json",
            dry_run=False,
        )

    @patch("pipeline.orchestrator.TopicSelector")
    @patch("pipeline.orchestrator.ScriptGenerator")
    @patch("pipeline.orchestrator.VoiceSynthesizer")
    @patch("pipeline.orchestrator.SceneGenerator")
    @patch("pipeline.orchestrator.Renderer")
    @patch("pipeline.orchestrator.Uploader")
    @patch("pipeline.orchestrator.Publisher")
    @patch("pipeline.orchestrator.validate_required_secrets")
    def test_run_pipeline_full(
        self,
        mock_validate,
        mock_publisher,
        mock_uploader,
        mock_renderer,
        mock_scene_gen,
        mock_voice,
        mock_script_gen,
        mock_selector,
        config,
    ):
        # Setup mocks
        mock_validate.return_value = []

        mock_selector.return_value.run.return_value = MagicMock(
            topic="Test Topic", sr_no="1", row_number=1
        )

        mock_script_gen.return_value.run.return_value = MagicMock(
            case_id="TRF-001",
            youtube_title="Test #shorts",
            lines=[MagicMock()] * 5,
            word_count=80,
            gemini_model="gemini-2.5-flash",
        )

        mock_voice.return_value.run.return_value = MagicMock(
            total_duration=28.5,
            line_count=5,
        )

        mock_scene_gen.return_value.run.return_value = MagicMock(shot_count=5)

        mock_renderer.return_value.run.return_value = MagicMock(
            video_path="/tmp/out.mp4",
            thumbnail_path="/tmp/thumb.jpg",
            size_mb=15.2,
        )

        mock_uploader.return_value.run.return_value = MagicMock(
            video_id="abc123",
            url="https://youtube.com/shorts/abc123",
            privacy_status="public",
        )

        mock_publisher.return_value.run.return_value = MagicMock(
            sr_no="1",
            video_id="abc123",
        )

        # Run
        ctx = run_pipeline(config=config)

        # Verify
        assert isinstance(ctx, PipelineContext)
        assert ctx.topic_row is not None
        assert ctx.script_data is not None
        assert ctx.voice_timings is not None
        assert ctx.scene_manifest is not None
        assert ctx.render_output is not None
        assert ctx.upload_result is not None
        assert ctx.published_record is not None

        # Verify stages called in order
        mock_selector.return_value.run.assert_called_once()
        mock_script_gen.return_value.run.assert_called_once()
        mock_voice.return_value.run.assert_called_once()
        mock_scene_gen.return_value.run.assert_called_once()
        mock_renderer.return_value.run.assert_called_once()
        mock_uploader.return_value.run.assert_called_once()
        mock_publisher.return_value.run.assert_called_once()

    @patch("pipeline.orchestrator.validate_required_secrets")
    def test_run_pipeline_missing_secrets(self, mock_validate, config):
        mock_validate.return_value = ["GEMINI_API_KEY"]
        with pytest.raises(OrchestratorError, match="Missing required secrets"):
            run_pipeline(config=config)

    @patch("pipeline.orchestrator.run_dry_run")
    def test_run_pipeline_dry_run_delegates(self, mock_dry_run, config):
        config.dry_run = True
        mock_dry_run.return_value = MagicMock()
        ctx = run_pipeline(config=config)
        mock_dry_run.assert_called_once()


class TestRunPipelineDryRun:
    @pytest.fixture
    def config(self, tmp_path):
        return PipelineConfig(
            gemini_api_key="test-key",
            shorts_sheet_id="test-sheet",
            google_service_account_json='{"type": "service_account"}',
            root_dir=tmp_path,
            data_dir=tmp_path / "data",
            audio_dir=tmp_path / "audio",
            output_dir=tmp_path / "output",
            shots_dir=tmp_path / "cache" / "episode_shots",
            published_path=tmp_path / "published.json",
            dry_run=True,
        )

    @patch("pipeline.orchestrator.run_dry_run")
    def test_run_pipeline_dry_run(self, mock_dry_run, config):
        mock_dry_run.return_value = MagicMock()
        ctx = run_pipeline_dry_run(config=config, sr_no_override="42")
        mock_dry_run.assert_called_once_with(config, sr_no_override="42")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])