"""
Dry-run execution helper for The Redacted Files pipeline.

Provides safe execution mode that generates all artifacts without uploading.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from pipeline.config import PipelineConfig, load_config
from pipeline.models import PipelineContext, TopicRow
from pipeline.stages import (
    TopicSelector,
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


def _is_usable_secret(val: str) -> bool:
    clean = (val or "").strip()
    return bool(clean) and clean not in {"test-key", "test-sheet", "mock-sheet"}


def run_dry_run(config: PipelineConfig, sr_no_override: str = "") -> PipelineContext:
    """
    Execute full preview pipeline in dry-run mode without uploading or marking Published.

    Uses real Sheet selection, Gemini script generation, Edge TTS voiceover, and AI scenes
    whenever configured so dry-run video previews match production quality.
    """
    config.dry_run = True
    if sr_no_override:
        config.sr_no_override = sr_no_override

    ctx = PipelineContext(config=config, is_dry_run=True)

    print(f"[dry-run] Starting preview pipeline for SR_NO={sr_no_override or 'auto'}")

    # Stage 1: Topic Selection (read real Sheet row when credentials are available; fallback otherwise)
    topic_row: TopicRow | None = None
    if _is_usable_secret(config.shorts_sheet_id) and _is_usable_secret(config.google_service_account_json):
        try:
            print("[dry-run] Stage 1/7: Topic Selection (Google Sheet read-only preview)")
            selector = TopicSelector(config)
            topic_row = selector.run(sr_no_override=config.sr_no_override, dry_run=False)
        except Exception as exc:
            print(f"[dry-run] Sheet read skipped ({exc}); using DC lore preview topic.")

    if topic_row is None:
        print("[dry-run] Stage 1/7: Topic Selection (DC preview fallback)")
        sr_no = config.sr_no_override or "1"
        topic_row = TopicRow(
            sheet_id="mock-sheet",
            tab_name="Shorts Topics",
            row_number=1,
            sr_no=sr_no,
            topic="DOOMSDAY'S TRUE ORIGIN",
            category="DC Comics Lore & Breakdowns",
            year="1992 // KRYPTON",
            status="Pending",
            mystery="Before killing Superman, Bertron unleashed an infant clone against prehistoric Krypton predators.",
            twist="Every painful rebirth made Doomsday evolve permanent immunity to what killed him.",
            hook="Long before Superman, ancient Krypton created its deadliest nightmare.",
        )
    ctx.topic_row = topic_row
    print(f"[dry-run] Selected: {ctx.topic_row.topic} (SR#{ctx.topic_row.sr_no})")

    # Stage 2: Script Generation (real Gemini when GEMINI_API_KEY is present)
    use_gemini = _is_usable_secret(config.gemini_api_key)
    print(f"[dry-run] Stage 2/7: Script Generation ({'Gemini' if use_gemini else 'fallback'})")
    generator = ScriptGenerator(config)
    ctx.script_data = generator.run(ctx.topic_row, dry_run=not use_gemini)
    print(f"[dry-run] Script: {len(ctx.script_data.lines)} lines, {ctx.script_data.word_count} words, model={ctx.script_data.gemini_model}")

    # Stage 3: Voice Synthesis (always use real Edge TTS unless OFFLINE_SYNTHETIC_AUDIO=true)
    offline_synthetic = os.getenv("OFFLINE_SYNTHETIC_AUDIO", "").strip().lower() in {"1", "true", "yes"}
    print(f"[dry-run] Stage 3/7: Voice Synthesis ({'synthetic-offline' if offline_synthetic else 'edge-tts'})")
    synthesizer = VoiceSynthesizer(config)
    ctx.voice_timings = synthesizer.run(ctx.script_data, dry_run=offline_synthetic)
    print(f"[dry-run] Audio: {ctx.voice_timings.total_duration:.2f}s, {ctx.voice_timings.line_count} lines")

    # Stage 4: Scene Generation (real AI images when key available; allow visual fallback only in dry-run)
    has_ai_images = _is_usable_secret(config.pollinations_api_key) or _is_usable_secret(config.gemini_api_key)
    print(f"[dry-run] Stage 4/7: Scene Generation ({'AI comic-ink preview' if has_ai_images else 'fallback'})")
    scene_gen = SceneGenerator(config)
    ctx.scene_manifest = scene_gen.run(
        ctx.script_data,
        ctx.voice_timings,
        dry_run=not has_ai_images,
        allow_fallback=True,
    )
    print(f"[dry-run] Scenes: {ctx.scene_manifest.shot_count} shots generated")

    # Stage 5: Rendering (always 1080x1920 @ 60 FPS)
    print("[dry-run] Stage 5/7: Video Rendering")
    renderer = Renderer(config)
    ctx.render_output = renderer.run(
        ctx.script_data, ctx.voice_timings, ctx.scene_manifest, dry_run=True
    )
    print(f"[dry-run] Video: {ctx.render_output.video_path} ({ctx.render_output.size_mb:.2f} MB)")

    # Stage 6: Upload (always skipped in dry-run)
    print("[dry-run] Stage 6/7: YouTube Upload (skipped in dry-run)")
    uploader = Uploader(config)
    ctx.upload_result = uploader.run(ctx.script_data, ctx.render_output, dry_run=True)
    print(f"[dry-run] Upload (mock): {ctx.upload_result.video_id}")

    # Stage 7: Publish (always skipped in dry-run)
    print("[dry-run] Stage 7/7: Sheet/Published Update (skipped in dry-run)")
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