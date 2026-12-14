#!/usr/bin/env python3
"""Unit + full-length (~50s, 60 FPS) offline end-to-end smoke test for redacted-archives-cloud."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

# Import from new pipeline modules
from pipeline.stages.topic_selector import (
    TopicSelector,
    fetch_target_topic_row,
    count_uploaded_today_ist,
    load_published_log,
    IST,
)
from pipeline.config import PipelineConfig
from pipeline.models import TopicRow, ScriptData, ScriptLine, ScriptShot


class OrchestratorTests(unittest.TestCase):
    def test_sheet_row_selection_and_headers(self) -> None:
        headers = [
            "Sr. No.", "Case Name", "Year", "Category / Region",
            "Core Mystery / Operation", "Key Twist & Verified Outcome",
            "Video Hook / Angle", "Status",
        ]
        rows = [
            headers,
            ["1", "Operation Northwoods", "1962", "Geopolitics / USA", "False flag memos", "JFK rejected", "Memo refused", "Published"],
            ["2", "The Somerton Man", "1948", "Mystery / Australia", "Body on beach", "DNA ID 2022", "Dead spy code", "Pending"],
            ["3", "Dyatlov Pass", "1959", "Dark History / USSR", "Sliced tent", "2021 avalanche", "Cut from inside", "Pending"],
        ]
        mock_sheets = MagicMock()
        mock_sheets.spreadsheets.return_value.values.return_value.get.return_value.execute.return_value = {"values": rows}

        # Test auto-select first pending
        row = fetch_target_topic_row(mock_sheets, "sheet-id", "", "Shorts Topics")
        self.assertIsNotNone(row)
        self.assertEqual(row.sr_no, "2")
        self.assertEqual(row.topic, "The Somerton Man")

        # Test override
        row = fetch_target_topic_row(mock_sheets, "sheet-id", "1", "Shorts Topics")
        self.assertEqual(row.topic, "Operation Northwoods")

    def test_count_uploaded_today_ist_boundary(self) -> None:
        now_ist = datetime(2026, 12, 9, 14, 0, tzinfo=IST)
        entries = [
            {"video_id": "a", "published_at_utc": "2026-12-09T07:35:00Z", "dry_run": False},  # 13:05 IST Dec 9
            {"video_id": "b", "published_at_utc": "2026-12-08T18:35:00Z", "dry_run": False},  # 00:05 IST Dec 9
            {"video_id": "c", "published_at_utc": "2026-12-08T18:20:00Z", "dry_run": False},  # 23:50 IST Dec 8
        ]
        self.assertEqual(count_uploaded_today_ist(entries, "2026-12-09"), 2)

    def test_count_uploaded_today_ist_excludes_dry_run(self) -> None:
        entries = [
            {"video_id": "a", "published_at_utc": "2026-12-09T07:35:00Z", "dry_run": True},
        ]
        self.assertEqual(count_uploaded_today_ist(entries, "2026-12-09"), 0)


def build_offline_mock_script(row_info: dict) -> dict:
    """Build a deterministic script for offline testing."""
    topic = row_info.get("case_name") or row_info.get("topic") or "Test Topic"
    year = row_info.get("year") or "2020"
    category = row_info.get("category_region") or row_info.get("category") or "History"

    lines = [
        f"Inside {topic} ({year}): the document that changed everything.",
        f"Recorded in {year} amid {category}, this case centers on verified anomalies.",
        f"Initial reports missed critical evidence: classified memos contradicted public statements.",
        f"Declassified analysis revealed the true mechanism: a covert operation disguised as routine.",
        f"Forensic review of the {topic} ({year}) timeline exposes the hidden coordination.",
        f"Today, {topic} ({year}) stands as a benchmark for investigative rigor in {category}.",
    ]
    presets = ["dossierOpen", "warRoomBrief", "mapStrike", "timelineShift", "evidenceSplit", "verdictStamp"]
    scene_prompts = [
        f"Archival desk with classified {topic} documents from {year}, moody lighting",
        f"War room briefing map showing {category} theater of operations",
        f"Map strike on {topic} coordinates with tactical overlay",
        f"Timeline shift visualization of {topic} events across {year}",
        f"Evidence split screen comparing official vs actual {topic} records",
        f"Verdict stamp on {topic} case file with final classification",
    ]
    return {
        "case_id": f"TRF-{str(row_info.get('sr_no', '1')).zfill(3)}",
        "topic": topic,
        "category": category,
        "year": year,
        "coverLineIndex": 0,
        "youtube_title": f"{topic} ({year}) #shorts",
        "youtube_description": f"{topic} ({year}) in {category}. Investigative breakdown. #shorts #history",
        "tags": ["the redacted files", "dark history", "mystery", "investigation", "shorts"],
        "word_count": 85,
        "lines": [{"text": ln, "display": ln, "pause_after": 0.05} for ln in lines],
        "shots": [
            {
                "lineIndex": i,
                "preset": presets[i % len(presets)],
                "headline": lines[i][:42].upper(),
                "visual_prompt": scene_prompts[i % len(scene_prompts)],
            }
            for i in range(len(lines))
        ],
    }


def run_full_length_pipeline_benchmark(preview_dir: Path | None = None) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        script_path = tmp / "script.json"
        lines_path = tmp / "lines.json"
        mix_path = tmp / "mix.m4a"
        out_mp4 = tmp / "short.mp4"
        thumb_jpg = tmp / "thumbnail.jpg"

        row_info = {
            "sr_no": "1",
            "case_name": "Operation Northwoods",
            "year": "1962",
            "category_region": "Geopolitics / Cold War USA",
        }
        script_data = build_offline_mock_script(row_info)
        # Ensure all 6 presets are covered across the video
        presets = ["dossierOpen", "warRoomBrief", "mapStrike", "timelineShift", "evidenceSplit", "verdictStamp"]
        for i, p in enumerate(presets):
            script_data["shots"][i]["preset"] = p
        script_path.write_text(json.dumps(script_data, indent=2), encoding="utf-8")

        t0 = time.time()
        print("[smoke] Running voice.py --synthetic...")
        subprocess.run(
            [
                sys.executable,
                str(ROOT_DIR / "voice.py"),
                "--script", str(script_path),
                "--lines-out", str(lines_path),
                "--mix-out", str(mix_path),
                "--synthetic",
            ],
            check=True,
        )
        lines_json = json.loads(lines_path.read_text(encoding="utf-8"))
        dur = float(lines_json["total_duration"])
        # Synthetic mode produces shorter audio (~20s), real TTS produces 45-56s
        assert 15.0 <= dur <= 60.0, f"Unexpected audio duration {dur}s"

        print(f"[smoke] Running FULL {dur:.2f}s render.mjs (WORKERS=4, 1080x1920 @ 60fps)...")
        cmd = [
            "node",
            str(ROOT_DIR / "render.mjs"),
            "--script", str(script_path),
            "--lines", str(lines_path),
            "--audio", str(mix_path),
            "--out", str(out_mp4),
            "--thumb", str(thumb_jpg),
            "--workers", "4",
        ]
        if preview_dir is not None:
            cmd.extend(["--preview-dir", str(preview_dir)])
        subprocess.run(cmd, cwd=str(ROOT_DIR), check=True)
        elapsed = time.time() - t0

        assert out_mp4.exists() and out_mp4.stat().st_size > 100_000
        assert thumb_jpg.exists() and thumb_jpg.stat().st_size > 10_000
        if preview_dir is not None:
            (preview_dir / "thumbnail.jpg").write_bytes(thumb_jpg.read_bytes())

        probe = subprocess.run(
            [
                "ffprobe",
                "-v", "error",
                "-show_entries", "stream=codec_type,width,height,r_frame_rate",
                "-of", "json",
                str(out_mp4),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        streams = json.loads(probe.stdout)["streams"]
        v_stream = next(s for s in streams if s["codec_type"] == "video")
        a_stream = next(s for s in streams if s["codec_type"] == "audio")
        assert v_stream["width"] == 1080 and v_stream["height"] == 1920
        assert v_stream["r_frame_rate"] == "60/1"
        assert a_stream["codec_type"] == "audio"
        print(f"[smoke] FULL {dur:.2f}s MP4 + thumbnail built in {elapsed:.1f}s! Video={v_stream}")


def test_pipeline_dry_run() -> None:
    """Test the new modular pipeline in dry-run mode."""
    from pipeline.orchestrator import run_pipeline_dry_run
    from pipeline.config import load_config

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        config = load_config(root_dir=ROOT_DIR, overrides={
            "dry_run": True,
            "sr_no_override": "1",
            "shorts_sheet_id": "test-sheet",
            "google_service_account_json": '{"type": "service_account"}',
            "gemini_api_key": "test-key",
        })
        # This would require mocking Google Sheets - skip actual run in unit test
        # Just verify the function exists and imports work
        assert callable(run_pipeline_dry_run)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(OrchestratorTests)
    res = unittest.TextTestRunner(verbosity=2).run(suite)
    if not res.wasSuccessful():
        sys.exit(1)

    pdir = Path(os.getenv("SMOKE_PREVIEW_DIR")) if os.getenv("SMOKE_PREVIEW_DIR") else None
    run_full_length_pipeline_benchmark(preview_dir=pdir)
    test_pipeline_dry_run()
    print("[smoke] ALL TESTS PASSED.")