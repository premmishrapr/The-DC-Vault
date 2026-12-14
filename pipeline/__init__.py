"""
The Redacted Files — Modular YouTube Shorts Pipeline

Core pipeline package for investigative/declassified file breakdown videos.
"""

from pipeline.config import PipelineConfig, load_config
from pipeline.models import (
    TopicRow,
    ScriptData,
    VoiceTimings,
    SceneManifest,
    RenderOutput,
    UploadResult,
    PublishedRecord,
    PipelineContext,
)
from pipeline.orchestrator import run_pipeline, run_pipeline_dry_run

__all__ = [
    # Config
    "PipelineConfig",
    "load_config",
    # Models
    "TopicRow",
    "ScriptData",
    "VoiceTimings",
    "SceneManifest",
    "RenderOutput",
    "UploadResult",
    "PublishedRecord",
    "PipelineContext",
    # Orchestrator
    "run_pipeline",
    "run_pipeline_dry_run",
]

__version__ = "1.0.0"