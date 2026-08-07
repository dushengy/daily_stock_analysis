# -*- coding: utf-8 -*-
"""Unit tests for src.services.stock_service (quote / history service layer)."""
from __future__ import annotations

import unittest
from dataclasses import dataclass
from typing import Optional
from unittest.mock import MagicMock, patch

import pandas as pd


@dataclass
class _Quote:
    code: str = "600519"
    name: str = "贵州茅台"
    price: float = 1700.0
    change_amount: float = 10.0
    change_pct: float = 0.59
    open_price: float = 1690.0
    high: float = 1710.0
    low: float = 1685.0
    pre_close: float = 1690.0
    volume: float = 12345.0
    amount: Optional[float] = 6789.0


def _make_service():
    from src.services.stock_service import StockService

    with patch("src.services.stock_service.StockRepository"):
        return StockService()


class GetRealtimeQuoteTestCase(unittest.TestCase):
    """Tests for StockService.get_realtime_quote."""

    @patch("data_provider.base.DataFetcherManager")
    def test_maps_unified_quote_fields(self, mock_manager_cls):
        mock_manager_cls.return_value.get_realtime_quote.return_value = _Quote()

        result = _make_service().get_realtime_quote("600519")

        self.assertEqual(result["stock_code"], "600519")
        self.assertEqual(result["stock_name"], "贵州茅台")
        self.assertEqual(result["current_price"], 1700.0)
        self.assertEqual(result["change"], 10.0)
        self.assertEqual(result["change_percent"], 0.59)
        self.assertEqual(result["open"], 1690.0)
        self.assertEqual(result["prev_close"], 1690.0)
        self.assertIn("update_time", result)

    @patch("data_provider.base.DataFetcherManager")
    def test_missing_price_falls_back_to_zero(self, mock_manager_cls):
        mock_manager_cls.return_value.get_realtime_quote.return_value = _Quote(price=None)

        result = _make_service().get_realtime_quote("600519")

        self.assertEqual(result["current_price"], 0.0)

    @patch("data_provider.base.DataFetcherManager")
    def test_returns_none_when_quote_missing(self, mock_manager_cls):
        mock_manager_cls.return_value.get_realtime_quote.return_value = None

        self.assertIsNone(_make_service().get_realtime_quote("600519"))

    @patch("data_provider.base.DataFetcherManager")
    def test_returns_none_on_fetch_error(self, mock_manager_cls):
        mock_manager_cls.return_value.get_realtime_quote.side_effect = RuntimeError("boom")

        self.assertIsNone(_make_service().get_realtime_quote("600519"))

    def test_placeholder_quote_shape(self):
        result = _make_service()._get_placeholder_quote("600519")

        self.assertEqual(result["stock_code"], "600519")
        self.assertEqual(result["current_price"], 0.0)
        self.assertIsNone(result["change"])
        self.assertIn("update_time", result)


class GetHistoryDataTestCase(unittest.TestCase):
    """Tests for StockService.get_history_data."""

    @staticmethod
    def _df():
        return pd.DataFrame(
            [
                {
                    "date": pd.Timestamp("2026-04-17"),
                    "open": 10.0,
                    "high": 11.0,
                    "low": 9.5,
                    "close": 10.5,
                    "volume": 100.0,
                    "amount": 1050.0,
                    "pct_chg": 1.2,
                },
                {
                    "date": "2026-04-18",
                    "open": 10.5,
                    "high": 11.5,
                    "low": 10.0,
                    "close": 11.0,
                    "volume": 0,
                    "amount": 0,
                    "pct_chg": 0,
                },
            ]
        )

    def test_rejects_non_daily_period(self):
        with self.assertRaises(ValueError):
            _make_service().get_history_data("600519", period="weekly")

    @patch("data_provider.base.DataFetcherManager")
    def test_converts_rows_and_date_formats(self, mock_manager_cls):
        manager = mock_manager_cls.return_value
        manager.get_daily_data.return_value = (self._df(), "eastmoney")
        manager.get_stock_name.return_value = "贵州茅台"

        result = _make_service().get_history_data("600519", days=2)

        self.assertEqual(result["stock_name"], "贵州茅台")
        self.assertEqual(result["period"], "daily")
        self.assertEqual([r["date"] for r in result["data"]], ["2026-04-17", "2026-04-18"])
        self.assertEqual(result["data"][0]["close"], 10.5)
        self.assertEqual(result["data"][0]["volume"], 100.0)
        # Falsy volume/amount/pct_chg are normalised to None
        self.assertIsNone(result["data"][1]["volume"])
        self.assertIsNone(result["data"][1]["amount"])
        self.assertIsNone(result["data"][1]["change_percent"])
        manager.get_daily_data.assert_called_once_with("600519", days=2)

    @patch("data_provider.base.DataFetcherManager")
    def test_empty_dataframe_returns_empty_data(self, mock_manager_cls):
        mock_manager_cls.return_value.get_daily_data.return_value = (pd.DataFrame(), "eastmoney")

        result = _make_service().get_history_data("600519")

        self.assertEqual(result, {"stock_code": "600519", "period": "daily", "data": []})

    @patch("data_provider.base.DataFetcherManager")
    def test_none_dataframe_returns_empty_data(self, mock_manager_cls):
        mock_manager_cls.return_value.get_daily_data.return_value = (None, None)

        result = _make_service().get_history_data("600519")

        self.assertEqual(result["data"], [])

    @patch("data_provider.base.DataFetcherManager")
    def test_fetch_error_returns_empty_data(self, mock_manager_cls):
        mock_manager_cls.return_value.get_daily_data.side_effect = RuntimeError("boom")

        result = _make_service().get_history_data("600519")

        self.assertEqual(result["data"], [])

    def test_uses_stock_repository(self):
        from src.services.stock_service import StockService

        with patch("src.services.stock_service.StockRepository") as mock_repo_cls:
            service = StockService()

        self.assertIs(service.repo, mock_repo_cls.return_value)
        self.assertIsInstance(service.repo, MagicMock)


if __name__ == "__main__":
    unittest.main()
