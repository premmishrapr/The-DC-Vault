"""
Unit tests for Renderer stage.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pipeline.config import PipelineConfig
from pipeline.models import ScriptData, ScriptLine, ScriptShot, VoiceTimings, VoiceLine, WordTiming, SceneManifest, SceneShotManifest, RenderOutput
from pipeline.stages.renderer import Renderer, RendererError


class TestRenderer:
    @pytest.fixture
    def config(self, tmp_path):
        return PipelineConfig(
            root_dir=tmp_path,
            data_dir=tmp_path / "data",
            audio_dir=tmp_path / "audio",
            output_dir=tmp_path / "output",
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
                    words=[WordTiming(word="Line", start=0.12, end=0.5)],
                ),
                VoiceLine(
                    index=1,
                    text="Line two",
                    spoken="Line two",
                    start=6.2,
                    end=12.0,
                    duration=5.8,
                    words=[WordTiming(word="Line", start=6.2, end=6.5)],
                ),
                VoiceLine(
                    index=2,
                    text="Line three",
                    spoken="Line three",
                    start=12.2,
                    end=18.0,
                    duration=5.8,
                    words=[WordTiming(word="Line", start=12.2, end=12.5)],
                ),
                VoiceLine(
                    index=3,
                    text="Line four",
                    spoken="Line four",
                    start=18.2,
                    end=24.0,
                    duration=5.8,
                    words=[WordTiming(word="Line", start=18.2, end=18.5)],
                ),
                VoiceLine(
                    index=4,
                    text="Line five",
                    spoken="Line five",
                    start=24.2,
                    end=28.0,
                    duration=3.8,
                    words=[WordTiming(word="Line", start=24.2, end=24.5)],
                ),
            ],
            words=[],
        )

    @pytest.fixture
    def scene_manifest(self, tmp_path):
        shots_dir = tmp_path / "cache" / "episode_shots"
        shots_dir.mkdir(parents=True, exist_ok=True)
        (shots_dir / "shot_00.jpg").write_bytes(b"fake")
        (shots_dir / "shot_01.jpg").write_bytes(b"fake")
        (shots_dir / "shot_02.jpg").write_bytes(b"fake")
        (shots_dir / "shot_03.jpg").write_bytes(b"fake")
        (shots_dir / "shot_04.jpg").write_bytes(b"fake")
        return SceneManifest(
            case_id="TRF-001",
            topic="Test Topic",
            model="flux",
            shot_count=5,
            shots=[
                SceneShotManifest(index=0, file=str(shots_dir / "shot_00.jpg"), source="fallback", seed=123, prompt="Scene 1"),
                SceneShotManifest(index=1, file=str(shots_dir / "shot_01.jpg"), source="fallback", seed=456, prompt="Scene 2"),
                SceneShotManifest(index=2, file=str(shots_dir / "shot_02.jpg"), source="fallback", seed=789, prompt="Scene 3"),
                SceneShotManifest(index=3, file=str(shots_dir / "shot_03.jpg"), source="fallback", seed=101, prompt="Scene 4"),
                SceneShotManifest(index=4, file=str(shots_dir / "shot_04.jpg"), source="fallback", seed=112, prompt="Scene 5"),
            ],
            out_dir=str(shots_dir),
        )

    def test_validate_input_ok(self, config, script_data, voice_timings, scene_manifest):
        # Create dummy audio file
        config.audio_dir.mkdir(parents=True, exist_ok=True)
        (config.audio_dir / "mix.m4a").write_bytes(b"fake audio")

        renderer = Renderer(config)
        ok, err = renderer.validate_input(script_data, voice_timings, scene_manifest)
        assert ok
        assert err is None

    def test_validate_input_missing_audio(self, config, script_data, voice_timings, scene_manifest):
        renderer = Renderer(config)
        ok, err = renderer.validate_input(script_data, voice_timings, scene_manifest)
        assert not ok
        assert "audio" in err.lower()

    def test_validate_input_missing_shots(self, config, script_data, voice_timings):
        manifest = SceneManifest(case_id="", topic="", model="", shot_count=0, shots=[], out_dir="")
        renderer = Renderer(config)
        ok, err = renderer.validate_input(script_data, voice_timings, manifest)
        assert not ok
        assert "shots" in err.lower()

    @patch("pipeline.stages.renderer.subprocess.run")
    def test_run_creates_output(self, mock_run, config, script_data, voice_timings, scene_manifest, tmp_path):
        # Setup mock
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = "[render] Completed"
        mock_result.stderr = ""
        mock_run.return_value = mock_result

        # Create dummy audio and output files
        config.audio_dir.mkdir(parents=True, exist_ok=True)
        (config.audio_dir / "mix.m4a").write_bytes(b"fake audio")
        config.output_dir.mkdir(parents=True, exist_ok=True)
        out_video = config.output_dir / "short.mp4"
        out_thumb = config.output_dir / "thumbnail.jpg"
        out_video.write_bytes(b"fake video")
        out_thumb.write_bytes(b"fake thumb")

        # Mock ffprobe
        with patch("pipeline.stages.renderer.subprocess.run") as mock_ffprobe:
            mock_ffprobe.return_value = MagicMock(
                returncode=0,
                stdout='{"streams": [{"codec_type": "video", "width": 1080, "height": 1920, "r_frame_rate": "60/1"}]}',
                stderr="",
            )

            renderer = Renderer(config)
            output = renderer.run(
                script_data=script_data,
                voice_timings=voice_timings,
                scene_manifest=scene_manifest,
                out_path=out_video,
                thumb_path=out_thumb,
            )

        assert isinstance(output, RenderOutput)
        assert output.video_path == str(out_video)
        assert output.thumbnail_path == str(out_thumb)
        assert output.width == 1080
        assert output.height == 1920
        assert output.fps == 60


if __name__ == "__main__":
    pytest.main([__file__, "-v"])