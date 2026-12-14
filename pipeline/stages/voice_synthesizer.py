"""
Voice Synthesizer Stage — Wraps voice.py for pipeline integration.

Input: ScriptData
Output: VoiceTimings (lines.json) + mix.m4a audio file
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Any

from pipeline.config import PipelineConfig
from pipeline.models import ScriptData, VoiceTimings, PipelineContext


class VoiceSynthesizerError(Exception):
    """Raised when voice synthesis fails."""

    pass


class VoiceSynthesizer:
    """
    Stage: Synthesize voiceover and mix with tension bed.

    Wraps voice.py's build_voice_and_timings() function.
    """

    def __init__(self, config: PipelineConfig):
        self.config = config

    def validate_input(self, script_data: ScriptData) -> tuple[bool, str | None]:
        """Validate script has required lines."""
        if not script_data.lines or len(script_data.lines) < 5:
            return False, f"Script has insufficient lines ({len(script_data.lines)})"
        return True, None

    def run(
        self,
        script_data: ScriptData,
        script_path: Path | None = None,
        lines_out_path: Path | None = None,
        mix_out_path: Path | None = None,
        dry_run: bool = False,
    ) -> VoiceTimings:
        """
        Synthesize voice and mix audio.

        Args:
            script_data: Validated script from ScriptGenerator
            script_path: Path to write script.json (default: config.data_dir/script.json)
            lines_out_path: Path to write lines.json (default: config.data_dir/lines.json)
            mix_out_path: Path to write mix.m4a (default: config.audio_dir/mix.m4a)
            dry_run: If True, use synthetic voice (no API calls)

        Returns:
            VoiceTimings with word-level timestamps
        """
        ok, err = self.validate_input(script_data)
        if not ok:
            raise VoiceSynthesizerError(f"Invalid input: {err}")

        # Default paths
        if script_path is None:
            script_path = self.config.data_dir / "script.json"
        if lines_out_path is None:
            lines_out_path = self.config.data_dir / "lines.json"
        if mix_out_path is None:
            mix_out_path = self.config.audio_dir / "mix.m4a"

        # Ensure directories exist
        script_path.parent.mkdir(parents=True, exist_ok=True)
        lines_out_path.parent.mkdir(parents=True, exist_ok=True)
        mix_out_path.parent.mkdir(parents=True, exist_ok=True)

        # Write script.json for voice.py
        script_path.write_text(
            script_data.model_dump_json(indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        # Import voice.py dynamically to avoid circular imports
        sys.path.insert(0, str(self.config.root_dir))
        from voice import build_voice_and_timings, validate_audio_audible

        # Run synthesis
        try:
            result = asyncio.run(
                build_voice_and_timings(
                    script_path=script_path,
                    lines_out_path=lines_out_path,
                    mix_out_path=mix_out_path,
                    voice=self.config.tts_voice,
                    rate=self.config.tts_rate,
                    pitch=self.config.tts_pitch,
                    synthetic=dry_run,
                )
            )
            if not dry_run:
                if result.get("synthetic"):
                    raise VoiceSynthesizerError("Synthetic audio is forbidden in live mode.")
                validate_audio_audible(mix_out_path)
        except Exception as e:
            raise VoiceSynthesizerError(f"Voice synthesis failed: {e}") from e

        # Parse result into VoiceTimings model
        voice_timings = VoiceTimings(
            voice=result["voice"],
            rate=result["rate"],
            pitch=result["pitch"],
            sample_rate=result["sample_rate"],
            total_duration=result["total_duration"],
            line_count=result["line_count"],
            lines=[
                VoiceLine(
                    index=line["index"],
                    text=line["text"],
                    spoken=line["spoken"],
                    start=line["start"],
                    end=line["end"],
                    duration=line["duration"],
                    words=[WordTiming(**w) for w in line.get("words", [])],
                )
                for line in result["lines"]
            ],
            words=[WordTiming(**w) for w in result.get("words", [])],
        )

        return voice_timings


# Need to import VoiceLine and WordTiming for the model construction above
from pipeline.models import VoiceLine, WordTiming


# CLI entry point for standalone testing
def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Voice Synthesizer Stage CLI")
    parser.add_argument("--script", type=Path, required=True, help="Path to script.json")
    parser.add_argument("--lines-out", type=Path, default=Path("data/lines.json"))
    parser.add_argument("--mix-out", type=Path, default=Path("audio/mix.m4a"))
    parser.add_argument("--dry-run", action="store_true", help="Use synthetic voice")
    parser.add_argument("--config-root", default=".", help="Config root directory")
    args = parser.parse_args()

    try:
        config = load_config(Path(args.config_root))
        # Load script data
        import json
        script_data = ScriptData.model_validate_json(args.script.read_text(encoding="utf-8"))

        synthesizer = VoiceSynthesizer(config)
        timings = synthesizer.run(
            script_data=script_data,
            lines_out_path=args.lines_out,
            mix_out_path=args.mix_out,
            dry_run=args.dry_run,
        )
        print(timings.model_dump_json(indent=2))
        return 0
    except Exception as e:
        print(f"[error] {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    from pipeline.config import load_config
    from pathlib import Path
    sys.exit(main())