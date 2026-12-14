#!/usr/bin/env python3
# Path: voice.py
"""Voice synthesis and audible dark tension bed mixing for The Redacted Files."""

from __future__ import annotations

import argparse
import asyncio
import inspect
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

import edge_tts

DEFAULT_VOICE = "en-US-AndrewNeural"
FALLBACK_VOICES = ("en-US-GuyNeural", "en-US-ChristopherNeural")
DEFAULT_RATE = "+14%"
DEFAULT_PITCH = "-2Hz"
SAMPLE_RATE = 48000
LEAD_IN_SECONDS = 0.12
TAIL_OUT_SECONDS = 0.35
MAX_TTS_RETRIES = 4


def _supports_boundary_param() -> bool:
    params = inspect.signature(edge_tts.Communicate.__init__).parameters
    return "boundary" in params


def clean_spoken_text(raw: str) -> str:
    text = raw.strip()
    text = re.sub(r"\[REDACTED\]", "redacted", text, flags=re.IGNORECASE)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    text = text.replace("—", ", ").replace("–", ", ").replace("...", ".")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def run_ffmpeg(args: list[str], desc: str) -> None:
    proc = subprocess.run(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"{desc} failed (exit {proc.returncode}):\n{proc.stderr.strip()}")


def read_wav_pcm(wav_path: Path) -> tuple[bytes, int]:
    with wave.open(str(wav_path), "rb") as wf:
        if wf.getnchannels() != 1 or wf.getsampwidth() != 2:
            raise ValueError(f"Expected mono 16-bit WAV at {wav_path}")
        return wf.readframes(wf.getnframes()), wf.getframerate()


def trim_pcm_tail(
    pcm: bytes,
    sample_rate: int,
    last_word_end: float | None,
    tail_pad: float = 0.02,
) -> bytes:
    total_samples = len(pcm) // 2
    if last_word_end is not None and last_word_end > 0:
        keep_samples = int((last_word_end + tail_pad) * sample_rate)
        keep_samples = max(int(0.25 * sample_rate), min(total_samples, keep_samples))
        return pcm[: keep_samples * 2]
    keep_samples = max(int(0.25 * sample_rate), total_samples - int(0.04 * sample_rate))
    return pcm[: keep_samples * 2]


def fallback_word_timings(text: str, start_offset: float, duration: float) -> list[dict[str, Any]]:
    tokens = [tok for tok in text.split() if tok.strip()]
    if not tokens:
        return []
    usable = max(0.2, duration - start_offset - 0.03)
    weights = [max(2, len(re.sub(r"[^\w]", "", tok))) for tok in tokens]
    total_weight = sum(weights) or len(tokens)
    cursor = start_offset
    result: list[dict[str, Any]] = []
    for tok, w in zip(tokens, weights):
        w_dur = usable * (w / total_weight)
        result.append({
            "word": tok,
            "start": round(cursor, 4),
            "end": round(cursor + max(0.06, w_dur * 0.92), 4),
        })
        cursor += w_dur
    return result


def _split_boundary_event(word_text: str, start_s: float, dur_s: float) -> list[dict[str, Any]]:
    parts = [p for p in word_text.split() if p.strip()]
    if len(parts) <= 1:
        return [{"word": word_text, "start": start_s, "end": start_s + max(0.05, dur_s)}]
    total_chars = sum(max(1, len(p)) for p in parts)
    out: list[dict[str, Any]] = []
    cur = start_s
    for p in parts:
        seg_dur = max(0.05, dur_s * (max(1, len(p)) / total_chars))
        out.append({"word": p, "start": cur, "end": cur + seg_dur})
        cur += seg_dur
    return out


def _pcm_rms(pcm: bytes) -> float:
    """Compute RMS amplitude of mono 16-bit PCM bytes."""
    n_samples = len(pcm) // 2
    if n_samples <= 0:
        return 0.0
    samples = struct.unpack(f"<{n_samples}h", pcm[: n_samples * 2])
    mean_sq = sum(s * s for s in samples) / n_samples
    return mean_sq ** 0.5


def validate_audio_audible(
    audio_path: Path,
    min_mean_db: float = -45.0,
    min_max_db: float = -30.0,
) -> dict[str, float]:
    """Validate audio stream exists and is non-silent via FFmpeg volumedetect."""
    if not audio_path.exists() or audio_path.stat().st_size < 1024:
        raise RuntimeError(f"Audio output missing or too small: {audio_path}")

    proc = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "info",
            "-i",
            str(audio_path),
            "-af",
            "volumedetect",
            "-f",
            "null",
            "-",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg volumedetect failed on {audio_path}: {proc.stderr.strip()}")

    mean_match = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", proc.stderr)
    max_match = re.search(r"max_volume:\s*([-\d.]+)\s*dB", proc.stderr)
    if not mean_match or not max_match:
        raise RuntimeError(f"Could not parse volumedetect metrics for {audio_path}")

    mean_db = float(mean_match.group(1))
    max_db = float(max_match.group(1))
    print(f"[voice] Audio audit ({audio_path.name}): mean_volume={mean_db:.1f} dB, max_volume={max_db:.1f} dB")

    if mean_db < min_mean_db or max_db < min_max_db:
        raise RuntimeError(
            f"Silent or muted audio detected in {audio_path} "
            f"(mean={mean_db:.1f} dB < {min_mean_db} dB or max={max_db:.1f} dB < {min_max_db} dB)."
        )
    return {"mean_volume_db": mean_db, "max_volume_db": max_db}


async def synthesize_line_edge_tts(
    text: str,
    mp3_path: Path,
    voice: str,
    rate: str,
    pitch: str = DEFAULT_PITCH,
) -> list[dict[str, Any]]:
    use_boundary = _supports_boundary_param()
    voice_chain: list[str] = [voice]
    for fb in FALLBACK_VOICES:
        if fb not in voice_chain:
            voice_chain.append(fb)

    errors: list[str] = []
    for active_voice in voice_chain:
        for attempt in range(1, MAX_TTS_RETRIES + 1):
            word_events: list[dict[str, Any]] = []
            audio_chunks: list[bytes] = []
            try:
                kwargs: dict[str, Any] = {"voice": active_voice, "rate": rate}
                if pitch:
                    kwargs["pitch"] = pitch
                if use_boundary:
                    kwargs["boundary"] = "WordBoundary"
                communicate = edge_tts.Communicate(text, **kwargs)
                async for chunk in communicate.stream():
                    ctype = chunk.get("type")
                    if ctype == "audio":
                        audio_chunks.append(chunk["data"])
                    elif ctype == "WordBoundary":
                        offset_s = float(chunk["offset"]) / 10_000_000.0
                        dur_s = float(chunk["duration"]) / 10_000_000.0
                        word_text = str(chunk.get("text", "")).strip()
                        if word_text:
                            word_events.extend(_split_boundary_event(word_text, offset_s, dur_s))
                raw_bytes = b"".join(audio_chunks)
                if len(raw_bytes) < 512:
                    raise RuntimeError(f"edge-tts returned insufficient audio ({len(raw_bytes)} bytes)")
                mp3_path.write_bytes(raw_bytes)
                if active_voice != voice:
                    print(f"[voice] Synthesized line using fallback Edge voice: {active_voice}")
                return word_events
            except Exception as exc:  # noqa: BLE001
                err_msg = f"{active_voice} attempt {attempt}/{MAX_TTS_RETRIES}: {exc}"
                errors.append(err_msg)
                print(f"[voice] Warning: {err_msg}", file=sys.stderr)
                if attempt < MAX_TTS_RETRIES:
                    backoff = 1.5 * attempt
                    await asyncio.sleep(backoff)

    raise RuntimeError("All edge-tts voices failed:\n" + "\n".join(errors))


def synthesize_line_synthetic(text: str, wav_path: Path) -> list[dict[str, Any]]:
    words = [w for w in text.split() if w.strip()]
    word_dur = 0.21
    gap_dur = 0.02
    total_dur = max(1.0, 0.05 + len(words) * (word_dur + gap_dur))
    run_ffmpeg(
        [
            "ffmpeg", "-y", "-f", "lavfi",
            "-i", f"sine=frequency=155:sample_rate={SAMPLE_RATE}:duration={total_dur:.3f}",
            "-af", "tremolo=f=4.8:d=0.65,lowpass=f=950,volume=0.25",
            "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", str(wav_path),
        ],
        "synthetic voice generation",
    )
    events: list[dict[str, Any]] = []
    cursor = 0.04
    for w in words:
        events.append({"word": w, "start": cursor, "end": cursor + word_dur})
        cursor += word_dur + gap_dur
    return events


def compute_pause_after(line_obj: dict[str, Any] | str, spoken: str) -> float:
    if isinstance(line_obj, dict) and line_obj.get("pause_after") is not None:
        return max(0.02, min(0.10, float(line_obj["pause_after"])))
    if spoken.endswith(("?", "!")):
        return 0.06
    if spoken.endswith("."):
        return 0.04
    return 0.02


def mix_audio_with_tension_bed(narration_wav: Path, mix_m4a: Path, total_dur: float) -> None:
    """Mix voiceover with a subtle archive bed & pulse."""
    fade_out_start = max(0.2, total_dur - 0.6)
    filter_complex = (
        "[0:a]highpass=f=80,acompressor=threshold=-16dB:ratio=3.5:attack=6:release=90,"
        "loudnorm=I=-14:TP=-1.5:LRA=6,asplit=2[v_sc][v_mix];"
        f"anoisesrc=color=pink:sample_rate={SAMPLE_RATE}:amplitude=0.45:duration={total_dur:.4f}:seed=42,"
        "bandpass=f=320:width_type=h:w=360,tremolo=f=0.45:d=0.35,volume=0.11[amb];"
        f"aevalsrc=0.45*sin(2*PI*62*t)*(0.5+0.5*sin(2*PI*1.35*t))+0.20*sin(2*PI*124*t)*(0.5+0.5*sin(2*PI*2.7*t)):"
        f"sample_rate={SAMPLE_RATE}:duration={total_dur:.4f},lowpass=f=240,volume=0.12[pulse];"
        "[amb][pulse]amix=inputs=2:duration=first:normalize=0,"
        f"afade=t=in:st=0:d=0.25,afade=t=out:st={fade_out_start:.4f}:d=0.60[bed];"
        "[bed][v_sc]sidechaincompress=threshold=0.04:ratio=2.4:attack=25:release=200[bed_ducked];"
        "[v_mix][bed_ducked]amix=inputs=2:duration=first:normalize=0,"
        f"alimiter=limit=0.96,aformat=sample_rates={SAMPLE_RATE}:channel_layouts=stereo[out]"
    )

    run_ffmpeg(
        [
            "ffmpeg", "-y", "-i", str(narration_wav),
            "-filter_complex", filter_complex,
            "-map", "[out]",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            str(mix_m4a),
        ],
        "FFmpeg narration + archive bed mix",
    )


async def build_voice_and_timings(
    script_path: Path,
    lines_out_path: Path,
    mix_out_path: Path,
    voice: str = DEFAULT_VOICE,
    rate: str = DEFAULT_RATE,
    pitch: str = DEFAULT_PITCH,
    target_min_sec: float = 25.0,
    target_max_sec: float = 32.0,
    synthetic: bool = False,
) -> dict[str, Any]:
    if not script_path.exists():
        raise FileNotFoundError(f"Script file not found: {script_path}")

    script_data = json.loads(script_path.read_text(encoding="utf-8"))
    raw_lines = script_data.get("lines") or []
    if not raw_lines:
        raise ValueError(f"No lines found in {script_path}")

    audio_dir = mix_out_path.parent
    tmp_dir = audio_dir / "tmp"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    lines_out_path.parent.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)

    synthesized_lines: list[dict[str, Any]] = []
    total_speech_sec = 0.0
    base_pauses: list[float] = []

    for idx, line_obj in enumerate(raw_lines):
        if isinstance(line_obj, str):
            display_text = line_obj.strip()
            spoken_text = clean_spoken_text(display_text)
        else:
            display_text = str(line_obj.get("display") or line_obj.get("text") or "").strip()
            spoken_text = clean_spoken_text(str(line_obj.get("text") or display_text))

        mp3_path = tmp_dir / f"line_{idx:02d}.mp3"
        wav_path = tmp_dir / f"line_{idx:02d}.wav"

        if synthetic:
            word_events = synthesize_line_synthetic(spoken_text, wav_path)
        else:
            word_events = await synthesize_line_edge_tts(spoken_text, mp3_path, voice, rate, pitch)
            run_ffmpeg(
                [
                    "ffmpeg", "-y", "-i", str(mp3_path),
                    "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", str(wav_path),
                ],
                f"decode line {idx} MP3 to WAV",
            )

        raw_pcm, wav_rate = read_wav_pcm(wav_path)
        if wav_rate != SAMPLE_RATE:
            raise RuntimeError(f"Unexpected WAV sample rate {wav_rate} for line {idx}")

        last_word_end = max((w["end"] for w in word_events), default=None)
        trimmed_pcm = trim_pcm_tail(raw_pcm, SAMPLE_RATE, last_word_end)
        if not synthetic and _pcm_rms(trimmed_pcm) < 25.0:
            raise RuntimeError(f"Synthesized line {idx} has near-zero RMS audio (silent TTS output).")
        line_samples = len(trimmed_pcm) // 2
        line_dur = line_samples / SAMPLE_RATE
        if not word_events:
            word_events = fallback_word_timings(spoken_text, 0.02, line_dur)

        total_speech_sec += line_dur
        if idx < len(raw_lines) - 1:
            base_pauses.append(compute_pause_after(line_obj, spoken_text))

        synthesized_lines.append({
            "index": idx,
            "display": display_text,
            "spoken": spoken_text,
            "pcm": trimmed_pcm,
            "samples": line_samples,
            "duration": line_dur,
            "word_events": word_events,
        })

    base_total = LEAD_IN_SECONDS + total_speech_sec + sum(base_pauses) + TAIL_OUT_SECONDS
    pauses = list(base_pauses)
    if base_total < target_min_sec and pauses:
        deficit = min(1.2, target_min_sec - base_total + 0.10)
        extra_per_gap = deficit / len(pauses)
        pauses = [min(0.14, p + extra_per_gap) for p in pauses]

    lead_samples = int(LEAD_IN_SECONDS * SAMPLE_RATE)
    pcm_chunks: list[bytes] = [b"\x00" * (lead_samples * 2)]
    sample_cursor = lead_samples

    compiled_lines: list[dict[str, Any]] = []
    flat_words: list[dict[str, Any]] = []

    for idx, item in enumerate(synthesized_lines):
        line_start_sec = sample_cursor / SAMPLE_RATE
        line_dur = item["duration"]
        line_end_sec = line_start_sec + line_dur

        line_words: list[dict[str, Any]] = []
        max_rel_start = max(0.0, line_dur - 0.04)
        for w in item["word_events"]:
            rel_start = min(max_rel_start, max(0.0, float(w["start"])))
            rel_end = min(line_dur, max(rel_start + 0.04, float(w["end"])))
            w_start = round(line_start_sec + rel_start, 4)
            w_end = round(line_start_sec + rel_end, 4)
            entry = {"word": w["word"], "start": w_start, "end": w_end}
            line_words.append(entry)
            flat_words.append({**entry, "line_index": idx})

        compiled_lines.append({
            "index": idx,
            "text": item["display"],
            "spoken": item["spoken"],
            "start": round(line_start_sec, 4),
            "end": round(line_end_sec, 4),
            "duration": round(line_dur, 4),
            "words": line_words,
        })

        pcm_chunks.append(item["pcm"])
        sample_cursor += item["samples"]

        if idx < len(synthesized_lines) - 1:
            pause_samples = int(pauses[idx] * SAMPLE_RATE)
            pcm_chunks.append(b"\x00" * (pause_samples * 2))
            sample_cursor += pause_samples

    current_dur = sample_cursor / SAMPLE_RATE
    tail_sec = TAIL_OUT_SECONDS
    if current_dur + tail_sec < target_min_sec:
        tail_sec = min(1.5, max(TAIL_OUT_SECONDS, target_min_sec - current_dur + 0.10))
    elif current_dur + tail_sec > target_max_sec and current_dur < target_max_sec:
        tail_sec = max(0.20, target_max_sec - current_dur - 0.08)

    tail_samples = int(tail_sec * SAMPLE_RATE)
    pcm_chunks.append(b"\x00" * (tail_samples * 2))
    sample_cursor += tail_samples

    total_duration = round(sample_cursor / SAMPLE_RATE, 4)

    narration_wav = tmp_dir / "narration.wav"
    with wave.open(str(narration_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(b"".join(pcm_chunks))

    mix_audio_with_tension_bed(narration_wav, mix_out_path, total_duration)
    validate_audio_audible(mix_out_path)

    payload = {
        "voice": voice,
        "rate": rate,
        "pitch": pitch,
        "sample_rate": SAMPLE_RATE,
        "synthetic": synthetic,
        "total_duration": total_duration,
        "line_count": len(compiled_lines),
        "lines": compiled_lines,
        "words": flat_words,
    }
    lines_out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    shutil.rmtree(tmp_dir, ignore_errors=True)
    print(f"[voice] Generated {lines_out_path} and {mix_out_path} ({total_duration:.2f}s, {len(flat_words)} words)")
    return payload


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Synthesize voiceover & archive bed for The Redacted Files.")
    parser.add_argument("--script", type=Path, default=Path("data/script.json"))
    parser.add_argument("--lines-out", type=Path, default=Path("data/lines.json"))
    parser.add_argument("--mix-out", type=Path, default=Path("audio/mix.m4a"))
    parser.add_argument("--voice", default=os.getenv("TTS_VOICE", DEFAULT_VOICE))
    parser.add_argument("--rate", default=os.getenv("TTS_RATE", DEFAULT_RATE))
    parser.add_argument("--pitch", default=os.getenv("TTS_PITCH", DEFAULT_PITCH))
    parser.add_argument("--synthetic", action="store_true", help="Offline FFmpeg cadence tone for smoke tests")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    asyncio.run(
        build_voice_and_timings(
            script_path=args.script,
            lines_out_path=args.lines_out,
            mix_out_path=args.mix_out,
            voice=args.voice,
            rate=args.rate,
            pitch=args.pitch,
            synthetic=args.synthetic,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
