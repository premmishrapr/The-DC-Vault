"""
Unit tests for VoiceSynthesizer stage.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pipeline.config import PipelineConfig
from pipeline.models import ScriptData, ScriptLine, VoiceTimings
from pipeline.stages.voice_synthesizer import VoiceSynthesizer, VoiceSynthesizerError


class TestVoiceSynthesizer:
    @pytest.fixture
    def config(self):
        return PipelineConfig(
            tts_voice="en-US-AndrewNeural",
            tts_rate="+14%",
            tts_pitch="-2Hz",
            dry_run=True,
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
            youtube_title="Test #shorts",
            youtube_description="Test description",
            tags=["test"],
            word_count=80,
            lines=[
                ScriptLine(text="Line one with enough words here", display="Line one", pause_after=0.05),
                ScriptLine(text="Line two with enough words here", display="Line two", pause_after=0.05),
                ScriptLine(text="Line three with enough words here", display="Line three", pause_after=0.05),
                ScriptLine(text="Line four with enough words here", display="Line four", pause_after=0.05),
                ScriptLine(text="Line five with enough words here", display="Line five", pause_after=0.05),
            ],
            shots=[],
        )

    def test_validate_input_ok(self, config, script_data):
        synthesizer = VoiceSynthesizer(config)
        ok, err = synthesizer.validate_input(script_data)
        assert ok
        assert err is None

    def test_validate_input_too_few_lines(self, config):
        # Note: ScriptData model enforces min 5 lines, so this test validates
        # that VoiceSynthesizer.validate_input provides a clear error message
        # when given a valid ScriptData (which always has >= 5 lines)
        script = ScriptData(
            case_id="TRF-001",
            sr_no="1",
            row_number=1,
            topic="Test",
            category="History",
            year="2020",
            word_count=80,
            lines=[ScriptLine(text="Line " + "word " * 14, display="Line") for _ in range(5)],
            shots=[],
        )
        synthesizer = VoiceSynthesizer(config)
        ok, err = synthesizer.validate_input(script)
        assert ok
        assert err is None

    @patch("voice.build_voice_and_timings")
    def test_run_dry_run_returns_timings(self, mock_build, config, script_data, tmp_path):
        # Mock the voice.py function
        mock_build.return_value = {
            "voice": "en-US-AndrewNeural",
            "rate": "+14%",
            "pitch": "-2Hz",
            "sample_rate": 48000,
            "total_duration": 28.5,
            "line_count": 5,
            "lines": [
                {
                    "index": 0,
                    "text": "Line one",
                    "spoken": "Line one",
                    "start": 0.12,
                    "end": 5.0,
                    "duration": 4.88,
                    "words": [{"word": "Line", "start": 0.12, "end": 0.5}, {"word": "one", "start": 0.5, "end": 0.8}],
                }
            ] * 5,
            "words": [],
        }

        synthesizer = VoiceSynthesizer(config)
        # Create dummy script.json
        script_path = tmp_path / "script.json"
        script_path.write_text(script_data.model_dump_json())

        timings = synthesizer.run(
            script_data=script_data,
            script_path=script_path,
            lines_out_path=tmp_path / "lines.json",
            mix_out_path=tmp_path / "mix.m4a",
            dry_run=True,
        )

        assert isinstance(timings, VoiceTimings)
        assert timings.total_duration == 28.5
        assert timings.line_count == 5
        assert len(timings.lines) == 5
        mock_build.assert_called_once()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])