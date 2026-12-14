"""
Configuration loader for The Redacted Files pipeline.

Centralized environment validation with pydantic.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from pipeline.models import PipelineConfig

# Locked vertical Shorts output geometry & frame rate
OUTPUT_WIDTH = 1080
OUTPUT_HEIGHT = 1920
OUTPUT_FPS = 60


def _get_env(key: str, default: str = "") -> str:
    """Get environment variable with optional default."""
    return os.getenv(key, default)


def _get_env_int(key: str, default: int) -> int:
    """Get environment variable as int with optional default."""
    val = os.getenv(key)
    if val is None:
        return default
    try:
        return int(val)
    except ValueError:
        return default


def _get_env_bool(key: str, default: bool = False) -> bool:
    """Get environment variable as bool with optional default."""
    val = os.getenv(key)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def load_config(root_dir: Path | None = None, overrides: dict[str, Any] | None = None) -> PipelineConfig:
    """
    Load and validate pipeline configuration.

    Args:
        root_dir: Repository root directory (defaults to CWD)
        overrides: Optional dict of config values to override (e.g., for testing).
                   Keys should be PipelineConfig field names (snake_case).

    Returns:
        Validated PipelineConfig instance
    """
    if root_dir is None:
        root_dir = Path.cwd()

    # Base values from environment
    gemini_api_key = _get_env("GEMINI_API_KEY")
    shorts_sheet_id = _get_env("SHORTS_SHEET_ID")
    google_service_account_json = _get_env("GOOGLE_SERVICE_ACCOUNT_JSON")
    google_client_id = _get_env("GOOGLE_CLIENT_ID")
    google_client_secret = _get_env("GOOGLE_CLIENT_SECRET")
    google_refresh_token = _get_env("GOOGLE_REFRESH_TOKEN")
    pollinations_api_key = _get_env("POLLINATIONS_API_KEY")
    max_shorts_per_day = _get_env_int("MAX_SHORTS_PER_DAY", 2)
    workers = _get_env_int("WORKERS", 4)
    yt_category_id = _get_env("YT_CATEGORY_ID", "27")
    gemini_models = _get_env("GEMINI_MODELS", "gemini-2.5-flash,gemini-2.5-flash-lite,gemini-2.0-flash,gemini-2.0-flash-lite")
    tts_voice = _get_env("TTS_VOICE", "en-US-AndrewNeural")
    tts_rate = _get_env("TTS_RATE", "+14%")
    tts_pitch = _get_env("TTS_PITCH", "-2Hz")
    pollinations_image_model = _get_env("POLLINATIONS_IMAGE_MODEL", "flux")
    dry_run = _get_env_bool("DRY_RUN", False)
    sr_no_override = _get_env("SR_NO", "")
    privacy_status = _get_env("PRIVACY_STATUS", "public")
    sheet_tab = _get_env("SHORTS_SHEET_TAB", "Shorts Topics")

    # Apply overrides if provided
    if overrides:
        for key, value in overrides.items():
            if key == "gemini_api_key":
                gemini_api_key = value
            elif key == "shorts_sheet_id":
                shorts_sheet_id = value
            elif key == "google_service_account_json":
                google_service_account_json = value
            elif key == "google_client_id":
                google_client_id = value
            elif key == "google_client_secret":
                google_client_secret = value
            elif key == "google_refresh_token":
                google_refresh_token = value
            elif key == "pollinations_api_key":
                pollinations_api_key = value
            elif key == "max_shorts_per_day":
                max_shorts_per_day = value
            elif key == "workers":
                workers = value
            elif key == "yt_category_id":
                yt_category_id = value
            elif key == "gemini_models":
                gemini_models = value
            elif key == "tts_voice":
                tts_voice = value
            elif key == "tts_rate":
                tts_rate = value
            elif key == "tts_pitch":
                tts_pitch = value
            elif key == "pollinations_image_model":
                pollinations_image_model = value
            elif key == "dry_run":
                dry_run = value
            elif key == "sr_no_override":
                sr_no_override = value
            elif key == "privacy_status":
                privacy_status = value
            elif key == "sheet_tab":
                sheet_tab = value
            elif key == "root_dir":
                root_dir = Path(value)
            elif key == "output_fps" and int(value) != OUTPUT_FPS:
                raise ValueError(f"output_fps is locked to {OUTPUT_FPS} fps (got {value})")
            elif key == "output_width" and int(value) != OUTPUT_WIDTH:
                raise ValueError(f"output_width is locked to {OUTPUT_WIDTH}px (got {value})")
            elif key == "output_height" and int(value) != OUTPUT_HEIGHT:
                raise ValueError(f"output_height is locked to {OUTPUT_HEIGHT}px (got {value})")

    # Keep environment output frame rate / dimensions locked to 1080x1920 @ 60 fps
    env_fps = _get_env_int("OUTPUT_FPS", OUTPUT_FPS)
    if env_fps != OUTPUT_FPS:
        raise ValueError(f"OUTPUT_FPS is locked to {OUTPUT_FPS} fps (got {env_fps})")

    # Resolve paths relative to root_dir
    root_path = root_dir.resolve()
    data_dir = root_path / "data"
    audio_dir = root_path / "audio"
    output_dir = root_path / "output"
    shots_dir = root_path / "cache" / "episode_shots"
    plates_cache_dir = root_path / "cache" / "plates"
    published_path = root_path / "published.json"

    # Build PipelineConfig (validators will run here)
    config = PipelineConfig(
        gemini_api_key=gemini_api_key,
        shorts_sheet_id=shorts_sheet_id,
        google_service_account_json=google_service_account_json,
        google_client_id=google_client_id,
        google_client_secret=google_client_secret,
        google_refresh_token=google_refresh_token,
        pollinations_api_key=pollinations_api_key,
        max_shorts_per_day=max_shorts_per_day,
        workers=workers,
        yt_category_id=yt_category_id,
        gemini_models=gemini_models,
        tts_voice=tts_voice,
        tts_rate=tts_rate,
        tts_pitch=tts_pitch,
        pollinations_image_model=pollinations_image_model,
        dry_run=dry_run,
        sr_no_override=sr_no_override,
        privacy_status=privacy_status,
        sheet_tab=sheet_tab,
        root_dir=root_path,
        data_dir=data_dir,
        audio_dir=audio_dir,
        output_dir=output_dir,
        shots_dir=shots_dir,
        plates_cache_dir=plates_cache_dir,
        published_path=published_path,
    )

    return config


def validate_required_secrets(config: PipelineConfig, require_youtube: bool = True) -> list[str]:
    """
    Validate that required secrets are present.

    Args:
        config: PipelineConfig to validate
        require_youtube: Whether YouTube credentials are required (False for dry-run)

    Returns:
        List of missing secret names (empty if all present)
    """
    missing = []

    # In dry-run mode, we can use fallback/mock for these
    if not config.dry_run:
        if not config.gemini_api_key:
            missing.append("GEMINI_API_KEY")
        if not config.shorts_sheet_id:
            missing.append("SHORTS_SHEET_ID")
        if not config.google_service_account_json:
            missing.append("GOOGLE_SERVICE_ACCOUNT_JSON")

    if require_youtube and not config.dry_run:
        if not config.google_client_id:
            missing.append("GOOGLE_CLIENT_ID")
        if not config.google_client_secret:
            missing.append("GOOGLE_CLIENT_SECRET")
        if not config.google_refresh_token:
            missing.append("GOOGLE_REFRESH_TOKEN")

    return missing


def get_env_summary(config: PipelineConfig) -> dict[str, Any]:
    """Get a safe summary of config for logging (secrets redacted)."""
    return {
        "dry_run": config.dry_run,
        "privacy_status": config.privacy_status,
        "max_shorts_per_day": config.max_shorts_per_day,
        "workers": config.workers,
        "output_width": OUTPUT_WIDTH,
        "output_height": OUTPUT_HEIGHT,
        "output_fps": OUTPUT_FPS,
        "sr_no_override": config.sr_no_override or "NONE",
        "sheet_tab": config.sheet_tab,
        "gemini_models": config.gemini_model_list,
        "tts_voice": config.tts_voice,
        "pollinations_model": config.pollinations_image_model,
        "has_gemini_key": bool(config.gemini_api_key),
        "has_sheet_id": bool(config.shorts_sheet_id),
        "has_service_account": bool(config.google_service_account_json),
        "has_youtube_creds": all(
            [config.google_client_id, config.google_client_secret, config.google_refresh_token]
        ),
        "has_pollinations_key": bool(config.pollinations_api_key),
    }