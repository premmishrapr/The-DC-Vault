"""
Unit tests for Publisher stage.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pipeline.config import PipelineConfig
from pipeline.models import TopicRow, UploadResult, PublishedRecord
from pipeline.stages.publisher import Publisher, PublisherError, update_sheet_published, load_published_log, save_published_log


class TestPublisher:
    @pytest.fixture
    def config(self, tmp_path):
        return PipelineConfig(
            google_service_account_json='{"type": "service_account"}',
            shorts_sheet_id="test-sheet-id",
            published_path=tmp_path / "published.json",
            dry_run=False,
        )

    @pytest.fixture
    def topic_row(self):
        return TopicRow(
            sheet_id="test-sheet-id",
            tab_name="Shorts Topics",
            row_number=3,
            sr_no="2",
            topic="The Somerton Man",
            category="Mystery",
            year="1948",
            cols={"status": 7, "video_id": 8, "video_url": 9, "published_at": 10},
        )

    @pytest.fixture
    def upload_result(self):
        return UploadResult(
            video_id="abc123",
            url="https://www.youtube.com/shorts/abc123",
            privacy_status="public",
            uploaded_at_utc="2026-12-13T04:30:00Z",
            uploaded_at_ist="2026-12-13 10:00:00 IST",
        )

    def test_validate_input_ok(self, config, topic_row, upload_result):
        publisher = Publisher(config)
        ok, err = publisher.validate_input(topic_row, upload_result)
        assert ok
        assert err is None

    def test_validate_input_missing_sheet_id(self, config, upload_result):
        topic = TopicRow(sheet_id="", tab_name="", row_number=1, sr_no="1", topic="Test")
        publisher = Publisher(config)
        ok, err = publisher.validate_input(topic, upload_result)
        assert not ok
        assert "sheet_id" in err.lower()

    def test_validate_input_missing_video_id(self, config, topic_row):
        upload = UploadResult(video_id="", url="", privacy_status="public", uploaded_at_utc="", uploaded_at_ist="")
        publisher = Publisher(config)
        ok, err = publisher.validate_input(topic_row, upload)
        assert not ok
        assert "video_id" in err.lower()

    def test_validate_input_skips_in_dry_run(self, config, topic_row, upload_result):
        config.dry_run = True
        publisher = Publisher(config)
        ok, err = publisher.validate_input(topic_row, upload_result)
        assert not ok
        assert "dry_run" in err.lower()

    def test_run_dry_run_returns_record(self, config, topic_row, upload_result):
        config.dry_run = True
        publisher = Publisher(config)
        record = publisher.run(topic_row, upload_result, dry_run=True)
        assert isinstance(record, PublishedRecord)
        assert record.dry_run is True
        assert record.video_id == "abc123"

    def test_load_published_log_empty(self, tmp_path):
        path = tmp_path / "published.json"
        assert load_published_log(path) == []

    def test_load_published_log_existing(self, tmp_path):
        path = tmp_path / "published.json"
        path.write_text(json.dumps([{"sr_no": "1", "video_id": "abc"}]))
        result = load_published_log(path)
        assert len(result) == 1
        assert result[0]["sr_no"] == "1"

    def test_save_published_log(self, tmp_path):
        path = tmp_path / "published.json"
        entries = [{"sr_no": "1", "video_id": "abc"}]
        save_published_log(path, entries)
        loaded = load_published_log(path)
        assert loaded == entries

    @patch("pipeline.stages.publisher.build")
    @patch("pipeline.stages.publisher.service_account.Credentials.from_service_account_info")
    def test_update_sheet_published(self, mock_creds, mock_build, config, topic_row, upload_result):
        mock_service = MagicMock()
        mock_build.return_value = mock_service
        mock_creds.return_value = MagicMock()

        update_sheet_published(
            sheets_svc=mock_service,
            row_info=topic_row,
            video_id=upload_result.video_id,
            published_at_ist=upload_result.uploaded_at_ist,
        )

        # Verify batchUpdate was called
        mock_service.spreadsheets.return_value.values.return_value.batchUpdate.assert_called_once()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])