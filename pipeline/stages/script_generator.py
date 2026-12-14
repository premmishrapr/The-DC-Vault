"""
Script Generator Stage — Generates narration script via Gemini with deterministic fallback.

Extracted from orchestrate.py:315-602
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from typing import Any

from google import genai
from google.genai import types as genai_types

from pipeline.config import PipelineConfig
from pipeline.models import TopicRow, ScriptData, ScriptLine, ScriptShot, VALID_PRESETS


DEFAULT_GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
    "gemini-3-flash-preview",
    "gemini-3.1-flash-lite-preview",
]

SAFE_COMIC_STYLE = (
    "original graphic-novel comic-ink illustration, bold hand-inked linework, "
    "dramatic chiaroscuro lighting, subtle halftone shading, vertical 9:16 composition"
)
SAFE_COMIC_FORBIDDEN = (
    "no movie stills, no raw comic page scans, no copyrighted logos, "
    "no text, no watermarks, no speech bubbles, no borders"
)
DEFAULT_DC_TAGS = [
    "the dc vault",
    "dc comics",
    "dc lore",
    "comic breakdown",
    "power scaling",
    "shorts",
]


def _ensure_safe_comic_prompt(raw_prompt: str, fallback_scene: str) -> str:
    """Enforce graphic-novel / comic-ink style and explicit negative rules on every visual_prompt."""
    base = re.sub(r"\s+", " ", (raw_prompt or "").strip()) or fallback_scene.strip()
    lower = base.lower()
    parts = [base]

    if "graphic-novel" not in lower and "graphic novel" not in lower and "comic-ink" not in lower and "comic ink" not in lower:
        parts.append(SAFE_COMIC_STYLE)

    required_bans = (
        "no movie stills",
        "no raw comic page scans",
        "no copyrighted logos",
        "no text",
        "no watermarks",
    )
    missing_bans = [ban for ban in required_bans if ban not in lower]
    if missing_bans:
        parts.append(", ".join(missing_bans))

    return ", ".join(parts)


class ScriptGeneratorError(Exception):
    """Raised when script generation fails."""

    pass


def build_gemini_prompt(row_info: TopicRow) -> str:
    """Build the Gemini prompt for DC Comics lore, origins, arcs, and power-scaling breakdowns."""
    return f"""You are the lead DC Comics lore writer and visual director for "The DC Vault" (DC Comics Lore & Breakdowns), a high-retention 9:16 YouTube Shorts channel analyzing DC character origins, iconic comic arcs, continuity shifts, and power-scaling breakdowns without copying movie frames or raw comic scans.

DC Case / Topic: {row_info.topic}
DC Continuity / Era / Sector: {row_info.category}
Publication Year / Era: {row_info.year}
Hook / Breakdown Angle: {row_info.hook or "Lead with the sharpest origin twist, comic arc turning point, or power-scaling anomaly."}
Core Comic Lore / Arc Facts: {row_info.mystery or "Key DC comic issues, origin events, artifacts, and power-scaling context."}
Verified Canon Twist / Outcome: {row_info.twist or row_info.notes or "What DC canon, key feats, or continuity updates revealed."}

Write a tight, fast-paced Zack D. Films style narration script targeting ~24 to 30 seconds when spoken briskly (~75 to 92 words split across 8 to 10 punchy short cuts, 6-10 words per line). You MUST write at least 6 lines and at least 70 words so visual scenes cut every 2 to 3 seconds.

CRITICAL DETAILING RULES:
- Every single line MUST carry concrete DC Comics lore facts (comic arcs, continuity eras like Crisis/Flashpoint/Rebirth, characters, locations like Gotham/Metropolis/Themyscira/Oa/Apokolips, artifacts, power feats, or tactical weaknesses).
- Write continuous, natural storytelling across quick visual cuts (each sentence split cleanly into 1-2 short cuts so pictures change fast while narration flows seamlessly).
- STRICTLY BAN vague filler lines like "nobody expected what happened next", "the biggest question still remains", or generic cliches.
- Line 0 MUST be a specific, high-curiosity hook anchored in a real DC origin detail, arc twist, or power-scaling feat.
- Line 1 MUST ground the exact DC continuity era, publication year, and Universe setting.
- Middle lines MUST break down specific comic-arc turning points, artifacts, feats, or power-scaling comparisons.
- Final line MUST land the canonical DC lore payoff, power-tier verdict, or continuity consequence and loop smoothly back toward Line 0.
- For EVERY shot, write a detailed `visual_prompt` describing a distinct scene matching that exact line in dark DC graphic-novel / comic-ink style (dramatic chiaroscuro, rain, crimson-gold lightning rim light, bold black ink cross-hatching, subject pose, camera angle) and explicitly state: no movie stills, no raw comic page scans, no copyrighted logos, no text, no watermarks.

Return ONLY valid JSON matching this schema:
{{
  "case_id": "TRF-XXX",
  "topic": "{row_info.topic}",
  "category": "{row_info.category}",
  "year": "{row_info.year}",
  "coverLineIndex": 0,
  "youtube_title": "Specific high-retention DC lore title under 85 chars with #shorts",
  "youtube_description": "Fact-rich 2-sentence DC breakdown of {row_info.topic} ({row_info.year}) + #shorts #dccomics #dclore #comicbreakdown",
  "tags": ["the dc vault", "dc comics", "dc lore", "comic breakdown", "power scaling", "shorts"],
  "lines": [
    {{
      "text": "Specific DC lore line here.",
      "display": "Specific DC lore caption here.",
      "pause_after": 0.05
    }}
  ],
  "shots": [
    {{
      "lineIndex": 0,
      "preset": "mapStrike",
      "headline": "SHORT LORE HEADLINE",
      "visual_prompt": "Original graphic-novel comic-ink illustration of [scene matching line 0], bold ink linework, chiaroscuro, no movie stills, no raw comic page scans, no copyrighted logos, no text, no watermarks"
    }}
  ]
}}"""


def _trim_words(text: str, max_chars: int, max_words: int = 16) -> str:
    """Trim text cleanly on word boundaries without mid-word or awkward splits."""
    clean = re.sub(r"\s+", " ", (text or "").strip())
    words = clean.split()
    if len(words) > max_words:
        clean = " ".join(words[:max_words]).rstrip(" ,;:-")
    if len(clean) <= max_chars:
        return clean
    clipped = clean[:max_chars].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return clipped or clean[:max_chars].strip()


def build_fallback_script(row_info: TopicRow) -> ScriptData:
    """Deterministic ~27s DC Comics lore & power-scaling script with comic-ink visual prompts."""
    topic = row_info.topic
    category = row_info.category or "DC Comics Lore & Breakdowns"
    year = row_info.year or "DC Continuity"
    mystery = _trim_words(
        row_info.mystery
        or f"Hidden pages from {topic} around {year} revealed a dark escalation nobody saw coming.",
        130,
        max_words=16,
    ).rstrip(".")
    twist = _trim_words(
        row_info.twist
        or f"Every battle made {topic} reshape the highest tier of DC power scaling.",
        130,
        max_words=15,
    ).rstrip(".")
    hook = _trim_words(
        row_info.hook
        or f"The terrifying secret behind {topic} changed DC Comics lore forever.",
        130,
        max_words=15,
    ).rstrip(".")

    raw_lines = [
        f"{hook}, uncovering a threat buried in DC Comics lore.",
        f"Inside {category} around {year}, {topic} pushed Earth's champions to the edge.",
        f"{mystery}, leaving zero margin for survival.",
        f"Everything shifted forever: {twist}.",
        f"That is why {topic} still defines DC continuity and upper-tier power scaling today.",
    ]
    min_words_per_line = 13
    pad_tokens = ["across", "modern", "dc", "comics", "continuity"]
    padded_lines = []
    for ln in raw_lines:
        words = ln.split()
        if len(words) < min_words_per_line:
            extra = min_words_per_line - len(words)
            ln = f"{ln.rstrip('.')} {' '.join(pad_tokens[:extra])}."
        padded_lines.append(ln)
    raw_lines = padded_lines

    presets = ["mapStrike", "dossierOpen", "evidenceSplit", "timelineShift", "verdictStamp"]
    scene_angles = [
        f"Dramatic wide graphic-novel comic-ink illustration of a shadowed gothic skyline and red lightning storm evoking {topic}, bold hand-inked shadows",
        f"Moody comic-ink underground bunker chamber with tactical holograms and shadowed figures linked to {topic} ({year}), dramatic overhead rim lighting",
        f"Dynamic low-angle graphic-novel comic-ink action scene showing raw cosmic energy erupting from {_trim_words(mystery, 52, 9)}, chiaroscuro ink hatching",
        f"Split-lighting comic-ink warrior silhouette confronting a towering armored menace representing {_trim_words(twist, 52, 9)}, high-contrast ink shadows",
        f"Atmospheric wide graphic-novel comic-ink storm vista over an obsidian citadel and burning sky honoring {topic} ({year})",
    ]
    lines_out = [{"text": ln, "display": ln, "pause_after": 0.04} for ln in raw_lines]
    shots_out = [
        {
            "lineIndex": i,
            "preset": presets[i % len(presets)],
            "headline": _trim_words(raw_lines[i], 42, 7).upper(),
            "visual_prompt": _ensure_safe_comic_prompt(scene_angles[i % len(scene_angles)], scene_angles[0]),
        }
        for i in range(len(raw_lines))
    ]
    parsed = {
        "case_id": f"TRF-{str(row_info.sr_no).zfill(3)}",
        "topic": topic,
        "category": category,
        "year": year,
        "coverLineIndex": 0,
        "youtube_title": f"{topic[:68]} ({year}) #shorts",
        "youtube_description": f"{topic} ({year}) in {category}. {twist} #shorts #dccomics #dclore #comicbreakdown",
        "tags": list(DEFAULT_DC_TAGS),
        "lines": lines_out,
        "shots": shots_out,
    }
    return validate_and_normalize_script(parsed, row_info)


def validate_and_normalize_script(parsed: dict[str, Any], row_info: TopicRow) -> ScriptData:
    """Validate and normalize script from Gemini or fallback."""
    if not isinstance(parsed, dict):
        raise ValueError("Script JSON is not a JSON object.")

    raw_lines = parsed.get("lines")
    if not isinstance(raw_lines, list) or not raw_lines:
        raise ValueError("Script JSON missing non-empty 'lines' array.")

    norm_lines: list[ScriptLine] = []
    total_words = 0
    for item in raw_lines[:12]:
        if isinstance(item, str):
            txt = item.strip()
            disp = txt
            pause = 0.05
        elif isinstance(item, dict):
            txt = str(item.get("text") or item.get("display") or "").strip()
            disp = str(item.get("display") or txt).strip()
            pause = item.get("pause_after", 0.05)
            try:
                pause = max(0.02, min(0.12, float(pause)))
            except (TypeError, ValueError):
                pause = 0.05
        else:
            continue
        if not txt:
            continue
        words = txt.split()
        if len(words) > 26:
            txt = " ".join(words[:26])
            disp = txt
        total_words += len(txt.split())
        norm_lines.append(ScriptLine(text=txt, display=disp or txt, pause_after=pause))

    if len(norm_lines) < 5 or total_words < 65:
        raise ValueError(f"Script too short for 25-30s arc ({len(norm_lines)} lines, {total_words} words).")

    raw_shots = parsed.get("shots")
    shots_by_idx: dict[int, dict[str, Any]] = {}
    if isinstance(raw_shots, list):
        for pos, s in enumerate(raw_shots):
            if not isinstance(s, dict):
                continue
            try:
                l_idx = int(s.get("lineIndex", pos))
            except (TypeError, ValueError):
                l_idx = pos
            shots_by_idx[l_idx] = s

    default_presets = ["mapStrike", "dossierOpen", "evidenceSplit", "timelineShift", "warRoomBrief", "verdictStamp"]
    norm_shots: list[ScriptShot] = []
    prev_preset = ""
    topic_val = str(parsed.get("topic") or row_info.topic).strip()
    cat_val = str(parsed.get("category") or row_info.category).strip()

    for i, line_obj in enumerate(norm_lines):
        s = shots_by_idx.get(i) or {}
        preset = str(s.get("preset") or "").strip()
        if preset not in VALID_PRESETS or preset == prev_preset:
            cand = (
                "verdictStamp"
                if i == len(norm_lines) - 1 and prev_preset != "verdictStamp"
                else default_presets[i % len(default_presets)]
            )
            if cand == prev_preset:
                cand = next((p for p in default_presets if p != prev_preset), "dossierOpen")
            preset = cand
        prev_preset = preset

        headline = _trim_words(str(s.get("headline") or line_obj.display), 44, 7).upper()
        fallback_scene = (
            f"Original graphic-novel comic-ink scene for {topic_val} ({cat_val}) illustrating: {line_obj.text}"
        )
        v_prompt = _ensure_safe_comic_prompt(str(s.get("visual_prompt") or ""), fallback_scene)
        norm_shots.append(ScriptShot(lineIndex=i, preset=preset, headline=headline, visual_prompt=v_prompt))

    topic = topic_val
    category = cat_val
    year = str(parsed.get("year") or row_info.year).strip()
    case_id = str(parsed.get("case_id") or f"TRF-{str(row_info.sr_no).zfill(3)}").strip()

    yt_title = str(parsed.get("youtube_title") or f"{topic} — {year} #shorts").strip()
    if "#shorts" not in yt_title.lower():
        yt_title = f"{yt_title[:90]} #shorts".strip()
    yt_title = yt_title[:100]

    yt_desc = str(
        parsed.get("youtube_description")
        or f"{topic} ({year}). DC Comics lore breakdown from The DC Vault. #shorts #dccomics #dclore #comicbreakdown"
    ).strip()

    tags = parsed.get("tags")
    if not isinstance(tags, list) or not tags:
        tags = list(DEFAULT_DC_TAGS)
    clean_tags = [str(t).strip()[:30] for t in tags if str(t).strip()][:15]

    cover_idx = parsed.get("coverLineIndex", 0)
    try:
        cover_idx = max(0, min(len(norm_lines) - 1, int(cover_idx)))
    except (TypeError, ValueError):
        cover_idx = 0

    return ScriptData(
        case_id=case_id,
        sr_no=row_info.sr_no,
        row_number=row_info.row_number,
        topic=topic,
        category=category,
        year=year,
        coverLineIndex=cover_idx,
        youtube_title=yt_title,
        youtube_description=yt_desc,
        tags=clean_tags,
        word_count=total_words,
        lines=norm_lines,
        shots=norm_shots,
    )


def generate_script_with_gemini(row_info: TopicRow, config: PipelineConfig, dry_run: bool = False) -> ScriptData:
    """Generate script using Gemini API with model fallback."""
    # In dry-run mode, use fallback directly
    if dry_run or not config.gemini_api_key:
        print("[gemini] Dry-run or no API key; using deterministic fallback script.")
        fb = build_fallback_script(row_info)
        fb.gemini_model = "fallback-deterministic"
        return fb

    api_key = config.gemini_api_key.strip()
    models = config.gemini_model_list or DEFAULT_GEMINI_MODELS

    client = genai.Client(api_key=api_key)
    prompt = build_gemini_prompt(row_info)

    errors: list[str] = []
    for model_name in models:
        for attempt in range(1, 3):
            try:
                print(f"[gemini] Generating script with {model_name} (attempt {attempt})...")
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=genai_types.GenerateContentConfig(
                        temperature=0.5,
                        response_mime_type="application/json",
                    ),
                )
                raw_text = (response.text or "").strip()
                if raw_text.startswith("```"):
                    raw_text = re.sub(
                        r"^```(?:json)?\s*|\s*```$", "", raw_text, flags=re.DOTALL
                    ).strip()
                parsed = json.loads(raw_text)
                validated = validate_and_normalize_script(parsed, row_info)
                validated.gemini_model = model_name
                print(
                    f"[gemini] Validated ({len(validated.lines)} lines, "
                    f"{validated.word_count} words, model={model_name})"
                )
                return validated
            except Exception as exc:
                err_str = str(exc)
                err_msg = f"{model_name} attempt {attempt}: {err_str}"
                errors.append(err_msg)
                print(f"[gemini] Warning: {err_msg}", file=sys.stderr)
                lower_err = err_str.lower()
                if "404" in err_str or "not_found" in lower_err or "not found" in lower_err:
                    break
                if any(tok in lower_err for tok in ("503", "unavailable", "overloaded", "429", "resource_exhausted")):
                    if attempt == 1:
                        time.sleep(1.5)
                        continue
                    break
                time.sleep(1.5 * attempt)

    print("[gemini] All Gemini models unavailable; using deterministic fallback script.", file=sys.stderr)
    fb = build_fallback_script(row_info)
    fb.gemini_model = "fallback-deterministic"
    return fb


class ScriptGenerator:
    """
    Stage: Generate narration script from topic row.

    Input: TopicRow
    Output: ScriptData
    """

    def __init__(self, config: PipelineConfig):
        self.config = config

    def validate_input(self, topic_row: TopicRow) -> tuple[bool, str | None]:
        """Validate topic row has required fields."""
        if not topic_row.topic:
            return False, "TopicRow missing topic"
        if not topic_row.sr_no:
            return False, "TopicRow missing sr_no"
        return True, None

    def run(self, topic_row: TopicRow, dry_run: bool = False) -> ScriptData:
        """
        Generate script via Gemini or fallback.

        Args:
            topic_row: Selected topic from sheets
            dry_run: If True, use fallback script (no API calls)

        Returns:
            Validated ScriptData

        Raises:
            ScriptGeneratorError: If generation fails completely
        """
        ok, err = self.validate_input(topic_row)
        if not ok:
            raise ScriptGeneratorError(f"Invalid input: {err}")

        return generate_script_with_gemini(topic_row, self.config, dry_run=dry_run)


# CLI entry point for standalone testing
def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Script Generator Stage CLI")
    parser.add_argument("--topic", required=True, help="Topic name")
    parser.add_argument("--sr-no", required=True, help="Sr. No.")
    parser.add_argument("--category", default="DC Comics Lore & Breakdowns")
    parser.add_argument("--year", default="Classified Archive")
    parser.add_argument("--mystery", default="")
    parser.add_argument("--twist", default="")
    parser.add_argument("--hook", default="")
    parser.add_argument("--config-root", default=".", help="Config root directory")
    args = parser.parse_args()

    try:
        config = load_config(Path(args.config_root))
        row = TopicRow(
            sheet_id=config.shorts_sheet_id,
            tab_name=config.sheet_tab,
            row_number=1,
            sr_no=args.sr_no,
            topic=args.topic,
            category=args.category,
            year=args.year,
            mystery=args.mystery,
            twist=args.twist,
            hook=args.hook,
        )
        generator = ScriptGenerator(config)
        script = generator.run(row)
        print(script.model_dump_json(indent=2))
        return 0
    except Exception as e:
        print(f"[error] {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    from pipeline.config import load_config
    from pathlib import Path
    sys.exit(main())