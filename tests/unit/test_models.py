"""
Unit tests for pipeline models.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from pipeline.models import (
    TopicRow,
    ScriptLine,
    ScriptShot,
    ScriptData,
    WordTiming,
    VoiceLine,
    VoiceTimings,
    SceneShotManifest,
    SceneManifest,
    RenderOutput,
    UploadResult,
    PublishedRecord,
    PipelineConfig,
    PipelineContext,
    VALID_PRESETS,
)


class TestTopicRow:
    def test_minimal(self):
        row = TopicRow(sheet_id="s", tab_name="t", row_number=1, sr_no="1", topic="Test")
        assert row.topic == "Test"
        assert row.category == "Dark History & Geopolitics"
        assert row.year == "Classified Archive"
        assert row.status == "Pending"

    def test_full(self):
        row = TopicRow(
            sheet_id="s",
            tab_name="t",
            row_number=1,
            sr_no="1",
            topic="Test",
            category="Custom",
            year="2020",
            mystery="Mystery",
            twist="Twist",
            hook="Hook",
        )
        assert row.category == "Custom"
        assert row.mystery == "Mystery"


class TestScriptLine:
    def test_display_defaults_to_text(self):
        line = ScriptLine(text="Hello world")
        assert line.display == "Hello world"

    def test_pause_after_clamped(self):
        line = ScriptLine(text="Test", pause_after=0.5)
        assert line.pause_after == 0.12  # max
        line = ScriptLine(text="Test", pause_after=0.01)
        assert line.pause_after == 0.02  # min


class TestScriptShot:
    def test_valid_preset(self):
        shot = ScriptShot(lineIndex=0, preset="mapStrike", headline="HEADLINE", visual_prompt="Scene")
        assert shot.preset == "mapStrike"

    def test_invalid_preset_raises(self):
        with pytest.raises(ValidationError):
            ScriptShot(lineIndex=0, preset="invalidPreset", headline="H", visual_prompt="S")


class TestScriptData:
    def test_minimal_valid(self):
        data = ScriptData(
            case_id="TRF-001",
            sr_no="1",
            row_number=1,
            topic="Test",
            category="History",
            year="2020",
            word_count=70,
            lines=[ScriptLine(text="Line " + "word " * 14) for _ in range(5)],
            shots=[ScriptShot(lineIndex=i, preset="mapStrike", headline="H", visual_prompt="S") for i in range(5)],
        )
        assert len(data.lines) == 5
        assert data.word_count >= 65

    def test_youtube_title_truncated(self):
        data = ScriptData(
            case_id="TRF-001",
            sr_no="1",
            row_number=1,
            topic="Test",
            category="History",
            year="2020",
            word_count=70,
            youtube_title="A" * 150,
            lines=[ScriptLine(text="Line " + "word " * 14) for _ in range(5)],
            shots=[ScriptShot(lineIndex=i, preset="mapStrike", headline="H", visual_prompt="S") for i in range(5)],
        )
        assert len(data.youtube_title) <= 100

    def test_youtube_title_ensures_shorts_tag(self):
        data = ScriptData(
            case_id="TRF-001",
            sr_no="1",
            row_number=1,
            topic="Test",
            category="History",
            year="2020",
            word_count=70,
            youtube_title="My Title",
            lines=[ScriptLine(text="Line " + "word " * 14) for _ in range(5)],
            shots=[ScriptShot(lineIndex=i, preset="mapStrike", headline="H", visual_prompt="S") for i in range(5)],
        )
        assert "#shorts" in data.youtube_title.lower()


class TestVoiceTimings:
    def test_valid(self):
        timings = VoiceTimings(
            voice="en-US-AndrewNeural",
            rate="+14%",
            pitch="-2Hz",
            total_duration=28.5,
            line_count=5,
            lines=[],
        )
        assert timings.total_duration == 28.5

    def test_duration_bounds(self):
        with pytest.raises(ValidationError):
            VoiceTimings(voice="v", rate="r", pitch="p", total_duration=10, line_count=5, lines=[])
        with pytest.raises(ValidationError):
            VoiceTimings(voice="v", rate="r", pitch="p", total_duration=100, line_count=5, lines=[])


class TestSceneManifest:
    def test_valid(self):
        manifest = SceneManifest(
            case_id="TRF-001",
            topic="Test",
            model="flux",
            shot_count=2,
            shots=[
                SceneShotManifest(index=0, file="a.jpg", source="fallback", seed=1, prompt="p"),
                SceneShotManifest(index=1, file="b.jpg", source="fallback", seed=2, prompt="p"),
            ],
            out_dir="/tmp/shots",
        )
        assert manifest.shot_count == 2


class TestRenderOutput:
    def test_valid(self):
        output = RenderOutput(
            video_path="/tmp/out.mp4",
            thumbnail_path="/tmp/thumb.jpg",
            duration_sec=28.5,
            size_mb=15.2,
        )
        assert output.width == 1080
        assert output.height == 1920
        assert output.fps == 60


class TestUploadResult:
    def test_valid(self):
        result = UploadResult(
            video_id="abc123",
            url="https://youtube.com/shorts/abc123",
            privacy_status="public",
            uploaded_at_utc="2026-12-13T04:30:00Z",
            uploaded_at_ist="2026-12-13 10:00:00 IST",
        )
        assert result.privacy_status == "public"

    def test_invalid_privacy_raises(self):
        with pytest.raises(ValidationError):
            UploadResult(
                video_id="abc123",
                url="https://youtube.com/shorts/abc123",
                privacy_status="invalid",
                uploaded_at_utc="2026-12-13T04:30:00Z",
                uploaded_at_ist="2026-12-13 10:00:00 IST",
            )


class TestPublishedRecord:
    def test_valid(self):
        record = PublishedRecord(
            sr_no="1",
            row_number=1,
            topic="Test",
            video_id="abc123",
            url="https://youtube.com/shorts/abc123",
            privacy_status="public",
            published_at_utc="2026-12-13T04:30:00Z",
            published_at_ist="2026-12-13 10:00:00 IST",
        )
        assert record.dry_run is False


class TestPipelineConfig:
    def test_valid(self):
        config = PipelineConfig(
            gemini_api_key="key",
            shorts_sheet_id="sheet",
            google_service_account_json="{}",
            google_client_id="id",
            google_client_secret="secret",
            google_refresh_token="token",
        )
        assert config.gemini_api_key == "key"


class TestPipelineContext:
    def test_defaults(self):
        config = PipelineConfig()
        ctx = PipelineContext(config=config)
        assert ctx.is_dry_run is False
        assert ctx.errors == []
        assert ctx.warnings == []
        assert ctx.topic_row is None
        assert ctx.script_data is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])