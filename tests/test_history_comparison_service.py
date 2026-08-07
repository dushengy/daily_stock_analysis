# -*- coding: utf-8 -*-
"""Unit tests for src.services.history_comparison_service (report signal history)."""
from __future__ import annotations

import unittest
from datetime import datetime
from unittest.mock import MagicMock, patch


class _Record:
    def __init__(self, query_id="q1", created_at=datetime(2026, 4, 18, 9, 30)):
        self.created_at = created_at
        self.query_id = query_id
        self.sentiment_score = 60
        self.operation_advice = "持有"
        self.trend_prediction = "震荡"


class RecordToSignalTestCase(unittest.TestCase):
    """Tests for _record_to_signal."""

    def test_converts_record(self):
        from src.services.history_comparison_service import _record_to_signal

        sig = _record_to_signal(_Record())

        self.assertEqual(sig["query_id"], "q1")
        self.assertEqual(sig["created_at"], "2026-04-18T09:30:00")
        self.assertEqual(sig["sentiment_score"], 60)
        self.assertEqual(sig["operation_advice"], "持有")
        self.assertEqual(sig["trend_prediction"], "震荡")

    def test_null_created_at(self):
        from src.services.history_comparison_service import _record_to_signal

        self.assertIsNone(_record_to_signal(_Record(created_at=None))["created_at"])

    def test_returns_none_on_broken_record(self):
        from src.services.history_comparison_service import _record_to_signal

        broken = MagicMock()
        type(broken).created_at = property(lambda self: (_ for _ in ()).throw(ValueError("bad")))

        self.assertIsNone(_record_to_signal(broken))


class GetSignalChangesTestCase(unittest.TestCase):
    """Tests for get_signal_changes."""

    @patch("src.services.history_comparison_service.DatabaseManager")
    def test_queries_with_exclusion_and_limit(self, mock_db_cls):
        from src.services.history_comparison_service import get_signal_changes

        db = mock_db_cls.get_instance.return_value
        db.get_analysis_history.return_value = [_Record("q1"), _Record("q2")]

        signals = get_signal_changes("600519", limit=3, exclude_query_id="current")

        self.assertEqual([s["query_id"] for s in signals], ["q1", "q2"])
        db.get_analysis_history.assert_called_once_with(
            code="600519", days=90, limit=3, exclude_query_id="current"
        )

    @patch("src.services.history_comparison_service.DatabaseManager")
    def test_drops_unparsable_records(self, mock_db_cls):
        from src.services.history_comparison_service import get_signal_changes

        broken = MagicMock()
        type(broken).created_at = property(lambda self: (_ for _ in ()).throw(ValueError("bad")))
        mock_db_cls.get_instance.return_value.get_analysis_history.return_value = [broken, _Record("ok")]

        signals = get_signal_changes("600519")

        self.assertEqual([s["query_id"] for s in signals], ["ok"])

    @patch("src.services.history_comparison_service.DatabaseManager")
    def test_no_records(self, mock_db_cls):
        from src.services.history_comparison_service import get_signal_changes

        mock_db_cls.get_instance.return_value.get_analysis_history.return_value = []

        self.assertEqual(get_signal_changes("600519"), [])


class GetSignalChangesBatchTestCase(unittest.TestCase):
    """Tests for get_signal_changes_batch."""

    @patch("src.services.history_comparison_service.DatabaseManager")
    def test_per_code_exclusion_map(self, mock_db_cls):
        from src.services.history_comparison_service import get_signal_changes_batch

        db = mock_db_cls.get_instance.return_value
        db.get_analysis_history.side_effect = lambda code, days, limit, exclude_query_id: (
            [_Record(f"{code}-1")] if code == "600519" else []
        )

        result = get_signal_changes_batch(["600519", "000001"], limit=2, exclude_query_ids={"600519": "cur"})

        self.assertEqual([s["query_id"] for s in result["600519"]], ["600519-1"])
        self.assertEqual(result["000001"], [])
        excludes = {c.kwargs["code"]: c.kwargs["exclude_query_id"] for c in db.get_analysis_history.call_args_list}
        self.assertEqual(excludes, {"600519": "cur", "000001": None})

    @patch("src.services.history_comparison_service.DatabaseManager")
    def test_keys_present_for_all_codes_without_exclusions(self, mock_db_cls):
        from src.services.history_comparison_service import get_signal_changes_batch

        mock_db_cls.get_instance.return_value.get_analysis_history.return_value = []

        result = get_signal_changes_batch(["600519", "000001"])

        self.assertEqual(set(result), {"600519", "000001"})

    @patch("src.services.history_comparison_service.DatabaseManager")
    def test_empty_codes_skips_db_calls(self, mock_db_cls):
        from src.services.history_comparison_service import get_signal_changes_batch

        db = mock_db_cls.get_instance.return_value

        self.assertEqual(get_signal_changes_batch([]), {})
        db.get_analysis_history.assert_not_called()


if __name__ == "__main__":
    unittest.main()
