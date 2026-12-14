#!/usr/bin/env python3
# Path: scripts/generate_scene_shots.py
"""Generate per-shot 1080x1920 scene images for The DC Vault (DC Comics Lore & Breakdowns)."""

from __future__ import annotations

import argparse
import io
import json
import math
import os
import random
import re
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageStat

ROOT_DIR = Path(__file__).resolve().parent.parent
WIDTH = 1080
HEIGHT = 1920
FALLBACK_MODELS = ["flux", "turbo", "flux-realism"]
GEMINI_IMAGE_MODELS = ["gemini-2.5-flash-image", "gemini-2.0-flash-exp-image-generation"]
IMAGEN_MODELS = ["imagen-3.0-generate-002", "imagen-4.0-fast-generate-001"]


def build_scene_prompt(script_data: dict[str, Any], shot: dict[str, Any], line_text: str) -> str:
    explicit = " ".join(str(shot.get("visual_prompt") or "").split())
    style_guide = " ".join(str(script_data.get("episode_style_guide") or "").split())[:220]
    framing_rule = "subject and full head centered in middle vertical zone with generous headroom"
    style_clause = (
        "dark DC graphic-novel comic-ink illustration, desaturated charcoal-slate shadows with amber-crimson rim lighting, "
        "gritty hand-inked cross-hatching, bold black ink linework, dramatic chiaroscuro lighting, "
        "vertical 9:16 full-bleed composition, " + framing_rule
    )
    required_bans = (
        "no text",
        "no watermarks",
        "no movie stills",
        "no raw comic page scans",
        "no copyrighted logos",
        "no speech bubbles",
        "no borders",
        "no cropped heads",
    )

    if explicit:
        lower = explicit.lower()
        parts = [explicit]
        if style_guide and style_guide.lower()[:40] not in lower:
            parts.append(f"Visual continuity: {style_guide}")
        if (
            "comic-ink" not in lower
            and "comic ink" not in lower
            and "graphic-novel" not in lower
            and "graphic novel" not in lower
        ):
            parts.append(style_clause)
        else:
            if "chiaroscuro" not in lower:
                parts.append("gritty hand-inked cross-hatching, dramatic chiaroscuro rim lighting, vertical 9:16 composition")
            if "headroom" not in lower:
                parts.append(framing_rule)
        missing_bans = [ban for ban in required_bans if ban not in lower]
        if missing_bans:
            parts.append(", ".join(missing_bans))
        return ", ".join(parts)

    topic = str(script_data.get("topic") or "DC comic lore breakdown").strip()
    year = str(script_data.get("year") or "").strip()
    category = str(script_data.get("category") or "DC Comics Lore").strip()
    scene_core = line_text.strip() or topic
    ctx = f"{topic} ({year}) in {category}".strip(" ()")
    prefix = f"Visual continuity: {style_guide}, " if style_guide else ""
    return f"{prefix}Dark graphic-novel comic-ink scene literally depicting: {scene_core}, context: {ctx}, {style_clause}, {', '.join(required_bans)}"



def _sanitize_error(err: Any, secrets: tuple[str, ...] = ()) -> str:
    """Redact API keys, Bearer tokens, and ?key= query parameters before logging."""
    msg = str(err)
    for sec in secrets:
        s = (sec or "").strip()
        if s:
            msg = msg.replace(s, "[REDACTED]")
            msg = msg.replace(urllib.parse.quote(s, safe=""), "[REDACTED]")
    msg = re.sub(r"([?&](?:key|token|api_key)=)[^&\s]+", r"\1[REDACTED]", msg, flags=re.IGNORECASE)
    msg = re.sub(r"(Bearer\s+)[^\s\"']+", r"\1[REDACTED]", msg, flags=re.IGNORECASE)
    msg = re.sub(r"\b(?:AIza|sk_|pk_|sk-)[0-9A-Za-z_\-]{10,}", "[REDACTED]", msg)
    return msg


def _save_validated_jpg(raw_bytes: bytes, dest_jpg: Path) -> bool:
    if not raw_bytes or len(raw_bytes) < 4096:
        raise RuntimeError(f"Response too small ({len(raw_bytes) if raw_bytes else 0} bytes)")
    with Image.open(io.BytesIO(raw_bytes)) as im:
        rgb = im.convert("RGB")
        if max(ImageStat.Stat(rgb).stddev) < 8.0:
            raise RuntimeError("Generated image appears blank/uniform")
        if rgb.size != (WIDTH, HEIGHT):
            rgb = rgb.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        rgb.save(dest_jpg, format="JPEG", quality=92, optimize=True)
    return dest_jpg.exists() and dest_jpg.stat().st_size > 2048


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
    query = "&".join(params)
    endpoints = []
    if api_key:
        endpoints.append(f"https://gen.pollinations.ai/image/{encoded}?{query}")
    endpoints.append(f"https://image.pollinations.ai/prompt/{encoded}?{query}")

    for url in endpoints:
        host = url.split("/")[2]
        for attempt in range(1, retries + 1):
            try:
                headers = {"User-Agent": "TheDCVaultPipeline/1.0"}
                if api_key:
                    headers["Authorization"] = f"Bearer {api_key}"
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=45) as resp:
                    data = resp.read()
                if _save_validated_jpg(data, dest_jpg):
                    return True
            except urllib.error.HTTPError as exc:
                safe_reason = _sanitize_error(exc.reason, (api_key,))
                print(f"[shots] HTTP {exc.code} on {host} model={model} seed={seed} ({safe_reason})")
                if exc.code in (401, 403):
                    break
                if exc.code == 402 and not api_key:
                    break
                if attempt < retries:
                    time.sleep(cooldown_sec * attempt)
            except Exception as exc:  # noqa: BLE001
                safe_err = _sanitize_error(exc, (api_key,))
                print(
                    f"[shots] Attempt {attempt}/{retries} failed on {host} model={model} seed={seed} ({safe_err})",
                )
                if attempt < retries:
                    time.sleep(cooldown_sec * attempt)
    return False


def fetch_gemini_image_with_fallback(
    prompt: str,
    dest_jpg: Path,
    gemini_api_key: str,
    retries: int = 2,
    cooldown_sec: float = 2.0,
) -> tuple[bool, str]:
    """Generate 9:16 DC comic-ink art via Gemini Native Image / Imagen models."""
    if not gemini_api_key:
        return False, ""
    try:
        from google import genai
        from google.genai import types as genai_types
    except Exception as exc:  # noqa: BLE001
        print(f"[shots] google-genai import unavailable ({exc})")
        return False, ""

    client = genai.Client(api_key=gemini_api_key)

    for model_name in GEMINI_IMAGE_MODELS:
        for attempt in range(1, retries + 1):
            try:
                cfg_kwargs: dict[str, Any] = {"response_modalities": ["IMAGE"]}
                if hasattr(genai_types, "ImageConfig"):
                    cfg_kwargs["image_config"] = genai_types.ImageConfig(aspect_ratio="9:16")
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=genai_types.GenerateContentConfig(**cfg_kwargs),
                )
                for cand in getattr(response, "candidates", []) or []:
                    parts = getattr(getattr(cand, "content", None), "parts", []) or []
                    for part in parts:
                        inline = getattr(part, "inline_data", None)
                        raw_bytes = getattr(inline, "data", None) if inline else None
                        if raw_bytes and _save_validated_jpg(raw_bytes, dest_jpg):
                            return True, model_name
                raise RuntimeError("No image bytes returned in Gemini response")
            except Exception as exc:  # noqa: BLE001
                msg = _sanitize_error(exc, (gemini_api_key,))
                print(f"[shots] Gemini image attempt {attempt}/{retries} failed ({model_name}): {msg}")
                if "404" in msg or "not found" in msg.lower() or "not_found" in msg.lower():
                    break
                if attempt < retries:
                    time.sleep(cooldown_sec * attempt)

    if hasattr(genai_types, "GenerateImagesConfig"):
        for imagen_model in IMAGEN_MODELS:
            try:
                resp = client.models.generate_images(
                    model=imagen_model,
                    prompt=prompt,
                    config=genai_types.GenerateImagesConfig(
                        number_of_images=1,
                        aspect_ratio="9:16",
                        output_mime_type="image/jpeg",
                    ),
                )
                imgs = getattr(resp, "generated_images", []) or []
                for g_img in imgs:
                    img_obj = getattr(g_img, "image", None)
                    raw_bytes = getattr(img_obj, "image_bytes", None) if img_obj else None
                    if raw_bytes and _save_validated_jpg(raw_bytes, dest_jpg):
                        return True, imagen_model
            except Exception as exc:  # noqa: BLE001
                print(f"[shots] Imagen failed ({imagen_model}): {_sanitize_error(exc, (gemini_api_key,))}")

    return False, ""


def fetch_pollinations_with_fallback(
    prompt: str,
    dest_jpg: Path,
    seed: int,
    primary_model: str = "flux",
    api_key: str = "",
    retries: int = 3,
    cooldown_sec: float = 2.5,
) -> tuple[bool, str]:
    """Try primary Pollinations model then fallback models (flux -> turbo -> flux-realism)."""
    model_chain = [primary_model] + [m for m in FALLBACK_MODELS if m != primary_model]
    for idx, model_name in enumerate(model_chain):
        if idx > 0:
            print(f"[shots] Falling back to Pollinations model '{model_name}' for seed={seed}...")
            time.sleep(cooldown_sec)
        ok = fetch_pollinations_image(
            prompt=prompt,
            dest_jpg=dest_jpg,
            seed=seed,
            model=model_name,
            api_key=api_key,
            retries=retries,
            cooldown_sec=cooldown_sec,
        )
        if ok:
            return True, model_name
    return False, primary_model


def _draw_jagged_lightning(
    draw: ImageDraw.ImageDraw,
    rng: random.Random,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    color_outer: tuple[int, int, int],
    color_core: tuple[int, int, int],
    width: int = 8,
    branches: int = 2,
) -> None:
    pts = [(x0, y0)]
    steps = 9
    for i in range(1, steps):
        t = i / steps
        jitter = (1.0 - abs(t - 0.5)) * 125
        px = x0 + (x1 - x0) * t + rng.uniform(-jitter, jitter)
        py = y0 + (y1 - y0) * t + rng.uniform(-22, 22)
        pts.append((px, py))
    pts.append((x1, y1))

    draw.line(pts, fill=color_outer, width=width + 6, joint="curve")
    draw.line(pts, fill=color_core, width=max(2, width // 2), joint="curve")

    if branches > 0:
        for b in range(branches):
            anchor = pts[rng.randint(2, len(pts) - 3)]
            bx1 = anchor[0] + rng.uniform(-220, 220)
            by1 = anchor[1] + rng.uniform(120, 320)
            _draw_jagged_lightning(
                draw, rng, anchor[0], anchor[1], bx1, by1, color_outer, color_core, max(3, width // 2), 0
            )


def render_fallback_scene_jpg(dest_jpg: Path, idx: int, topic: str, line_text: str) -> None:
    """Crisp dark graphic-novel comic-ink artwork fallback (zero blur blobs, zero text)."""
    rng = random.Random(hash((idx, topic, line_text)) & 0xFFFFFFFF)

    palettes = [
        ((10, 14, 22), (24, 34, 48), (220, 62, 38), (254, 215, 110)),   # Crimson storm & gold lightning
        ((8, 16, 28), (18, 42, 66), (38, 155, 220), (186, 230, 253)),   # Electric cyan & obsidian slate
        ((16, 11, 18), (44, 22, 32), (234, 88, 12), (253, 224, 71)),    # Apokolips ember & amber rift
        ((11, 15, 20), (26, 36, 44), (239, 68, 68), (250, 204, 21)),    # Gotham rain & blood moon
    ]
    c_top, c_mid, c_glow, c_bolt = palettes[idx % len(palettes)]

    # 1. Atmospheric gradient + storm glow
    glow_layer = Image.new("RGB", (WIDTH, HEIGHT), c_top)
    gdraw = ImageDraw.Draw(glow_layer)
    for y in range(0, HEIGHT, 4):
        ratio = y / HEIGHT
        r = int(c_top[0] * (1 - ratio) + c_mid[0] * ratio)
        g = int(c_top[1] * (1 - ratio) + c_mid[1] * ratio)
        b = int(c_top[2] * (1 - ratio) + c_mid[2] * ratio)
        gdraw.rectangle([(0, y), (WIDTH, y + 4)], fill=(r, g, b))

    rift_cx = 640 if idx % 2 == 0 else 440
    rift_cy = 520 + (idx % 3) * 40
    for rad, alpha_mix in [(460, 0.25), (300, 0.55), (170, 0.85)]:
        col = tuple(int(c_mid[k] * (1 - alpha_mix) + c_glow[k] * alpha_mix) for k in range(3))
        gdraw.ellipse([(rift_cx - rad, rift_cy - rad), (rift_cx + rad, rift_cy + rad)], fill=col)

    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=56))
    img = glow_layer.copy()
    draw = ImageDraw.Draw(img)

    # 2. Dark comic-ink storm clouds parting around rift
    for c_i in range(14):
        ang = (c_i / 14.0) * math.tau
        dist = rng.uniform(220, 480)
        cx = rift_cx + math.cos(ang) * dist
        cy = rift_cy + math.sin(ang) * dist * 0.65
        cr = rng.uniform(110, 220)
        draw.ellipse([(cx - cr, cy - cr * 0.7), (cx + cr, cy + cr * 0.7)], fill=(12, 16, 24), outline=(4, 6, 10), width=4)

    # 3. Jagged comic-ink lightning tearing across sky
    _draw_jagged_lightning(draw, rng, rift_cx, rift_cy - 40, rift_cx - 320, 180, c_glow, c_bolt, width=9, branches=2)
    _draw_jagged_lightning(draw, rng, rift_cx, rift_cy, rift_cx + 340, 260, c_glow, c_bolt, width=9, branches=2)
    _draw_jagged_lightning(draw, rng, rift_cx, rift_cy + 30, rift_cx - 80, 960, c_glow, c_bolt, width=7, branches=1)

    # 4. Atmospheric gothic cathedral spires & skyscraper silhouettes with glowing windows
    b_x = 0
    while b_x < WIDTH:
        bw = rng.randint(105, 175)
        bh = rng.randint(520, 980)
        by = HEIGHT - bh
        draw.rectangle([(b_x, by), (b_x + bw, HEIGHT)], fill=(12, 17, 26), outline=(4, 6, 10), width=4)
        # Gothic spire & arched roof detail
        if bw > 115:
            draw.polygon([(b_x, by), (b_x + bw // 2, by - 145), (b_x + bw, by)], fill=(10, 14, 22), outline=(4, 6, 10), width=3)
            draw.line([(b_x + bw // 2, by - 145), (b_x + bw // 2, by - 210)], fill=(20, 28, 42), width=4)
        # Fine architectural vertical ink ribs
        for rx in range(b_x + 20, b_x + bw - 12, 24):
            draw.line([(rx, by + 12), (rx, HEIGHT - 200)], fill=(18, 25, 38), width=2)
        # Lit warm / slate gothic windows
        for wy in range(by + 36, HEIGHT - 310, 42):
            for wx in range(b_x + 18, b_x + bw - 24, 30):
                if rng.random() > 0.65:
                    wcol = c_bolt if rng.random() > 0.72 else (52, 66, 86)
                    draw.rectangle([(wx, wy), (wx + 12, wy + 22)], fill=wcol)
        b_x += bw - 14

    # 5. Deep gothic parapet ledge foreground framing (clean dark ink silhouette, no crude shapes)
    on_left = idx % 2 == 0
    if on_left:
        draw.polygon([(0, 1260), (470, 1440), (420, 1920), (0, 1920)], fill=(6, 9, 14), outline=(38, 48, 64), width=3)
        draw.line([(0, 1260), (470, 1440)], fill=c_bolt, width=2)
    else:
        draw.polygon([(WIDTH, 1260), (WIDTH - 470, 1440), (WIDTH - 420, 1920), (WIDTH, 1920)], fill=(6, 9, 14), outline=(38, 48, 64), width=3)
        draw.line([(WIDTH, 1260), (WIDTH - 470, 1440)], fill=c_bolt, width=2)

    # 6. Ink cross-hatching & pouring storm rain streaks
    for _ in range(190):
        rx = rng.randint(0, WIDTH)
        ry = rng.randint(0, HEIGHT)
        rlen = rng.randint(35, 95)
        rcol = (148, 163, 184) if rng.random() > 0.35 else c_bolt
        draw.line([(rx, ry), (rx - int(rlen * 0.25), ry + rlen)], fill=rcol, width=1)

    img.save(dest_jpg, format="JPEG", quality=90)


def generate_shots_for_episode(
    script_path: Path,
    lines_path: Path,
    out_dir: Path,
    model: str = "flux",
    strict_live: bool = False,
) -> dict[str, Any]:
    if out_dir.exists():
        shutil.rmtree(out_dir, ignore_errors=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    script_data = json.loads(script_path.read_text(encoding="utf-8"))
    lines_data = json.loads(lines_path.read_text(encoding="utf-8")) if lines_path.exists() else {}
    lines = lines_data.get("lines") or script_data.get("lines") or []
    shots = script_data.get("shots") or []

    count = max(len(lines), len(shots), 1)
    pollinations_key = (os.getenv("POLLINATIONS_API_KEY") or "").strip()
    gemini_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if strict_live and not (pollinations_key or gemini_key):
        raise RuntimeError(
            "POLLINATIONS_API_KEY or GEMINI_API_KEY is required in live mode (DRY_RUN=false); "
            "refusing to use fallback drawings."
        )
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
        ok = False
        used_model = model
        source = "pollinations"
        provider_pref = os.getenv("IMAGE_PROVIDER", "auto").strip().lower()

        if provider_pref == "pollinations":
            if pollinations_key:
                ok, used_model = fetch_pollinations_with_fallback(
                    prompt=prompt,
                    dest_jpg=dest_jpg,
                    seed=seed,
                    primary_model=model,
                    api_key=pollinations_key,
                )
            if not ok and gemini_key:
                ok, used_model = fetch_gemini_image_with_fallback(
                    prompt=prompt,
                    dest_jpg=dest_jpg,
                    gemini_api_key=gemini_key,
                )
                if ok:
                    source = "gemini_image"
        else:
            # Prefer Gemini Image (Nano Banana) for 1:1 visual direction & character continuity; fallback to Pollinations
            if gemini_key:
                ok, used_model = fetch_gemini_image_with_fallback(
                    prompt=prompt,
                    dest_jpg=dest_jpg,
                    gemini_api_key=gemini_key,
                )
                if ok:
                    source = "gemini_image"
            if not ok and pollinations_key and provider_pref != "gemini":
                ok, used_model = fetch_pollinations_with_fallback(
                    prompt=prompt,
                    dest_jpg=dest_jpg,
                    seed=seed,
                    primary_model=model,
                    api_key=pollinations_key,
                )
                if ok:
                    source = "pollinations"

        if not ok and not pollinations_key and provider_pref != "gemini":
            ok, used_model = fetch_pollinations_with_fallback(
                prompt=prompt,
                dest_jpg=dest_jpg,
                seed=seed,
                primary_model=model,
                api_key="",
                retries=1,
            )
            if ok:
                source = "pollinations"

        if ok:
            print(f"[shots] [{idx + 1}/{count}] OK ({source}/{used_model}) -> {dest_jpg.name}")

        if not ok:
            if strict_live:
                raise RuntimeError(
                    f"AI scene generation failed for shot {idx + 1}/{count} "
                    f"(Pollinations models {FALLBACK_MODELS} and Gemini Image); "
                    "failing fast instead of using fallback art in live mode."
                )
            print(f"[shots] [{idx + 1}/{count}] Using visual fallback for {dest_jpg.name}")
            render_fallback_scene_jpg(dest_jpg, idx, str(script_data.get("topic") or ""), line_text)
            source = "fallback"
            used_model = "fallback-pil"

        manifest.append({
            "index": idx,
            "file": str(dest_jpg),
            "source": source,
            "model": used_model,
            "seed": seed,
            "prompt": prompt,
        })
        if idx < count - 1:
            time.sleep(1.5)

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
    parser = argparse.ArgumentParser(description="Generate per-shot scene images for The DC Vault.")
    parser.add_argument("--script", type=Path, default=Path("data/script.json"))
    parser.add_argument("--lines", type=Path, default=Path("data/lines.json"))
    parser.add_argument("--out-dir", type=Path, default=Path("cache/episode_shots"))
    parser.add_argument("--model", default=os.getenv("POLLINATIONS_IMAGE_MODEL", "flux"))
    parser.add_argument(
        "--strict",
        action="store_true",
        default=os.getenv("DRY_RUN", "true").strip().lower() == "false",
        help="Fail fast if Pollinations fails instead of using fallback images",
    )
    args = parser.parse_args()

    generate_shots_for_episode(
        script_path=args.script,
        lines_path=args.lines,
        out_dir=args.out_dir,
        model=args.model,
        strict_live=bool(args.strict),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
