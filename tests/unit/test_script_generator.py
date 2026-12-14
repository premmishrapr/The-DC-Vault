"""
Unit tests for ScriptGenerator stage.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pipeline.config import PipelineConfig
from pipeline.models import TopicRow, ScriptData
from pipeline.stages.script_generator import (
    ScriptGenerator,
    build_fallback_script,
    validate_and_normalize_script,
    ScriptGeneratorError,
)


class TestValidateAndNormalizeScript:
    def test_validates_minimum_lines_and_words(self):
        parsed = {
            "case_id": "TRF-001",
            "topic": "Test Topic",
            "category": "History",
            "year": "2020",
            "lines": [
                {"text": "Line one with enough words here for the minimum word count requirement now", "display": "Line one"},
                {"text": "Line two with enough words here for the minimum word count requirement now", "display": "Line two"},
                {"text": "Line three with enough words here for the minimum word count requirement now", "display": "Line three"},
                {"text": "Line four with enough words here for the minimum word count requirement now", "display": "Line four"},
                {"text": "Line five with enough words here for the minimum word count requirement now", "display": "Line five"},
            ],
            "shots": [
                {"lineIndex": 0, "preset": "mapStrike", "headline": "HEADLINE", "visual_prompt": "Scene"},
                {"lineIndex": 1, "preset": "dossierOpen", "headline": "HEADLINE", "visual_prompt": "Scene"},
                {"lineIndex": 2, "preset": "evidenceSplit", "headline": "HEADLINE", "visual_prompt": "Scene"},
                {"lineIndex": 3, "preset": "timelineShift", "headline": "HEADLINE", "visual_prompt": "Scene"},
                {"lineIndex": 4, "preset": "verdictStamp", "headline": "HEADLINE", "visual_prompt": "Scene"},
            ],
        }
        row = TopicRow(sheet_id="", tab_name="", row_number=1, sr_no="1", topic="Test Topic")
        result = validate_and_normalize_script(parsed, row)
        assert isinstance(result, ScriptData)
        assert len(result.lines) == 5
        assert result.word_count >= 65

    def test_rejects_too_few_lines(self):
        parsed = {
            "case_id": "TRF-001",
            "topic": "Test",
            "category": "History",
            "year": "2020",
            "lines": [{"text": "Short", "display": "Short"}] * 3,
            "shots": [],
        }
        row = TopicRow(sheet_id="", tab_name="", row_number=1, sr_no="1", topic="Test")
        with pytest.raises(ValueError, match="too short"):
            validate_and_normalize_script(parsed, row)

    def test_rejects_too_few_words(self):
        parsed = {
            "case_id": "TRF-001",
            "topic": "Test",
            "category": "History",
            "year": "2020",
            "lines": [{"text": "Hi", "display": "Hi"}] * 5,
            "shots": [{"lineIndex": i, "preset": "mapStrike", "headline": "H", "visual_prompt": "S"} for i in range(5)],
        }
        row = TopicRow(sheet_id="", tab_name="", row_number=1, sr_no="1", topic="Test")
        with pytest.raises(ValueError, match="too short"):
            validate_and_normalize_script(parsed, row)

    def test_deduplicates_consecutive_presets(self):
        parsed = {
            "case_id": "TRF-001",
            "topic": "Test",
            "category": "History",
            "year": "2020",
            "lines": [{"text": "Line " + "word " * 15 + str(i), "display": "Line"} for i in range(5)],
            "shots": [
                {"lineIndex": 0, "preset": "mapStrike", "headline": "H", "visual_prompt": "S"},
                {"lineIndex": 1, "preset": "mapStrike", "headline": "H", "visual_prompt": "S"},  # duplicate
                {"lineIndex": 2, "preset": "dossierOpen", "headline": "H", "visual_prompt": "S"},
                {"lineIndex": 3, "preset": "dossierOpen", "headline": "H", "visual_prompt": "S"},  # duplicate
                {"lineIndex": 4, "preset": "verdictStamp", "headline": "H", "visual_prompt": "S"},
            ],
        }
        row = TopicRow(sheet_id="", tab_name="", row_number=1, sr_no="1", topic="Test")
        result = validate_and_normalize_script(parsed, row)
        presets = [s.preset for s in result.shots]
        # No consecutive duplicates
        for i in range(1, len(presets)):
            assert presets[i] != presets[i - 1]


class TestBuildFallbackScript:
    def test_generates_complete_script(self):
        row = TopicRow(
            sheet_id="",
            tab_name="",
            row_number=1,
            sr_no="1",
            topic="Operation Northwoods",
            category="Geopolitics / Cold War USA",
            year="1962",
            mystery="False flag proposals",
            twist="JFK rejected",
            hook="The memo JFK refused",
        )
        result = build_fallback_script(row)
        assert isinstance(result, ScriptData)
        assert len(result.lines) == 5
        assert result.word_count >= 65
        assert len(result.shots) == 5
        assert all(s.preset in {"mapStrike", "dossierOpen", "evidenceSplit", "timelineShift", "verdictStamp"} for s in result.shots)
        assert result.case_id == "TRF-001"


class TestScriptGenerator:
    @pytest.fixture
    def config(self):
        return PipelineConfig(
            gemini_api_key="test-key",
            gemini_models="gemini-2.5-flash",
            dry_run=True,
        )

    def test_validate_input_ok(self, config):
        row = TopicRow(sheet_id="", tab_name="", row_number=1, sr_no="1", topic="Test")
        generator = ScriptGenerator(config)
        ok, err = generator.validate_input(row)
        assert ok
        assert err is None

    def test_validate_input_missing_topic(self, config):
        row = TopicRow(sheet_id="", tab_name="", row_number=1, sr_no="1", topic="")
        generator = ScriptGenerator(config)
        ok, err = generator.validate_input(row)
        assert not ok
        assert "topic" in err.lower()

    def test_validate_input_missing_sr_no(self, config):
        row = TopicRow(sheet_id="", tab_name="", row_number=1, sr_no="", topic="Test")
        generator = ScriptGenerator(config)
        ok, err = generator.validate_input(row)
        assert not ok
        assert "sr_no" in err.lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])