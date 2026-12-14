"""
Unit tests for pipeline config.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pipeline.config import PipelineConfig, load_config, validate_required_secrets, get_env_summary
from pipeline.models import TopicRow, ScriptData, VoiceTimings, PipelineContext


class TestPipelineConfig:
    def test_defaults(self):
        # Use load_config with a temp dir to get defaults
        config = load_config(root_dir=Path("/tmp"))
        assert config.max_shorts_per_day == 2
        assert config.workers == 4
        assert config.yt_category_id == "27"
        assert config.tts_voice == "en-US-AndrewNeural"
        assert config.tts_rate == "+14%"
        assert config.tts_pitch == "-2Hz"
        assert config.pollinations_image_model == "flux"
        assert config.dry_run is False
        assert config.privacy_status == "public"
        assert config.sheet_tab == "Shorts Topics"

    def test_gemini_model_list_parsing(self):
        config = load_config(root_dir=Path("/tmp"), overrides={"gemini_models": "model1, model2,model3 "})
        assert config.gemini_model_list == ["model1", "model2", "model3"]

    def test_privacy_status_validation(self):
        config = load_config(root_dir=Path("/tmp"), overrides={"privacy_status": "PUBLIC"})
        assert config.privacy_status == "public"
        config = load_config(root_dir=Path("/tmp"), overrides={"privacy_status": "invalid"})
        assert config.privacy_status == "public"

    def test_workers_clamped(self):
        config = load_config(root_dir=Path("/tmp"), overrides={"workers": 10})
        assert config.workers == 4
        config = load_config(root_dir=Path("/tmp"), overrides={"workers": 0})
        assert config.workers == 1


class TestLoadConfig:
    def test_loads_from_env(self, monkeypatch, tmp_path):
        monkeypatch.setenv("GEMINI_API_KEY", "test-key")
        monkeypatch.setenv("SHORTS_SHEET_ID", "test-sheet")
        monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_JSON", '{"type": "service_account"}')
        monkeypatch.setenv("GOOGLE_CLIENT_ID", "client-id")
        monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "secret")
        monkeypatch.setenv("GOOGLE_REFRESH_TOKEN", "refresh")
        monkeypatch.setenv("MAX_SHORTS_PER_DAY", "3")
        monkeypatch.setenv("WORKERS", "2")
        monkeypatch.setenv("DRY_RUN", "true")
        monkeypatch.setenv("PRIVACY_STATUS", "unlisted")
        monkeypatch.setenv("SR_NO", "42")

        config = load_config(root_dir=tmp_path)
        assert config.gemini_api_key == "test-key"
        assert config.shorts_sheet_id == "test-sheet"
        assert config.max_shorts_per_day == 3
        assert config.workers == 2
        assert config.dry_run is True
        assert config.privacy_status == "unlisted"
        assert config.sr_no_override == "42"

    def test_path_resolution(self, tmp_path):
        config = load_config(root_dir=tmp_path)
        assert config.root_dir == tmp_path.resolve()
        assert config.data_dir == tmp_path / "data"
        assert config.audio_dir == tmp_path / "audio"
        assert config.output_dir == tmp_path / "output"
        assert config.shots_dir == tmp_path / "cache" / "episode_shots"
        assert config.plates_cache_dir == tmp_path / "cache" / "plates"
        assert config.published_path == tmp_path / "published.json"


class TestValidateRequiredSecrets:
    def test_all_present(self):
        config = load_config(root_dir=Path("/tmp"), overrides={
            "gemini_api_key": "key",
            "shorts_sheet_id": "sheet",
            "google_service_account_json": "{}",
            "google_client_id": "id",
            "google_client_secret": "secret",
            "google_refresh_token": "token",
            "dry_run": False,
        })
        missing = validate_required_secrets(config, require_youtube=True)
        assert missing == []

    def test_missing_gemini(self):
        config = load_config(root_dir=Path("/tmp"), overrides={
            "shorts_sheet_id": "sheet",
            "google_service_account_json": "{}",
            "google_client_id": "id",
            "google_client_secret": "secret",
            "google_refresh_token": "token",
            "dry_run": False,
        })
        missing = validate_required_secrets(config, require_youtube=True)
        assert "GEMINI_API_KEY" in missing

    def test_dry_run_skips_youtube(self):
        config = load_config(root_dir=Path("/tmp"), overrides={
            "gemini_api_key": "key",
            "shorts_sheet_id": "sheet",
            "google_service_account_json": "{}",
            "dry_run": True,
        })
        missing = validate_required_secrets(config, require_youtube=True)
        assert missing == []

    def test_dry_run_false_requires_youtube(self):
        config = load_config(root_dir=Path("/tmp"), overrides={
            "gemini_api_key": "key",
            "shorts_sheet_id": "sheet",
            "google_service_account_json": "{}",
            "dry_run": False,
        })
        missing = validate_required_secrets(config, require_youtube=True)
        assert "GOOGLE_CLIENT_ID" in missing
        assert "GOOGLE_CLIENT_SECRET" in missing
        assert "GOOGLE_REFRESH_TOKEN" in missing


class TestGetEnvSummary:
    def test_redacts_secrets(self):
        config = load_config(root_dir=Path("/tmp"), overrides={
            "gemini_api_key": "secret-key",
            "shorts_sheet_id": "sheet-id",
            "google_service_account_json": "{}",
            "google_client_id": "client-id",
            "google_client_secret": "client-secret",
            "google_refresh_token": "refresh-token",
            "pollinations_api_key": "pollinations-key",
            "dry_run": True,
            "privacy_status": "private",
            "sr_no_override": "42",
        })
        summary = get_env_summary(config)
        assert summary["has_gemini_key"] is True
        assert summary["has_sheet_id"] is True
        assert summary["has_service_account"] is True
        assert summary["has_youtube_creds"] is True
        assert summary["has_pollinations_key"] is True
        assert summary["dry_run"] is True
        assert summary["privacy_status"] == "private"
        assert summary["sr_no_override"] == "42"
        # Secrets not exposed
        assert "gemini_api_key" not in summary
        assert "secret-key" not in str(summary)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])