"""
Renderer Stage — Wraps render.mjs for pipeline integration.

Input: ScriptData + VoiceTimings + SceneManifest
Output: RenderOutput (short.mp4 + thumbnail.jpg)
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from pipeline.config import PipelineConfig
from pipeline.models import ScriptData, VoiceTimings, SceneManifest, RenderOutput


class RendererError(Exception):
    """Raised when rendering fails."""

    pass


class Renderer:
    """
    Stage: Render final video via Node.js + Puppeteer + FFmpeg.

    Wraps render.mjs via subprocess.
    """

    def __init__(self, config: PipelineConfig):
        self.config = config

    def validate_input(
        self,
        script_data: ScriptData,
        voice_timings: VoiceTimings,
        scene_manifest: SceneManifest,
    ) -> tuple[bool, str | None]:
        """Validate inputs have required data."""
        if not script_data.shots:
            return False, "ScriptData missing shots"
        if not voice_timings.lines:
            return False, "VoiceTimings missing lines"
        if scene_manifest.shot_count == 0:
            return False, "SceneManifest has no shots"
        if not self.config.audio_dir.joinpath("mix.m4a").exists():
            return False, "Audio mix.m4a not found"
        return True, None

    def run(
        self,
        script_data: ScriptData,
        voice_timings: VoiceTimings,
        scene_manifest: SceneManifest,
        out_path: Path | None = None,
        thumb_path: Path | None = None,
        max_seconds: float | None = None,
        workers: int | None = None,
        dry_run: bool = False,
    ) -> RenderOutput:
        """
        Render video via Node.js compositor.

        Args:
            script_data: Validated script with shots
            voice_timings: Voice timings with word-level data
            scene_manifest: Generated scene images
            out_path: Output MP4 path (default: config.output_dir/short.mp4)
            thumb_path: Output thumbnail path (default: config.output_dir/thumbnail.jpg)
            max_seconds: Max duration to render (None = full)
            workers: Number of parallel workers (default: config.workers)
            dry_run: Ignored (rendering is local)

        Returns:
            RenderOutput with video and thumbnail paths
        """
        ok, err = self.validate_input(script_data, voice_timings, scene_manifest)
        if not ok:
            raise RendererError(f"Invalid input: {err}")

        if out_path is None:
            out_path = self.config.output_dir / "short.mp4"
        if thumb_path is None:
            thumb_path = self.config.output_dir / "thumbnail.jpg"

        out_path.parent.mkdir(parents=True, exist_ok=True)
        thumb_path.parent.mkdir(parents=True, exist_ok=True)

        # Build command
        cmd = [
            "node",
            str(self.config.root_dir / "render.mjs"),
            "--script", str(self.config.data_dir / "script.json"),
            "--lines", str(self.config.data_dir / "lines.json"),
            "--audio", str(self.config.audio_dir / "mix.m4a"),
            "--shots-dir", str(self.config.shots_dir),
            "--out", str(out_path),
            "--thumb", str(thumb_path),
            "--workers", str(workers or self.config.workers),
        ]

        if max_seconds:
            cmd.extend(["--max-seconds", str(max_seconds)])

        # Set environment
        env = os.environ.copy()
        env["WORKERS"] = str(workers or self.config.workers)
        # Puppeteer config
        if not env.get("CHROME_PATH"):
            env["CHROME_PATH"] = "/usr/bin/google-chrome"
        if not env.get("PUPPETEER_EXECUTABLE_PATH"):
            env["PUPPETEER_EXECUTABLE_PATH"] = "/usr/bin/google-chrome"

        print(f"[renderer] Running: {' '.join(cmd)}")

        try:
            result = subprocess.run(
                cmd,
                cwd=str(self.config.root_dir),
                capture_output=True,
                text=True,
                check=True,
                env=env,
                timeout=300,  # 5 minute timeout
            )
            print(result.stdout)
            if result.stderr:
                print(result.stderr, file=sys.stderr)
        except subprocess.TimeoutExpired:
            raise RendererError("Rendering timed out after 5 minutes")
        except subprocess.CalledProcessError as e:
            raise RendererError(f"Rendering failed (exit {e.returncode}): {e.stderr}") from e

        # Verify outputs
        if not out_path.exists():
            raise RendererError(f"Output video not created: {out_path}")
        if not thumb_path.exists():
            raise RendererError(f"Output thumbnail not created: {thumb_path}")

        # Probe video for metadata
        duration_sec = voice_timings.total_duration
        size_mb = out_path.stat().st_size / (1024 * 1024)

        try:
            probe_cmd = [
                "ffprobe", "-v", "error",
                "-show_entries", "stream=width,height,r_frame_rate",
                "-of", "json", str(out_path),
            ]
            probe_result = subprocess.run(probe_cmd, capture_output=True, text=True, check=True)
            import json
            probe_data = json.loads(probe_result.stdout)
            video_stream = next(s for s in probe_data["streams"] if s["codec_type"] == "video")
            width = video_stream.get("width", 1080)
            height = video_stream.get("height", 1920)
            fps_str = video_stream.get("r_frame_rate", "60/1")
            fps = 60
            if "/" in fps_str:
                num, den = fps_str.split("/")
                fps = int(num) // int(den) if int(den) > 0 else 60
        except Exception:
            width, height, fps = 1080, 1920, 60

        return RenderOutput(
            video_path=str(out_path),
            thumbnail_path=str(thumb_path),
            width=width,
            height=height,
            fps=fps,
            duration_sec=duration_sec,
            size_mb=round(size_mb, 2),
        )


# CLI entry point for standalone testing
def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Renderer Stage CLI")
    parser.add_argument("--script", type=Path, required=True, help="Path to script.json")
    parser.add_argument("--lines", type=Path, required=True, help="Path to lines.json")
    parser.add_argument("--shots-dir", type=Path, required=True, help="Path to shots directory")
    parser.add_argument("--audio", type=Path, required=True, help="Path to mix.m4a")
    parser.add_argument("--out", type=Path, default=Path("output/short.mp4"))
    parser.add_argument("--thumb", type=Path, default=Path("output/thumbnail.jpg"))
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-seconds", type=float, default=None)
    parser.add_argument("--config-root", default=".", help="Config root directory")
    args = parser.parse_args()

    try:
        config = load_config(Path(args.config_root))
        # Load data
        import json
        script_data = ScriptData.model_validate_json(args.script.read_text(encoding="utf-8"))
        voice_timings = VoiceTimings.model_validate_json(args.lines.read_text(encoding="utf-8"))

        # Build manifest from shots dir
        shots_dir = args.shots_dir
        shots = []
        if shots_dir.exists():
            for f in sorted(shots_dir.glob("shot_*.jpg")):
                shots.append(f)
        manifest = SceneManifest(
            case_id=script_data.case_id,
            topic=script_data.topic,
            model="flux",
            shot_count=len(shots),
            shots=[],
            out_dir=str(shots_dir),
        )

        renderer = Renderer(config)
        output = renderer.run(
            script_data=script_data,
            voice_timings=voice_timings,
            scene_manifest=manifest,
            out_path=args.out,
            thumb_path=args.thumb,
            workers=args.workers,
            max_seconds=args.max_seconds,
        )
        print(output.model_dump_json(indent=2))
        return 0
    except Exception as e:
        print(f"[error] {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    from pipeline.config import load_config
    from pipeline.models import ScriptData, VoiceTimings, SceneManifest
    from pathlib import Path
    import os
    sys.exit(main())