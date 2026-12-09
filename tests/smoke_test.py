#!/usr/bin/env python3
"""Unit + full-length (~50s, 24 FPS) offline end-to-end smoke test for redacted-archives-cloud."""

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

import orchestrate  # noqa: E402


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

        registry = {"items": [{"sr_no": "2", "case_name": "The Somerton Man"}]}
        selected, col_map = orchestrate.fetch_target_row(mock_sheets, "sheet-id", registry)
        self.assertIsNotNone(selected)
        self.assertEqual(selected["sr_no"], "3")
        self.assertEqual(selected["case_name"], "Dyatlov Pass")
        self.assertEqual(col_map["status"], 7)

        override, _ = orchestrate.fetch_target_row(mock_sheets, "sheet-id", registry, requested_sr_no="1")
        self.assertEqual(override["case_name"], "Operation Northwoods")

    def test_count_uploaded_today_ist_boundary(self) -> None:
        now_ist = datetime(2026, 12, 9, 14, 0, tzinfo=orchestrate.IST)
        yt = MagicMock()
        yt.channels.return_value.list.return_value.execute.return_value = {
            "items": [{"contentDetails": {"relatedPlaylists": {"uploads": "UU_TEST"}}}]
        }
        yt.playlistItems.return_value.list.return_value.execute.return_value = {
            "items": [
                {"snippet": {"publishedAt": "2026-12-09T07:35:00Z"}},  # 13:05 IST Dec 9 -> YES
                {"snippet": {"publishedAt": "2026-12-08T18:35:00Z"}},  # 00:05 IST Dec 9 -> YES
                {"snippet": {"publishedAt": "2026-12-08T18:20:00Z"}},  # 23:50 IST Dec 8 -> NO
            ]
        }
        self.assertEqual(orchestrate.count_uploaded_today_ist(yt, now_ist=now_ist), 2)

    def test_thumbnail_4_retries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            thumb = Path(tmp) / "thumb.jpg"
            thumb.write_bytes(b"fake-jpg")

            yt = MagicMock()
            calls = {"n": 0}

            def flaky():
                calls["n"] += 1
                if calls["n"] < 5:
                    raise RuntimeError("transient")
                return {}

            yt.thumbnails.return_value.set.return_value.execute.side_effect = flaky
            orig_sleep = orchestrate.time.sleep
            orchestrate.time.sleep = lambda _: None
            try:
                ok = orchestrate.upload_thumbnail_with_retries(yt, "vid1", thumb, max_retries=4)
            finally:
                orchestrate.time.sleep = orig_sleep

            self.assertTrue(ok)
            self.assertEqual(calls["n"], 5)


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
        script_data = orchestrate.build_offline_mock_script(row_info)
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
        assert 45.0 <= dur <= 56.0, f"Unexpected audio duration {dur}s"

        print(f"[smoke] Running FULL {dur:.2f}s render.mjs (WORKERS=4, 1080x1920 @ 24fps)...")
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
        assert v_stream["r_frame_rate"] == "24/1"
        assert a_stream["codec_type"] == "audio"
        print(f"[smoke] FULL {dur:.2f}s MP4 + thumbnail built in {elapsed:.1f}s! Video={v_stream}")


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(OrchestratorTests)
    res = unittest.TextTestRunner(verbosity=2).run(suite)
    if not res.wasSuccessful():
        sys.exit(1)

    pdir = Path(os.getenv("SMOKE_PREVIEW_DIR")) if os.getenv("SMOKE_PREVIEW_DIR") else None
    run_full_length_pipeline_benchmark(preview_dir=pdir)
    print("[smoke] ALL TESTS PASSED.")
