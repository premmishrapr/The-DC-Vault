"""
Pydantic models for The Redacted Files pipeline.

Type-safe data contracts between pipeline stages.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator, ConfigDict


VALID_PRESETS = {
    "dossierOpen",
    "warRoomBrief",
    "mapStrike",
    "timelineShift",
    "evidenceSplit",
    "verdictStamp",
}


class TopicRow(BaseModel):
    """Selected row from Google Sheets 'Shorts Topics' tab."""

    model_config = ConfigDict(extra="allow")

    sheet_id: str
    tab_name: str
    row_number: int
    sr_no: str
    topic: str
    category: str = "DC Comics Lore & Breakdowns"
    year: str = "DC Continuity"
    status: str = "Pending"
    mystery: str = ""
    twist: str = ""
    hook: str = ""
    notes: str = ""
    cols: dict[str, int | None] = Field(default_factory=dict)


class ScriptLine(BaseModel):
    """Single narration line with display text and timing hint."""

    model_config = ConfigDict(extra="allow")

    text: str
    display: str = ""
    pause_after: float = Field(default=0.05)

    @model_validator(mode="after")
    def _default_display(self) -> "ScriptLine":
        if not self.display:
            self.display = self.text
        return self

    @field_validator("pause_after", mode="before")
    @classmethod
    def _clamp_pause_after(cls, v: float) -> float:
        try:
            val = float(v)
        except (TypeError, ValueError):
            return 0.05
        return max(0.02, min(0.12, val))


class ScriptShot(BaseModel):
    """Visual shot specification for a script line."""

    model_config = ConfigDict(extra="allow")

    lineIndex: int = Field(ge=0)
    preset: Literal[
        "dossierOpen",
        "warRoomBrief",
        "mapStrike",
        "timelineShift",
        "evidenceSplit",
        "verdictStamp",
    ]
    headline: str = Field(max_length=44)
    visual_prompt: str = ""


class ScriptData(BaseModel):
    """Complete script output from Gemini or fallback generator."""

    model_config = ConfigDict(extra="allow")

    case_id: str
    sr_no: str
    row_number: int
    topic: str
    category: str
    year: str
    coverLineIndex: int = Field(default=0, ge=0)
    youtube_title: str = "Untitled #shorts"
    youtube_description: str = ""
    tags: list[str] = Field(default_factory=list)
    word_count: int = Field(ge=65)
    lines: list[ScriptLine] = Field(min_length=5)
    shots: list[ScriptShot] = Field(default_factory=list)
    episode_style_guide: str = ""
    gemini_model: str | None = None

    @field_validator("youtube_title", mode="before")
    @classmethod
    def _ensure_shorts_tag_and_truncate(cls, v: str) -> str:
        if not v:
            v = "Untitled"
        # Truncate to 100 chars
        if len(v) > 100:
            v = v[:100]
        # Ensure #shorts tag
        if "#shorts" not in v.lower():
            # Add tag if there's room, otherwise replace last chars
            if len(v) + 8 <= 100:
                v = v + " #shorts"
            else:
                v = v[:92] + " #shorts"
        return v


class WordTiming(BaseModel):
    """Word-level timestamp from TTS."""

    model_config = ConfigDict(extra="allow")

    word: str
    start: float = Field(ge=0)
    end: float = Field(ge=0)
    line_index: int | None = None


class VoiceLine(BaseModel):
    """Compiled voice line with word timings."""

    model_config = ConfigDict(extra="allow")

    index: int
    text: str
    spoken: str
    start: float = Field(ge=0)
    end: float = Field(ge=0)
    duration: float = Field(ge=0)
    words: list[WordTiming] = Field(default_factory=list)


class VoiceTimings(BaseModel):
    """Complete voice synthesis output (lines.json)."""

    model_config = ConfigDict(extra="allow")

    voice: str
    rate: str
    pitch: str
    sample_rate: int = 48000
    total_duration: float = Field(ge=15, le=60)
    line_count: int = Field(ge=5)
    lines: list[VoiceLine]
    words: list[WordTiming] = Field(default_factory=list)


class SceneShotManifest(BaseModel):
    """Single generated scene shot entry."""

    model_config = ConfigDict(extra="allow")

    index: int
    file: str
    source: Literal["pollinations", "fallback", "custom"]
    seed: int
    prompt: str


class SceneManifest(BaseModel):
    """Complete scene generation manifest."""

    model_config = ConfigDict(extra="allow")

    case_id: str
    topic: str
    model: str
    shot_count: int = Field(ge=0)
    shots: list[SceneShotManifest]
    out_dir: str


class RenderOutput(BaseModel):
    """Renderer output artifacts."""

    model_config = ConfigDict(extra="allow")

    video_path: str
    thumbnail_path: str
    width: int = 1080
    height: int = 1920
    fps: int = 60
    duration_sec: float
    size_mb: float


class UploadResult(BaseModel):
    """YouTube upload result."""

    model_config = ConfigDict(extra="allow")

    video_id: str
    url: str
    privacy_status: Literal["public", "unlisted", "private"]
    uploaded_at_utc: str
    uploaded_at_ist: str


class PublishedRecord(BaseModel):
    """Entry in published.json log."""

    model_config = ConfigDict(extra="allow")

    sr_no: str
    row_number: int
    topic: str
    video_id: str
    url: str
    privacy_status: Literal["public", "unlisted", "private"]
    published_at_ist: str
    published_at_utc: str
    dry_run: bool = False


class PipelineConfig(BaseModel):
    """Centralized pipeline configuration from environment."""

    model_config = ConfigDict(extra="ignore")

    # API Keys
    gemini_api_key: str = Field(default="")
    shorts_sheet_id: str = Field(default="")
    google_service_account_json: str = Field(default="")
    google_client_id: str = Field(default="")
    google_client_secret: str = Field(default="")
    google_refresh_token: str = Field(default="")
    pollinations_api_key: str = Field(default="")

    # Pipeline Tuning
    max_shorts_per_day: int = Field(default=2, ge=1)
    workers: int = Field(default=4)
    yt_category_id: str = Field(default="27")

    # Gemini Models (comma-separated)
    gemini_models: str = Field(
        default="gemini-2.5-flash,gemini-2.5-flash-lite,gemini-2.0-flash,gemini-2.0-flash-lite"
    )

    # TTS Settings
    tts_voice: str = Field(default="en-US-AndrewNeural")
    tts_rate: str = Field(default="+14%")
    tts_pitch: str = Field(default="-2Hz")

    # Image Generation
    pollinations_image_model: str = Field(default="flux")

    # Runtime
    dry_run: bool = Field(default=False)
    sr_no_override: str = Field(default="")
    privacy_status: Literal["public", "unlisted", "private"] = Field(
        default="public"
    )
    sheet_tab: str = Field(default="Shorts Topics")

    @field_validator("workers", mode="before")
    @classmethod
    def _clamp_workers(cls, v: int) -> int:
        """Clamp workers to 1-4 range."""
        try:
            val = int(v)
        except (TypeError, ValueError):
            return 4
        return max(1, min(4, val))

    @field_validator("max_shorts_per_day", mode="before")
    @classmethod
    def _clamp_max_shorts(cls, v: int) -> int:
        """Clamp max_shorts_per_day to >= 1."""
        try:
            val = int(v)
        except (TypeError, ValueError):
            return 2
        return max(1, val)

    # Paths (relative to repo root)
    root_dir: Path = Path.cwd()
    data_dir: Path = Field(default=Path("data"))
    audio_dir: Path = Field(default=Path("audio"))
    output_dir: Path = Field(default=Path("output"))
    shots_dir: Path = Field(default=Path("cache/episode_shots"))
    plates_cache_dir: Path = Field(default=Path("cache/plates"))
    published_path: Path = Field(default=Path("published.json"))

    @property
    def gemini_model_list(self) -> list[str]:
        return [m.strip() for m in self.gemini_models.split(",") if m.strip()]

    @field_validator("privacy_status", mode="before")
    @classmethod
    def _validate_privacy(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in {"public", "unlisted", "private"}:
            return "public"
        return v


class PipelineContext(BaseModel):
    """Runtime context passed between stages."""

    model_config = ConfigDict(extra="allow", arbitrary_types_allowed=True)

    config: PipelineConfig
    topic_row: TopicRow | None = None
    script_data: ScriptData | None = None
    voice_timings: VoiceTimings | None = None
    scene_manifest: SceneManifest | None = None
    render_output: RenderOutput | None = None
    upload_result: UploadResult | None = None
    published_record: PublishedRecord | None = None
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    started_at: datetime = Field(default_factory=datetime.now)
    is_dry_run: bool = False


# Stage Input/Output Types for Type Hints
TopicSelectorInput = dict  # {config, sr_no_override}
TopicSelectorOutput = TopicRow

ScriptGeneratorInput = TopicRow
ScriptGeneratorOutput = ScriptData

VoiceSynthesizerInput = ScriptData
VoiceSynthesizerOutput = VoiceTimings

SceneGeneratorInput = tuple[ScriptData, VoiceTimings]
SceneGeneratorOutput = SceneManifest

RendererInput = tuple[ScriptData, VoiceTimings, SceneManifest]
RendererOutput = RenderOutput

UploaderInput = tuple[ScriptData, RenderOutput]
UploaderOutput = UploadResult

PublisherInput = tuple[TopicRow, UploadResult]
PublisherOutput = PublishedRecord