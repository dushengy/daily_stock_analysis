# -*- coding: utf-8 -*-
"""Unit tests for src.repositories.stock_repo and src.repositories.analysis_repo."""
from __future__ import annotations

import unittest
from datetime import date
from unittest.mock import MagicMock, patch

import pandas as pd


class StockRepositoryTestCase(unittest.TestCase):
    """Tests for StockRepository delegation and error swallowing."""

    def setUp(self):
        from src.repositories.stock_repo import StockRepository

        self.db = MagicMock()
        self.repo = StockRepository(db_manager=self.db)

    def test_uses_singleton_when_db_manager_missing(self):
        from src.repositories.stock_repo import StockRepository

        with patch("src.repositories.stock_repo.DatabaseManager") as mock_db_cls:
            repo = StockRepository()

        self.assertIs(repo.db, mock_db_cls.get_instance.return_value)

    def test_get_latest_delegates(self):
        self.db.get_latest_data.return_value = ["row"]

        self.assertEqual(self.repo.get_latest("600519", days=3), ["row"])
        self.db.get_latest_data.assert_called_once_with("600519", 3)

    def test_get_latest_returns_empty_on_error(self):
        self.db.get_latest_data.side_effect = RuntimeError("boom")

        self.assertEqual(self.repo.get_latest("600519"), [])

    def test_get_range_delegates(self):
        start, end = date(2026, 4, 1), date(2026, 4, 18)
        self.db.get_data_range.return_value = ["row"]

        self.assertEqual(self.repo.get_range("600519", start, end), ["row"])
        self.db.get_data_range.assert_called_once_with("600519", start, end)

    def test_get_range_returns_empty_on_error(self):
        self.db.get_data_range.side_effect = RuntimeError("boom")

        self.assertEqual(self.repo.get_range("600519", date(2026, 4, 1), date(2026, 4, 18)), [])

    def test_save_dataframe_delegates(self):
        df = pd.DataFrame({"close": [1.0]})
        self.db.save_daily_data.return_value = 1

        self.assertEqual(self.repo.save_dataframe(df, "600519", data_source="akshare"), 1)
        self.db.save_daily_data.assert_called_once_with(df, "600519", "akshare")

    def test_save_dataframe_returns_zero_on_error(self):
        self.db.save_daily_data.side_effect = RuntimeError("boom")

        self.assertEqual(self.repo.save_dataframe(pd.DataFrame(), "600519"), 0)

    def test_has_today_data_delegates(self):
        self.db.has_today_data.return_value = True

        self.assertTrue(self.repo.has_today_data("600519", date(2026, 4, 18)))
        self.db.has_today_data.assert_called_once_with("600519", date(2026, 4, 18))

    def test_has_today_data_false_on_error(self):
        self.db.has_today_data.side_effect = RuntimeError("boom")

        self.assertFalse(self.repo.has_today_data("600519"))

    def test_get_analysis_context_delegates(self):
        self.db.get_analysis_context.return_value = {"code": "600519"}

        self.assertEqual(self.repo.get_analysis_context("600519"), {"code": "600519"})
        self.db.get_analysis_context.assert_called_once_with("600519", None)

    def test_get_analysis_context_none_on_error(self):
        self.db.get_analysis_context.side_effect = RuntimeError("boom")

        self.assertIsNone(self.repo.get_analysis_context("600519"))


class StockRepositorySessionQueryTestCase(unittest.TestCase):
    """Tests for the session-based helpers using a real in-memory database."""

    def setUp(self):
        from src.repositories.stock_repo import StockRepository
        from src.storage import DatabaseManager

        DatabaseManager.reset_instance()
        self.db = DatabaseManager(db_url="sqlite:///:memory:")
        self.addCleanup(DatabaseManager.reset_instance)
        self.repo = StockRepository(db_manager=self.db)
        df = pd.DataFrame(
            [
                {
                    "date": d,
                    "open": 10.0,
                    "high": 11.0,
                    "low": 9.0,
                    "close": close,
                    "volume": 100.0,
                }
                for d, close in [
                    (date(2026, 4, 14), 10.0),
                    (date(2026, 4, 15), 10.5),
                    (date(2026, 4, 16), 11.0),
                    (date(2026, 4, 17), 11.5),
                ]
            ]
        )
        self.db.save_daily_data(df, "600519", "test")

    def test_get_start_daily_exact_date(self):
        row = self.repo.get_start_daily(code="600519", analysis_date=date(2026, 4, 15))

        self.assertIsNotNone(row)
        self.assertEqual(row.date, date(2026, 4, 15))

    def test_get_start_daily_falls_back_to_previous_date(self):
        row = self.repo.get_start_daily(code="600519", analysis_date=date(2026, 4, 18))

        self.assertEqual(row.date, date(2026, 4, 17))

    def test_get_start_daily_none_before_first_bar(self):
        self.assertIsNone(self.repo.get_start_daily(code="600519", analysis_date=date(2026, 4, 1)))

    def test_get_forward_bars_respects_window(self):
        rows = self.repo.get_forward_bars(code="600519", analysis_date=date(2026, 4, 14), eval_window_days=2)

        self.assertEqual([r.date for r in rows], [date(2026, 4, 15), date(2026, 4, 16)])

    def test_get_forward_bars_empty_after_last_bar(self):
        rows = self.repo.get_forward_bars(code="600519", analysis_date=date(2026, 4, 17), eval_window_days=5)

        self.assertEqual(rows, [])


class AnalysisRepositoryTestCase(unittest.TestCase):
    """Tests for AnalysisRepository delegation and error swallowing."""

    def setUp(self):
        from src.repositories.analysis_repo import AnalysisRepository

        self.db = MagicMock()
        self.repo = AnalysisRepository(db_manager=self.db)

    def test_uses_singleton_when_db_manager_missing(self):
        from src.repositories.analysis_repo import AnalysisRepository

        with patch("src.repositories.analysis_repo.DatabaseManager") as mock_db_cls:
            repo = AnalysisRepository()

        self.assertIs(repo.db, mock_db_cls.get_instance.return_value)

    def test_get_by_query_id_returns_first_record(self):
        self.db.get_analysis_history.return_value = ["record"]

        self.assertEqual(self.repo.get_by_query_id("q1"), "record")
        self.db.get_analysis_history.assert_called_once_with(query_id="q1", limit=1)

    def test_get_by_query_id_none_when_empty(self):
        self.db.get_analysis_history.return_value = []

        self.assertIsNone(self.repo.get_by_query_id("q1"))

    def test_get_by_query_id_none_on_error(self):
        self.db.get_analysis_history.side_effect = RuntimeError("boom")

        self.assertIsNone(self.repo.get_by_query_id("q1"))

    def test_get_list_delegates(self):
        self.db.get_analysis_history.return_value = ["a"]

        self.assertEqual(self.repo.get_list(code="600519", days=7, limit=5), ["a"])
        self.db.get_analysis_history.assert_called_once_with(code="600519", days=7, limit=5)

    def test_get_list_returns_empty_on_error(self):
        self.db.get_analysis_history.side_effect = RuntimeError("boom")

        self.assertEqual(self.repo.get_list(), [])

    def test_save_delegates(self):
        self.db.save_analysis_history.return_value = 1
        result_obj = MagicMock()

        saved = self.repo.save(
            result=result_obj,
            query_id="q1",
            report_type="full",
            news_content="news",
            context_snapshot={"k": "v"},
        )

        self.assertEqual(saved, 1)
        self.db.save_analysis_history.assert_called_once_with(
            result=result_obj,
            query_id="q1",
            report_type="full",
            news_content="news",
            context_snapshot={"k": "v"},
        )

    def test_save_returns_zero_on_error(self):
        self.db.save_analysis_history.side_effect = RuntimeError("boom")

        self.assertEqual(self.repo.save(result=MagicMock(), query_id="q1", report_type="full"), 0)

    def test_count_by_code_counts_records(self):
        self.db.get_analysis_history.return_value = ["a", "b", "c"]

        self.assertEqual(self.repo.count_by_code("600519", days=7), 3)
        self.db.get_analysis_history.assert_called_once_with(code="600519", days=7, limit=1000)

    def test_count_by_code_zero_on_error(self):
        self.db.get_analysis_history.side_effect = RuntimeError("boom")

        self.assertEqual(self.repo.count_by_code("600519"), 0)


if __name__ == "__main__":
    unittest.main()
