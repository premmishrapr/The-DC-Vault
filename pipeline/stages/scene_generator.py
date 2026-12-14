"""
Scene Generator Stage — Wraps generate_scene_shots.py for pipeline integration.

Input: ScriptData + VoiceTimings
Output: SceneManifest (shot_XX.jpg files + manifest.json)
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from pipeline.config import PipelineConfig
from pipeline.models import ScriptData, VoiceTimings, SceneManifest, SceneShotManifest


class SceneGeneratorError(Exception):
    """Raised when scene generation fails."""

    pass


class SceneGenerator:
    """
    Stage: Generate per-shot scene images.

    Wraps scripts/generate_scene_shots.py via subprocess.
    """

    def __init__(self, config: PipelineConfig):
        self.config = config

    def validate_input(self, script_data: ScriptData, voice_timings: VoiceTimings) -> tuple[bool, str | None]:
        """Validate inputs have required data."""
        if not script_data.shots:
            return False, "ScriptData missing shots"
        if not script_data.lines:
            return False, "ScriptData missing lines"
        if not voice_timings.lines:
            return False, "VoiceTimings missing lines"
        return True, None

    def run(
        self,
        script_data: ScriptData,
        voice_timings: VoiceTimings,
        out_dir: Path | None = None,
        dry_run: bool = False,
        allow_fallback: bool = False,
    ) -> SceneManifest:
        """
        Generate scene images for each shot.

        Args:
            script_data: Validated script with shots
            voice_timings: Voice timings with line data
            out_dir: Output directory (default: config.shots_dir)
            dry_run: If True, skip external API calls (use fallback only)
            allow_fallback: If True, permit visual fallback when AI providers fail (e.g., preview dry-run)

        Returns:
            SceneManifest with generated shot files
        """
        ok, err = self.validate_input(script_data, voice_timings)
        if not ok:
            raise SceneGeneratorError(f"Invalid input: {err}")

        if out_dir is None:
            out_dir = self.config.shots_dir

        out_dir.mkdir(parents=True, exist_ok=True)

        # Write script.json and lines.json for the generator script
        script_path = self.config.data_dir / "script.json"
        lines_path = self.config.data_dir / "lines.json"

        script_path.write_text(
            script_data.model_dump_json(indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        lines_path.write_text(
            voice_timings.model_dump_json(indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        # Build command
        cmd = [
            sys.executable,
            str(self.config.root_dir / "scripts" / "generate_scene_shots.py"),
            "--script", str(script_path),
            "--lines", str(lines_path),
            "--out-dir", str(out_dir),
            "--model", self.config.pollinations_image_model,
        ]
        if not dry_run and not allow_fallback:
            cmd.append("--strict")

        # Set environment for dry-run vs AI generation
        env = os.environ.copy()
        if dry_run:
            env["POLLINATIONS_API_KEY"] = ""  # Force offline fallback
            env["GEMINI_API_KEY"] = ""
            env["DRY_RUN"] = "true"
        else:
            if self.config.pollinations_api_key:
                env["POLLINATIONS_API_KEY"] = self.config.pollinations_api_key.strip()
            if self.config.gemini_api_key:
                env["GEMINI_API_KEY"] = self.config.gemini_api_key.strip()
            env["DRY_RUN"] = "true" if allow_fallback else "false"

        try:
            result = subprocess.run(
                cmd,
                cwd=str(self.config.root_dir),
                capture_output=True,
                text=True,
                check=True,
                env=env,
            )
            print(result.stdout)
            if result.stderr:
                print(result.stderr, file=sys.stderr)
        except subprocess.CalledProcessError as e:
            raise SceneGeneratorError(f"Scene generation failed: {e.stderr}") from e

        # Load manifest
        manifest_path = out_dir / "manifest.json"
        if not manifest_path.exists():
            raise SceneGeneratorError(f"Manifest not created: {manifest_path}")

        import json
        manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
        shots_list = manifest_data.get("shots", [])
        if not dry_run and not allow_fallback:
            fallback_shots = [
                s.get("index")
                for s in shots_list
                if s.get("source") not in ("pollinations", "gemini_image")
            ]
            if fallback_shots:
                raise SceneGeneratorError(
                    f"Live mode forbids fallback scene images (shots {fallback_shots}); AI generation must succeed."
                )

        # Convert to SceneManifest model
        return SceneManifest(
            case_id=manifest_data.get("case_id", ""),
            topic=manifest_data.get("topic", ""),
            model=manifest_data.get("model", "flux"),
            shot_count=manifest_data.get("shot_count", 0),
            shots=[
                SceneShotManifest(**shot) for shot in shots_list
            ],
            out_dir=str(out_dir),
        )


# CLI entry point for standalone testing
def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Scene Generator Stage CLI")
    parser.add_argument("--script", type=Path, required=True, help="Path to script.json")
    parser.add_argument("--lines", type=Path, required=True, help="Path to lines.json")
    parser.add_argument("--out-dir", type=Path, default=Path("cache/episode_shots"))
    parser.add_argument("--dry-run", action="store_true", help="Use fallback images only")
    parser.add_argument("--config-root", default=".", help="Config root directory")
    args = parser.parse_args()

    try:
        config = load_config(Path(args.config_root))
        # Load script data
        import json
        script_data = ScriptData.model_validate_json(args.script.read_text(encoding="utf-8"))
        voice_timings = VoiceTimings.model_validate_json(args.lines.read_text(encoding="utf-8"))

        generator = SceneGenerator(config)
        manifest = generator.run(
            script_data=script_data,
            voice_timings=voice_timings,
            out_dir=args.out_dir,
            dry_run=args.dry_run,
        )
        print(manifest.model_dump_json(indent=2))
        return 0
    except Exception as e:
        print(f"[error] {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    from pipeline.config import load_config
    from pipeline.models import ScriptData, VoiceTimings
    from pathlib import Path
    import os
    sys.exit(main())