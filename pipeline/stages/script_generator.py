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
    "dark DC graphic-novel comic-ink illustration, cohesive desaturated charcoal-slate and fiery crimson-amber palette, "
    "bold hand-inked cross-hatching, dramatic chiaroscuro lighting, vertical 9:16 composition, "
    "main subject centered in middle frame with generous headroom"
)
SAFE_COMIC_FORBIDDEN = (
    "no movie stills, no raw comic page scans, no copyrighted logos, "
    "no text, no watermarks, no speech bubbles, no borders, no cropped heads"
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
    """Build the Gemini film-director prompt with literal 1:1 spoken-to-visual shot direction."""
    return f"""You are the lead DC Comics lore writer and visual film director for "The DC Vault" (DC Comics Lore & Breakdowns), crafting crisp, Zack D. Films-paced 9:16 YouTube Shorts with strict 1-to-1 alignment between EVERY spoken beat and what appears on screen.

DC Case / Topic: {row_info.topic}
DC Continuity / Era / Sector: {row_info.category}
Publication Year / Era: {row_info.year}
Hook / Breakdown Angle: {row_info.hook or "Lead with the sharpest origin twist, comic arc turning point, or power-scaling anomaly."}
Core Comic Lore / Arc Facts: {row_info.mystery or "Key DC comic issues, origin events, artifacts, and power-scaling context."}
Verified Canon Twist / Outcome: {row_info.twist or row_info.notes or "What DC canon, key feats, or continuity updates revealed."}

STORYBOARD & RETENTION RULES (CRITICAL FOR 75%+ STAYED-TO-WATCH & 95%+ RETENTION):
- Write 7 to 9 ultra-crisp, high-impact spoken lines totaling STRICTLY 55 to 70 words (~22 to 28 seconds total runtime — NEVER stretch to 34 seconds).
- BRUTAL 0-2 SECOND HOOK (Line 0): Line 0 MUST be a 10 to 12 word shock statement or curiosity gap that drops the viewer straight into the extreme conflict. Zero slow intros, zero "In this video", zero "Once upon a time", zero background setup!
- Keep EVERY line to ONE single visual action (6 to 10 words per line, ~2.5 to 3.4s per shot) so the viewer gets an immediate picture cut on every beat.
- Strictly ban vague filler lines ("nobody expected what happened next", etc.).
- STRICTLY FORBID any outro, wrap-up, summary, or "subscribe/follow for more" CTA. End abruptly on the final twist/climax OR write the final line so it loops seamlessly back into Line 0.
- LOCK `youtube_title` to proven high-CTR curiosity formats ONLY: `"How [Iconic Character] [Extreme Action]... #shorts"` or `"Why [Iconic Character] [Shocking Fact]... #shorts"` (under 85 chars).

VISUAL CONTINUITY & CAMERA DIRECTION RULES:
1. First define `episode_style_guide`: a concise 1-sentence art & character bible locking consistent character designs (e.g. exact costume/silhouette/features across shots) and a unified desaturated dark DC comic palette (deep obsidian/slate shadows, atmospheric rain/ash, fiery amber & crimson rim lighting — NO neon magenta skies or random color shifts between shots).
2. For EVERY shot `shots[i]`, write `visual_prompt` matching `lines[i].text` LITERALLY:
   - Specify exact camera shot type (`wide establishing shot`, `medium two-shot`, `over-the-shoulder shot`, `low-angle heroic medium shot`, `tight action close-up`).
   - Show the exact characters, props, and action named in `lines[i].text` (e.g. if Bertron leaves an infant outside, show the cloaked scientist by the bunker hatch AND the baby pod on scorched alien stone — NEVER just a wizard's face or empty green orbs; if alien beasts attack, specify horned alien beasts, NEVER Earth T-Rex dinosaurs; never render disconnected skulls or headless bodies).
   - Explicitly specify: `subject and head framed cleanly inside center 20%-70% safe zone with generous headroom`.
   - End with: `no movie stills, no raw comic page scans, no copyrighted logos, no text, no watermarks, no speech bubbles, no borders`.
3. Write concise 2–3 word uppercase `headline` labels per shot (e.g. `"KRYPTON WASTELAND"`, `"BERTRON'S CLONING LAB"`, `"ADAPTIVE IMMUNITY"`, `"DEATH OF SUPERMAN"`) for on-screen chapter context.
4. Pick matching `preset` per shot (`mapStrike`, `dossierOpen`, `evidenceSplit`, `timelineShift`, `warRoomBrief`, `verdictStamp`) without repeating the same preset twice in a row.

Return ONLY valid JSON matching this schema:
{{
  "case_id": "TRF-XXX",
  "topic": "{row_info.topic}",
  "category": "{row_info.category}",
  "year": "{row_info.year}",
  "coverLineIndex": 0,
  "episode_style_guide": "Unified dark DC graphic-novel palette and fixed character designs across all panels...",
  "youtube_title": "How [Iconic Character] [Extreme Action]... #shorts OR Why [Iconic Character] [Shocking Fact]... #shorts",
  "youtube_description": "Fact-rich 2-sentence DC breakdown of {row_info.topic} ({row_info.year}) + #shorts #dccomics #dclore #comicbreakdown",
  "tags": ["the dc vault", "dc comics", "dc lore", "comic breakdown", "power scaling", "shorts"],
  "lines": [
    {{
      "text": "Short single-action DC lore beat here.",
      "display": "Short single-action caption.",
      "pause_after": 0.04
    }}
  ],
  "shots": [
    {{
      "lineIndex": 0,
      "preset": "mapStrike",
      "headline": "2-3 WORD BEAT",
      "visual_prompt": "Medium-wide graphic-novel comic-ink shot literally showing line 0 action, subject centered with headroom, consistent dark DC palette, no movie stills, no raw comic page scans, no copyrighted logos, no text, no watermarks"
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
    """Deterministic ~24s high-retention DC Comics lore script (55-70 words) with comic-ink visual prompts."""
    topic = row_info.topic
    category = row_info.category or "DC Comics Lore & Breakdowns"
    year = row_info.year or "DC Continuity"
    mystery = _trim_words(
        row_info.mystery
        or f"Hidden pages from {topic} revealed a lethal escalation nobody survived.",
        95,
        max_words=10,
    ).rstrip(".")
    twist = _trim_words(
        row_info.twist
        or f"Every battle forced {topic} past the highest tier of DC power",
        95,
        max_words=10,
    ).rstrip(".")
    hook = _trim_words(
        row_info.hook
        or f"Why {topic} broke the darkest rule in DC Comics history",
        85,
        max_words=11,
    ).rstrip(".")

    raw_lines = [
        f"{hook}—and erased every hero in seconds.",
        f"Inside {category} around {year}, {topic} crossed the point of no return.",
        f"{mystery}, leaving zero margin for survival.",
        f"Then came the lethal twist: {twist}.",
        f"One fatal choice shattered reality—and triggered everything you just saw.",
    ]
    # Keep total script tightly within 55-70 words (~22-28s)
    total_w = sum(len(ln.split()) for ln in raw_lines)
    if total_w < 55:
        raw_lines.insert(3, f"Even Earth's strongest champions couldn't stop what {topic} unleashed next.")

    presets = ["mapStrike", "dossierOpen", "evidenceSplit", "timelineShift", "warRoomBrief", "verdictStamp"]
    scene_angles = [
        f"Dramatic wide graphic-novel comic-ink establishing shot of a dark shadowed gothic skyline under crimson storm lightning evoking {topic}, generous headroom",
        f"Medium two-shot in a moody comic-ink subterranean Kryptonian bunker lab with glowing bio-cylinders and shadowy figure linked to {topic} ({year}), headroom safe",
        f"Dynamic medium-wide low-angle graphic-novel comic-ink action scene directly showing {_trim_words(mystery, 60, 10)}, coherent anatomy, no dinosaurs",
        f"Tight high-stakes graphic-novel comic-ink confrontation under amber alarm strobes showing {topic} unleashing overwhelming force, headroom safe",
        f"Dramatic medium shot with split chiaroscuro lighting showing armored warrior transformation tied to {_trim_words(twist, 60, 10)}, full head centered in frame",
        f"Epic wide graphic-novel comic-ink showdown silhouette beneath burning storm clouds over ruined towers honoring {topic} ({year}), clean vertical framing",
    ]
    lines_out = [{"text": ln, "display": ln, "pause_after": 0.03} for ln in raw_lines]
    shots_out = [
        {
            "lineIndex": i,
            "preset": presets[i % len(presets)],
            "headline": _trim_words(raw_lines[i], 26, 3).upper(),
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
        "episode_style_guide": (
            f"Cohesive dark DC graphic-novel palette for {topic}: desaturated charcoal-slate shadows, "
            "cold steel lab tones contrasted with amber-crimson rim lighting, consistent character design."
        ),
        "youtube_title": f"Why {topic[:64]} Changed DC Forever #shorts",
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
    for item in raw_lines[:14]:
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

    if len(norm_lines) < 5 or total_words < 45:
        raise ValueError(f"Script too short for 22-28s arc ({len(norm_lines)} lines, {total_words} words).")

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
    episode_style_guide = re.sub(r"\s+", " ", str(parsed.get("episode_style_guide") or "")).strip()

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
        episode_style_guide=episode_style_guide,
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