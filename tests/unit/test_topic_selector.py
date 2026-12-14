"""
Unit tests for TopicSelector stage.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pipeline.config import PipelineConfig
from pipeline.models import TopicRow
from pipeline.stages.topic_selector import (
    TopicSelector,
    fetch_target_topic_row,
    count_uploaded_today_ist,
    col_to_a1,
    TopicSelectorError,
)


class TestColToA1:
    def test_single_letters(self):
        assert col_to_a1(0) == "A"
        assert col_to_a1(25) == "Z"

    def test_double_letters(self):
        assert col_to_a1(26) == "AA"
        assert col_to_a1(51) == "AZ"
        assert col_to_a1(52) == "BA"


class TestCountUploadedTodayIST:
    def test_empty_entries(self):
        assert count_uploaded_today_ist([], "2026-12-13") == 0

    def test_counts_ist_today(self):
        entries = [
            {"video_id": "abc", "published_at_ist": "2026-12-13 10:00:00 IST", "dry_run": False},
            {"video_id": "def", "published_at_ist": "2026-12-13 15:30:00 IST", "dry_run": False},
        ]
        assert count_uploaded_today_ist(entries, "2026-12-13") == 2

    def test_excludes_yesterday(self):
        entries = [
            {"video_id": "abc", "published_at_ist": "2026-12-12 23:59:00 IST", "dry_run": False},
        ]
        assert count_uploaded_today_ist(entries, "2026-12-13") == 0

    def test_excludes_dry_run(self):
        entries = [
            {"video_id": "abc", "published_at_ist": "2026-12-13 10:00:00 IST", "dry_run": True},
        ]
        assert count_uploaded_today_ist(entries, "2026-12-13") == 0

    def test_fallback_to_utc(self):
        entries = [
            {"video_id": "abc", "published_at_utc": "2026-12-13T04:30:00Z", "dry_run": False},
        ]
        assert count_uploaded_today_ist(entries, "2026-12-13") == 1


class TestFetchTargetTopicRow:
    @pytest.fixture
    def mock_sheets_service(self):
        mock = MagicMock()
        mock.spreadsheets.return_value.values.return_value.get.return_value.execute.return_value = {
            "values": [
                ["Sr. No.", "Case Name", "Year", "Category / Region", "Core Mystery / Operation", "Key Twist & Verified Outcome", "Video Hook / Angle", "Status"],
                ["1", "Operation Northwoods", "1962", "Geopolitics / Cold War USA", "False flag memos", "JFK rejected", "Memo refused", "Published"],
                ["2", "The Somerton Man", "1948", "Unsolved Mysteries / Australia", "Body on beach", "DNA ID 2022", "Dead spy code", "Pending"],
                ["3", "Dyatlov Pass", "1959", "Dark History / USSR", "Sliced tent", "2021 avalanche", "Cut from inside", "Pending"],
            ]
        }
        return mock

    def test_selects_first_pending(self, mock_sheets_service):
        row = fetch_target_topic_row(mock_sheets_service, "sheet-id", "", "Shorts Topics")
        assert row.sr_no == "2"
        assert row.topic == "The Somerton Man"
        assert row.status == "Pending"

    def test_override_sr_no(self, mock_sheets_service):
        row = fetch_target_topic_row(mock_sheets_service, "sheet-id", "1", "Shorts Topics")
        assert row.sr_no == "1"
        assert row.topic == "Operation Northwoods"

    def test_raises_on_no_match(self, mock_sheets_service):
        with pytest.raises(TopicSelectorError):
            fetch_target_topic_row(mock_sheets_service, "sheet-id", "999", "Shorts Topics")

    def test_raises_on_no_pending(self, mock_sheets_service):
        # All published
        mock_sheets_service.spreadsheets.return_value.values.return_value.get.return_value.execute.return_value = {
            "values": [
                ["Sr. No.", "Case Name", "Status"],
                ["1", "Test", "Published"],
            ]
        }
        with pytest.raises(TopicSelectorError):
            fetch_target_topic_row(mock_sheets_service, "sheet-id", "", "Shorts Topics")


class TestTopicSelector:
    @pytest.fixture
    def config(self):
        return PipelineConfig(
            google_service_account_json='{"type": "service_account"}',
            shorts_sheet_id="test-sheet-id",
            dry_run=True,
        )

    def test_validate_input_missing_sheet_id(self):
        config = PipelineConfig(google_service_account_json="{}", dry_run=True)
        selector = TopicSelector(config)
        ok, err = selector.validate_input()
        assert not ok
        assert "SHORTS_SHEET_ID" in err

    def test_validate_input_missing_service_account(self):
        config = PipelineConfig(shorts_sheet_id="test", dry_run=True)
        selector = TopicSelector(config)
        ok, err = selector.validate_input()
        assert not ok
        assert "GOOGLE_SERVICE_ACCOUNT_JSON" in err

    def test_validate_input_ok(self, config):
        selector = TopicSelector(config)
        ok, err = selector.validate_input()
        assert ok
        assert err is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])