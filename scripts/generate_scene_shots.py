#!/usr/bin/env python3
# Path: scripts/generate_scene_shots.py
"""Generate per-shot 1080x1920 scene images for The Redacted Files."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter

ROOT_DIR = Path(__file__).resolve().parent.parent
WIDTH = 1080
HEIGHT = 1920


def build_scene_prompt(script_data: dict[str, Any], shot: dict[str, Any], line_text: str) -> str:
    explicit = str(shot.get("visual_prompt") or "").strip()
    if explicit:
        style_tail = (
            "cinematic documentary scene, detailed environment, realistic lighting, "
            "vertical 9:16 composition, no text, no watermarks, no borders"
        )
        if "no text" not in explicit.lower():
            return f"{explicit}, {style_tail}"
        return explicit

    topic = str(script_data.get("topic") or "historical mystery").strip()
    year = str(script_data.get("year") or "").strip()
    category = str(script_data.get("category") or "").strip()
    scene_core = line_text.strip() or topic

    parts = [
        f"Cinematic realistic scene depicting: {scene_core}",
        f"Context: {topic} ({year}) in {category}".strip(" ()"),
        "atmospheric lighting, rich environmental detail, depth of field, vertical 9:16 framing, no text, no captions, no watermark",
    ]
    return ", ".join(p for p in parts if p)


def fetch_pollinations_image(
    prompt: str,
    dest_jpg: Path,
    seed: int,
    model: str = "flux",
    api_key: str = "",
    retries: int = 3,
    cooldown_sec: float = 2.5,
) -> bool:
    encoded = urllib.parse.quote(prompt, safe="")
    params = [
        f"width={WIDTH}",
        f"height={HEIGHT}",
        f"model={urllib.parse.quote(model)}",
        f"seed={seed}",
        "nologo=true",
    ]
    if api_key:
        params.append(f"key={urllib.parse.quote(api_key)}")
    url = f"https://image.pollinations.ai/prompt/{encoded}?{'&'.join(params)}"

    tmp_raw = dest_jpg.with_suffix(".raw")
    for attempt in range(1, retries + 1):
        try:
            headers = {"User-Agent": "TheRedactedFilesPipeline/1.0"}
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = resp.read()
            if not data or len(data) < 4096:
                raise RuntimeError(f"Response too small ({len(data)} bytes)")
            tmp_raw.write_bytes(data)
            with Image.open(tmp_raw) as im:
                rgb = im.convert("RGB")
                if rgb.size != (WIDTH, HEIGHT):
                    rgb = rgb.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
                rgb.save(dest_jpg, format="JPEG", quality=90, optimize=True)
            tmp_raw.unlink(missing_ok=True)
            if dest_jpg.exists() and dest_jpg.stat().st_size > 2048:
                return True
        except Exception as exc:  # noqa: BLE001
            tmp_raw.unlink(missing_ok=True)
            print(
                f"[shots] Attempt {attempt}/{retries} failed for seed={seed} ({exc})",
            )
            if attempt < retries:
                time.sleep(cooldown_sec * attempt)
    return False


def render_fallback_scene_jpg(dest_jpg: Path, idx: int, topic: str, line_text: str) -> None:
    """Rich moody visual fallback when external image generation is unavailable."""
    img = Image.new("RGB", (WIDTH, HEIGHT), (10, 18, 32))
    draw = ImageDraw.Draw(img)

    palettes = [
        ((11, 23, 42), (30, 64, 96), (245, 158, 11)),
        ((24, 18, 16), (68, 42, 26), (251, 191, 36)),
        ((8, 28, 38), (22, 72, 86), (56, 189, 248)),
        ((16, 15, 34), (48, 40, 82), (250, 204, 21)),
    ]
    c_top, c_mid, c_accent = palettes[idx % len(palettes)]

    for y in range(HEIGHT):
        ratio = y / HEIGHT
        r = int(c_top[0] * (1 - ratio) + c_mid[0] * ratio)
        g = int(c_top[1] * (1 - ratio) + c_mid[1] * ratio)
        b = int(c_top[2] * (1 - ratio) + c_mid[2] * ratio)
        draw.line([(0, y), (WIDTH, y)], fill=(r, g, b))

    # Diagonal light shafts & horizon silhouette
    shift = (idx * 140) % 420
    draw.polygon(
        [(120 + shift, 0), (420 + shift, 0), (780 + shift // 2, 1350), (360 + shift // 2, 1350)],
        fill=c_accent,
    )
    img = img.filter(ImageFilter.GaussianBlur(radius=42))
    draw = ImageDraw.Draw(img)

    horizon_y = 920 + ((idx % 3) - 1) * 70
    draw.polygon(
        [
            (0, horizon_y + 120),
            (260, horizon_y - 110),
            (540, horizon_y + 40),
            (840, horizon_y - 140),
            (1080, horizon_y + 20),
            (1080, HEIGHT),
            (0, HEIGHT),
        ],
        fill=(6, 11, 20),
    )

    # Subtle visual cue label (non-caption, scene-only)
    cue = (line_text or topic).strip()[:48]
    if cue:
        draw.text((64, horizon_y + 165), cue, fill=(226, 232, 240))

    img.save(dest_jpg, format="JPEG", quality=88)


def generate_shots_for_episode(
    script_path: Path,
    lines_path: Path,
    out_dir: Path,
    model: str = "flux",
) -> dict[str, Any]:
    if out_dir.exists():
        shutil.rmtree(out_dir, ignore_errors=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    script_data = json.loads(script_path.read_text(encoding="utf-8"))
    lines_data = json.loads(lines_path.read_text(encoding="utf-8")) if lines_path.exists() else {}
    lines = lines_data.get("lines") or script_data.get("lines") or []
    shots = script_data.get("shots") or []

    count = max(len(lines), len(shots), 1)
    api_key = (os.getenv("POLLINATIONS_API_KEY") or "").strip()
    base_seed = abs(hash(f"{script_data.get('case_id', '')}:{script_data.get('topic', '')}")) % 900000

    manifest: list[dict[str, Any]] = []
    for idx in range(count):
        shot = shots[idx] if idx < len(shots) else {}
        line_obj = lines[idx] if idx < len(lines) else {}
        line_text = ""
        if isinstance(line_obj, dict):
            line_text = str(line_obj.get("spoken") or line_obj.get("text") or line_obj.get("display") or "")
        elif isinstance(line_obj, str):
            line_text = line_obj

        prompt = build_scene_prompt(script_data, shot, line_text)
        dest_jpg = out_dir / f"shot_{idx:02d}.jpg"
        seed = base_seed + idx * 97 + 13

        print(f"[shots] [{idx + 1}/{count}] Generating scene -> {dest_jpg.name}")
        ok = fetch_pollinations_image(
            prompt=prompt,
            dest_jpg=dest_jpg,
            seed=seed,
            model=model,
            api_key=api_key,
        )
        source = "pollinations"
        if not ok:
            print(f"[shots] [{idx + 1}/{count}] Using visual fallback for {dest_jpg.name}")
            render_fallback_scene_jpg(dest_jpg, idx, str(script_data.get("topic") or ""), line_text)
            source = "fallback"

        manifest.append({
            "index": idx,
            "file": str(dest_jpg),
            "source": source,
            "seed": seed,
            "prompt": prompt,
        })
        if idx < count - 1:
            time.sleep(1.0)

    manifest_path = out_dir / "manifest.json"
    payload = {
        "case_id": script_data.get("case_id", ""),
        "topic": script_data.get("topic", ""),
        "model": model,
        "shot_count": len(manifest),
        "shots": manifest,
    }
    manifest_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[shots] Saved {len(manifest)} scene shots to {out_dir}")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate per-shot scene images for The Redacted Files.")
    parser.add_argument("--script", type=Path, default=Path("data/script.json"))
    parser.add_argument("--lines", type=Path, default=Path("data/lines.json"))
    parser.add_argument("--out-dir", type=Path, default=Path("cache/episode_shots"))
    parser.add_argument("--model", default=os.getenv("POLLINATIONS_IMAGE_MODEL", "flux"))
    args = parser.parse_args()

    generate_shots_for_episode(
        script_path=args.script,
        lines_path=args.lines,
        out_dir=args.out_dir,
        model=args.model,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
