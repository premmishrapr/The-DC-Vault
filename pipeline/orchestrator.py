"""
Main orchestrator for The Redacted Files pipeline.

Coordinates all stages with error handling, retries, and logging.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

from pipeline.config import PipelineConfig, load_config, validate_required_secrets, get_env_summary
from pipeline.models import PipelineContext
from pipeline.stages import (
    TopicSelector,
    ScriptGenerator,
    VoiceSynthesizer,
    SceneGenerator,
    Renderer,
    Uploader,
    Publisher,
)
from pipeline.dry_run import run_dry_run


def _redact_log(text: str) -> str:
    """Strip credentials, tokens, or spreadsheet URLs before printing to CI logs."""
    msg = re.sub(r"(spreadsheets/)[A-Za-z0-9_\-]{12,}", r"\1[REDACTED]", text)
    msg = re.sub(r"([?&](?:key|token|api_key|access_token|refresh_token|client_secret)=)[^&\s\"']+", r"\1[REDACTED]", msg, flags=re.IGNORECASE)
    msg = re.sub(r"(Bearer\s+)[^\s\"']+", r"\1[REDACTED]", msg, flags=re.IGNORECASE)
    msg = re.sub(r"\b(?:AIza|sk_|pk_|sk-|ya29\.|1//|GOCSPX-)[0-9A-Za-z_\-\.]{10,}", "[REDACTED]", msg)
    return msg


class OrchestratorError(Exception):
    """Raised when pipeline orchestration fails."""

    pass


def run_pipeline(
    config: PipelineConfig | None = None,
    sr_no_override: str = "",
    dry_run: bool = False,
    root_dir: Path | None = None,
) -> PipelineContext:
    """
    Execute full pipeline end-to-end.

    Args:
        config: PipelineConfig (loads from env if None)
        sr_no_override: Optional Sr. No. to process
        dry_run: If True, run in dry-run mode (no upload/publish)
        root_dir: Repository root directory

    Returns:
        PipelineContext with all stage outputs

    Raises:
        OrchestratorError: If pipeline fails
    """
    if root_dir is None:
        root_dir = Path.cwd()

    if config is None:
        config = load_config(root_dir)

    # Override config from args
    if sr_no_override:
        config.sr_no_override = sr_no_override
    if dry_run:
        config.dry_run = True

    # Validate required secrets
    require_youtube = not config.dry_run
    missing = validate_required_secrets(config, require_youtube=require_youtube)
    if missing:
        raise OrchestratorError(f"Missing required secrets: {', '.join(missing)}")

    # Log configuration summary
    print(f"[orchestrator] Config: {get_env_summary(config)}")

    # Dry-run mode delegates to dry_run module
    if config.dry_run:
        return run_dry_run(config, sr_no_override=config.sr_no_override)

    # Full pipeline execution
    ctx = PipelineContext(config=config, is_dry_run=False)

    print(f"[orchestrator] Starting pipeline for SR_NO={config.sr_no_override or 'auto'}")

    try:
        # Stage 1: Topic Selection
        print("[orchestrator] Stage 1/7: Topic Selection")
        selector = TopicSelector(config)
        ctx.topic_row = selector.run(sr_no_override=config.sr_no_override, dry_run=False)
        print(f"[orchestrator] Selected: {ctx.topic_row.topic} (SR#{ctx.topic_row.sr_no})")

        # Stage 2: Script Generation
        print("[orchestrator] Stage 2/7: Script Generation")
        generator = ScriptGenerator(config)
        ctx.script_data = generator.run(ctx.topic_row, dry_run=False)
        print(f"[orchestrator] Script: {len(ctx.script_data.lines)} lines, {ctx.script_data.word_count} words, model={ctx.script_data.gemini_model}")

        # Stage 3: Voice Synthesis
        print("[orchestrator] Stage 3/7: Voice Synthesis")
        synthesizer = VoiceSynthesizer(config)
        ctx.voice_timings = synthesizer.run(ctx.script_data, dry_run=False)
        print(f"[orchestrator] Audio: {ctx.voice_timings.total_duration:.2f}s, {ctx.voice_timings.line_count} lines")

        # Stage 4: Scene Generation
        print("[orchestrator] Stage 4/7: Scene Generation")
        scene_gen = SceneGenerator(config)
        ctx.scene_manifest = scene_gen.run(ctx.script_data, ctx.voice_timings, dry_run=False)
        print(f"[orchestrator] Scenes: {ctx.scene_manifest.shot_count} shots generated")

        # Stage 5: Rendering
        print("[orchestrator] Stage 5/7: Video Rendering")
        renderer = Renderer(config)
        ctx.render_output = renderer.run(
            ctx.script_data, ctx.voice_timings, ctx.scene_manifest, dry_run=False
        )
        print(f"[orchestrator] Video: {ctx.render_output.video_path} ({ctx.render_output.size_mb:.2f} MB)")

        # Stage 6: Upload
        print("[orchestrator] Stage 6/7: YouTube Upload")
        uploader = Uploader(config)
        ctx.upload_result = uploader.run(ctx.script_data, ctx.render_output, dry_run=False)
        print(f"[orchestrator] Uploaded: {ctx.upload_result.url}")

        # Stage 7: Publish
        print("[orchestrator] Stage 7/7: Sheet & Published.json Update")
        publisher = Publisher(config)
        ctx.published_record = publisher.run(ctx.topic_row, ctx.upload_result, dry_run=False)
        print(f"[orchestrator] Published: {ctx.published_record.url}")

        print("[orchestrator] Pipeline completed successfully!")
        return ctx

    except Exception as e:
        # Log error context
        if ctx.topic_row:
            print(f"[orchestrator] Failed at topic: {ctx.topic_row.topic}", file=sys.stderr)
        raise OrchestratorError(f"Pipeline failed: {_redact_log(str(e))}") from e


def run_pipeline_dry_run(
    config: PipelineConfig | None = None,
    sr_no_override: str = "",
    root_dir: Path | None = None,
) -> PipelineContext:
    """
    Execute pipeline in dry-run mode.

    Args:
        config: PipelineConfig (loads from env if None)
        sr_no_override: Optional Sr. No. to process
        root_dir: Repository root directory

    Returns:
        PipelineContext with all stage outputs (mock upload/publish)
    """
    if root_dir is None:
        root_dir = Path.cwd()

    if config is None:
        config = load_config(root_dir)

    if sr_no_override:
        config.sr_no_override = sr_no_override
    config.dry_run = True

    return run_dry_run(config, sr_no_override=config.sr_no_override)


def main() -> int:
    """
    CLI entry point for pipeline execution.

    Environment variables:
        DRY_RUN=true|false     - Dry run mode
        SR_NO=xxx              - Sr. No. override
        PRIVACY_STATUS=public|unlisted|private
    """
    import argparse

    parser = argparse.ArgumentParser(description="The DC Vault Pipeline Orchestrator")
    parser.add_argument("--dry-run", action="store_true", help="Dry run mode (no upload/publish)")
    parser.add_argument("--sr-no", default="", help="Sr. No. override")
    parser.add_argument("--privacy", choices=["public", "unlisted", "private"], default=None)
    parser.add_argument("--config-root", default=".", help="Config root directory")
    args = parser.parse_args()

    try:
        config = load_config(Path(args.config_root))

        # Apply CLI overrides
        if args.dry_run:
            config.dry_run = True
        if args.sr_no:
            config.sr_no_override = args.sr_no
        if args.privacy is not None:
            config.privacy_status = args.privacy

        ctx = run_pipeline(config=config, root_dir=Path(args.config_root))
        return 0
    except Exception as e:
        print(f"[orchestrator] Fatal: {_redact_log(str(e))}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())