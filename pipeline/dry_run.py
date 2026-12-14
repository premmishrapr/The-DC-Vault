"""
Dry-run execution helper for The Redacted Files pipeline.

Provides safe execution mode that generates all artifacts without uploading.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pipeline.config import PipelineConfig, load_config
from pipeline.models import PipelineContext, TopicRow
from pipeline.stages import (
    ScriptGenerator,
    VoiceSynthesizer,
    SceneGenerator,
    Renderer,
    Uploader,
    Publisher,
)


class DryRunError(Exception):
    """Raised when dry-run execution fails."""

    pass


def run_dry_run(config: PipelineConfig, sr_no_override: str = "") -> PipelineContext:
    """
    Execute full pipeline in dry-run mode.

    Generates: script.json, lines.json, mix.m4a, shot_XX.jpg, short.mp4, thumbnail.jpg
    Does NOT: upload to YouTube, update Google Sheet, append to published.json

    Args:
        config: Pipeline configuration
        sr_no_override: Optional Sr. No. to process

    Returns:
        PipelineContext with all stage outputs
    """
    # Force dry-run mode
    config.dry_run = True
    if sr_no_override:
        config.sr_no_override = sr_no_override

    ctx = PipelineContext(config=config, is_dry_run=True)

    print(f"[dry-run] Starting pipeline for SR_NO={sr_no_override or 'auto'}")

    # Stage 1: Topic Selection (mock for dry-run)
    print("[dry-run] Stage 1/7: Topic Selection (mock)")
    sr_no = config.sr_no_override or "1"
    ctx.topic_row = TopicRow(
        sheet_id="mock-sheet",
        tab_name="Shorts Topics",
        row_number=1,
        sr_no=sr_no,
        topic=f"Doomsday's True Origin ({sr_no})",
        category="DC Comics Lore & Breakdowns",
        year="1992 // Krypton",
        status="Pending",
        mystery="Before killing Superman, Doomsday died thousands of times in prehistoric Krypton's deadliest cloning pit.",
        twist="Bertron spliced survival instincts into every rebirth until Doomsday became immune to every force that killed him.",
        hook="Why Superman could never permanently put Doomsday down.",
    )
    print(f"[dry-run] Selected: {ctx.topic_row.topic} (SR#{ctx.topic_row.sr_no})")

    # Stage 2: Script Generation (fallback)
    print("[dry-run] Stage 2/7: Script Generation (fallback)")
    generator = ScriptGenerator(config)
    ctx.script_data = generator.run(ctx.topic_row, dry_run=True)
    print(f"[dry-run] Script: {len(ctx.script_data.lines)} lines, {ctx.script_data.word_count} words")

    # Stage 3: Voice Synthesis (synthetic)
    print("[dry-run] Stage 3/7: Voice Synthesis (synthetic)")
    synthesizer = VoiceSynthesizer(config)
    ctx.voice_timings = synthesizer.run(ctx.script_data, dry_run=True)
    print(f"[dry-run] Audio: {ctx.voice_timings.total_duration:.2f}s, {ctx.voice_timings.line_count} lines")

    # Stage 4: Scene Generation (fallback)
    print("[dry-run] Stage 4/7: Scene Generation (fallback)")
    scene_gen = SceneGenerator(config)
    ctx.scene_manifest = scene_gen.run(ctx.script_data, ctx.voice_timings, dry_run=True)
    print(f"[dry-run] Scenes: {ctx.scene_manifest.shot_count} shots generated")

    # Stage 5: Rendering
    print("[dry-run] Stage 5/7: Video Rendering")
    renderer = Renderer(config)
    ctx.render_output = renderer.run(
        ctx.script_data, ctx.voice_timings, ctx.scene_manifest, dry_run=True
    )
    print(f"[dry-run] Video: {ctx.render_output.video_path} ({ctx.render_output.size_mb:.2f} MB)")

    # Stage 6: Upload (mock)
    print("[dry-run] Stage 6/7: YouTube Upload (mock)")
    uploader = Uploader(config)
    ctx.upload_result = uploader.run(ctx.script_data, ctx.render_output, dry_run=True)
    print(f"[dry-run] Upload (mock): {ctx.upload_result.video_id}")

    # Stage 7: Publish (mock)
    print("[dry-run] Stage 7/7: Sheet/Published Update (mock)")
    publisher = Publisher(config)
    ctx.published_record = publisher.run(ctx.topic_row, ctx.upload_result, dry_run=True)
    print(f"[dry-run] Published (mock): {ctx.published_record.dry_run}")

    print("[dry-run] Pipeline completed successfully!")
    return ctx


def main() -> int:
    """CLI entry point for dry-run execution."""
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Run pipeline in dry-run mode")
    parser.add_argument("--sr-no", default="", help="Sr. No. override")
    parser.add_argument("--config-root", default=".", help="Config root directory")
    args = parser.parse_args()

    try:
        config = load_config(Path(args.config_root))
        ctx = run_dry_run(config, sr_no_override=args.sr_no)
        print("\n[dry-run] Summary:")
        print(f"  Topic: {ctx.topic_row.topic}")
        print(f"  Script: {ctx.script_data.youtube_title}")
        print(f"  Duration: {ctx.voice_timings.total_duration:.2f}s")
        print(f"  Video: {ctx.render_output.video_path}")
        print(f"  Thumbnail: {ctx.render_output.thumbnail_path}")
        return 0
    except Exception as e:
        print(f"[dry-run] Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    import sys
    sys.exit(main())