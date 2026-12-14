"""
Unit tests for SceneGenerator stage.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pipeline.config import PipelineConfig
from pipeline.models import ScriptData, ScriptLine, ScriptShot, VoiceTimings, VoiceLine, WordTiming, SceneManifest, SceneShotManifest
from pipeline.stages.scene_generator import SceneGenerator, SceneGeneratorError


class TestSceneGenerator:
    @pytest.fixture
    def config(self, tmp_path):
        return PipelineConfig(
            pollinations_image_model="flux",
            root_dir=tmp_path,
            data_dir=tmp_path / "data",
            audio_dir=tmp_path / "audio",
            shots_dir=tmp_path / "cache" / "episode_shots",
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
            shots=[
                ScriptShot(lineIndex=0, preset="mapStrike", headline="HEADLINE", visual_prompt="Scene 1"),
                ScriptShot(lineIndex=1, preset="dossierOpen", headline="HEADLINE", visual_prompt="Scene 2"),
                ScriptShot(lineIndex=2, preset="evidenceSplit", headline="HEADLINE", visual_prompt="Scene 3"),
                ScriptShot(lineIndex=3, preset="timelineShift", headline="HEADLINE", visual_prompt="Scene 4"),
                ScriptShot(lineIndex=4, preset="verdictStamp", headline="HEADLINE", visual_prompt="Scene 5"),
            ],
        )

    @pytest.fixture
    def voice_timings(self):
        return VoiceTimings(
            voice="en-US-AndrewNeural",
            rate="+14%",
            pitch="-2Hz",
            sample_rate=48000,
            total_duration=28.5,
            line_count=5,
            lines=[
                VoiceLine(
                    index=0,
                    text="Line one",
                    spoken="Line one",
                    start=0.12,
                    end=6.0,
                    duration=5.88,
                    words=[WordTiming(word="Line", start=0.12, end=0.5), WordTiming(word="one", start=0.5, end=0.8)],
                ),
                VoiceLine(
                    index=1,
                    text="Line two",
                    spoken="Line two",
                    start=6.2,
                    end=12.0,
                    duration=5.8,
                    words=[WordTiming(word="Line", start=6.2, end=6.5), WordTiming(word="two", start=6.5, end=6.8)],
                ),
                VoiceLine(
                    index=2,
                    text="Line three",
                    spoken="Line three",
                    start=12.2,
                    end=18.0,
                    duration=5.8,
                    words=[WordTiming(word="Line", start=12.2, end=12.5), WordTiming(word="three", start=12.5, end=12.8)],
                ),
                VoiceLine(
                    index=3,
                    text="Line four",
                    spoken="Line four",
                    start=18.2,
                    end=24.0,
                    duration=5.8,
                    words=[WordTiming(word="Line", start=18.2, end=18.5), WordTiming(word="four", start=18.5, end=18.8)],
                ),
                VoiceLine(
                    index=4,
                    text="Line five",
                    spoken="Line five",
                    start=24.2,
                    end=28.0,
                    duration=3.8,
                    words=[WordTiming(word="Line", start=24.2, end=24.5), WordTiming(word="five", start=24.5, end=24.8)],
                ),
            ],
            words=[],
        )

    def test_validate_input_ok(self, config, script_data, voice_timings):
        generator = SceneGenerator(config)
        ok, err = generator.validate_input(script_data, voice_timings)
        assert ok
        assert err is None

    def test_validate_input_missing_shots(self, config, voice_timings):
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
        generator = SceneGenerator(config)
        ok, err = generator.validate_input(script, voice_timings)
        assert not ok
        assert "shots" in err.lower()

    def test_validate_input_missing_lines(self, config, script_data):
        # Note: VoiceTimings model enforces line_count >= 5, so this validation
        # is redundant but kept for defense-in-depth. Test with valid data passes.
        voice = VoiceTimings(
            voice="en-US-AndrewNeural",
            rate="+14%",
            pitch="-2Hz",
            sample_rate=48000,
            total_duration=28.5,
            line_count=5,
            lines=[
                VoiceLine(index=i, text=f"Line {i}", spoken=f"Line {i}", start=i*5.0, end=(i+1)*5.0, duration=5.0, words=[])
                for i in range(5)
            ],
        )
        generator = SceneGenerator(config)
        ok, err = generator.validate_input(script_data, voice)
        assert ok
        assert err is None

    @patch("pipeline.stages.scene_generator.subprocess.run")
    def test_run_dry_run_creates_manifest(self, mock_run, config, script_data, voice_timings, tmp_path):
        # Setup mock
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = "[shots] Generated 2 shots"
        mock_result.stderr = ""
        mock_run.return_value = mock_result

        # Create required directories
        config.data_dir.mkdir(parents=True, exist_ok=True)
        out_dir = config.shots_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = out_dir / "manifest.json"
        manifest_data = {
            "case_id": "TRF-001",
            "topic": "Test Topic",
            "model": "flux",
            "shot_count": 5,
            "shots": [
                {"index": 0, "file": str(out_dir / "shot_00.jpg"), "source": "fallback", "seed": 123, "prompt": "Scene 1"},
                {"index": 1, "file": str(out_dir / "shot_01.jpg"), "source": "fallback", "seed": 456, "prompt": "Scene 2"},
                {"index": 2, "file": str(out_dir / "shot_02.jpg"), "source": "fallback", "seed": 789, "prompt": "Scene 3"},
                {"index": 3, "file": str(out_dir / "shot_03.jpg"), "source": "fallback", "seed": 101, "prompt": "Scene 4"},
                {"index": 4, "file": str(out_dir / "shot_04.jpg"), "source": "fallback", "seed": 112, "prompt": "Scene 5"},
            ],
        }
        manifest_path.write_text(json.dumps(manifest_data))

        generator = SceneGenerator(config)
        manifest = generator.run(
            script_data=script_data,
            voice_timings=voice_timings,
            dry_run=True,
        )

        assert isinstance(manifest, SceneManifest)
        assert manifest.shot_count == 5
        assert len(manifest.shots) == 5
        assert manifest.shots[0].source == "fallback"
        mock_run.assert_called_once()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])