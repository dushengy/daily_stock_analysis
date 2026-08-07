# -*- coding: utf-8 -*-
"""Unit tests for src.agent.tools.analysis_tools (agent-callable analysis tools)."""
from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

import pandas as pd


def _make_df(closes, volumes=None, dates=None, wick=0.5):
    n = len(closes)
    volumes = volumes if volumes is not None else [1000.0] * n
    dates = dates or pd.date_range("2026-01-01", periods=n, freq="D")
    return pd.DataFrame(
        {
            "date": dates,
            "open": [c - wick * 0.4 for c in closes],
            "high": [c + wick for c in closes],
            "low": [c - wick for c in closes],
            "close": closes,
            "volume": volumes,
        }
    )


class AnalyzeTrendToolTestCase(unittest.TestCase):
    """Tests for _handle_analyze_trend."""

    def test_requires_stock_code(self):
        from src.agent.tools.analysis_tools import _handle_analyze_trend

        self.assertIn("error", _handle_analyze_trend("  "))

    @patch("src.services.history_loader.load_history_df")
    def test_error_when_no_history(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_analyze_trend

        mock_load.return_value = (None, "none")

        self.assertIn("error", _handle_analyze_trend("600519"))

    @patch("src.services.history_loader.load_history_df")
    def test_error_when_history_too_short(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_analyze_trend

        mock_load.return_value = (_make_df([10.0 + i * 0.1 for i in range(10)]), "db_cache")

        result = _handle_analyze_trend("600519")

        self.assertIn("need >= 20 days", result["error"])

    @patch("src.services.history_loader.load_history_df")
    def test_returns_flattened_trend_result(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_analyze_trend

        mock_load.return_value = (_make_df([10.0 + i * 0.2 for i in range(70)]), "db_cache")

        result = _handle_analyze_trend("600519")

        self.assertEqual(result["code"], "600519")
        for key in (
            "trend_status",
            "ma_alignment",
            "ma5",
            "ma20",
            "bias_ma5",
            "volume_status",
            "macd_status",
            "rsi_status",
            "buy_signal",
            "signal_score",
        ):
            self.assertIn(key, result)
        self.assertIsInstance(result["signal_reasons"], list)

    @patch("src.services.history_loader.load_history_df")
    def test_error_when_analyzer_raises(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_analyze_trend

        mock_load.return_value = (_make_df([10.0 + i * 0.2 for i in range(30)]), "db_cache")
        analyzer = MagicMock()
        analyzer.analyze.side_effect = RuntimeError("boom")

        with patch("src.stock_analyzer.StockTrendAnalyzer", return_value=analyzer):
            result = _handle_analyze_trend("600519")

        self.assertIn("Trend analysis failed", result["error"])


class CalculateMaToolTestCase(unittest.TestCase):
    """Tests for _handle_calculate_ma."""

    @patch("src.services.history_loader.load_history_df")
    def test_error_when_no_history(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_calculate_ma

        mock_load.return_value = (pd.DataFrame(), "none")

        self.assertIn("error", _handle_calculate_ma("600519"))

    @patch("src.services.history_loader.load_history_df")
    def test_custom_periods_and_bullish_alignment(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_calculate_ma

        mock_load.return_value = (_make_df([10.0 + i for i in range(30)]), "db_cache")

        result = _handle_calculate_ma("600519", periods="5,10")

        self.assertEqual(set(result["ma"]), {"ma5", "ma10"})
        self.assertEqual(result["above_ma_count"], 2)
        self.assertEqual(result["ma_alignment"], "多头排列")
        self.assertEqual(result["current_price"], 39.0)
        self.assertEqual(result["data_points"], 30)
        mock_load.assert_called_once_with("600519", days=120)

    @patch("src.services.history_loader.load_history_df")
    def test_bearish_alignment(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_calculate_ma

        mock_load.return_value = (_make_df([50.0 - i for i in range(30)]), "db_cache")

        result = _handle_calculate_ma("600519", periods="5,10")

        self.assertEqual(result["above_ma_count"], 0)
        self.assertEqual(result["ma_alignment"], "空头排列")

    @patch("src.services.history_loader.load_history_df")
    def test_default_periods_mark_unavailable_as_none(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_calculate_ma

        mock_load.return_value = (_make_df([10.0 + i * 0.1 for i in range(25)]), "db_cache")

        result = _handle_calculate_ma("600519")

        self.assertIsNone(result["ma"]["ma60"])
        self.assertIsNone(result["ma"]["ma250"])
        self.assertIsNotNone(result["ma"]["ma20"])
        self.assertEqual(result["total_ma_count"], 3)

    @patch("src.services.history_loader.load_history_df")
    def test_invalid_periods_string_falls_back_to_defaults(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_calculate_ma

        mock_load.return_value = (_make_df([10.0 + i * 0.1 for i in range(30)]), "db_cache")

        result = _handle_calculate_ma("600519", periods="abc,,")

        self.assertEqual(len(result["ma"]), 7)

    @patch("src.services.history_loader.load_history_df")
    def test_days_argument_forwarded(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_calculate_ma

        mock_load.return_value = (_make_df([10.0] * 30), "db_cache")

        _handle_calculate_ma("600519", periods="5", days=45)

        mock_load.assert_called_once_with("600519", days=45)


class VolumeAnalysisToolTestCase(unittest.TestCase):
    """Tests for _handle_get_volume_analysis."""

    @patch("src.services.history_loader.load_history_df")
    def test_error_when_no_history(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_get_volume_analysis

        mock_load.return_value = (None, "none")

        self.assertIn("error", _handle_get_volume_analysis("600519"))

    @patch("src.services.history_loader.load_history_df")
    def test_error_when_too_few_days(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_get_volume_analysis

        mock_load.return_value = (_make_df([10.0, 10.1, 10.2]), "db_cache")

        self.assertIn("Insufficient data", _handle_get_volume_analysis("600519")["error"])

    @patch("src.services.history_loader.load_history_df")
    def test_expanding_volume_trend(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_get_volume_analysis

        volumes = [1000.0] * 15 + [5000.0] * 5
        mock_load.return_value = (_make_df([10.0 + i * 0.1 for i in range(20)], volumes=volumes), "db_cache")

        result = _handle_get_volume_analysis("600519", days=20)

        self.assertEqual(result["volume_trend"], "放量")
        self.assertGreater(result["volume_trend_pct"], 20)
        self.assertEqual(result["period_days"], 20)
        self.assertEqual(result["latest_volume"], 5000.0)
        mock_load.assert_called_once_with("600519", days=60)

    @patch("src.services.history_loader.load_history_df")
    def test_shrinking_volume_trend(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_get_volume_analysis

        volumes = [5000.0] * 15 + [500.0] * 5
        mock_load.return_value = (_make_df([10.0 - i * 0.1 for i in range(20)], volumes=volumes), "db_cache")

        result = _handle_get_volume_analysis("600519", days=20)

        self.assertEqual(result["volume_trend"], "缩量")
        self.assertLess(result["volume_trend_pct"], -20)

    @patch("src.services.history_loader.load_history_df")
    def test_insufficient_window_for_trend(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_get_volume_analysis

        mock_load.return_value = (_make_df([10.0, 10.1, 10.2, 10.3, 10.4, 10.5]), "db_cache")

        result = _handle_get_volume_analysis("600519", days=6)

        self.assertEqual(result["volume_trend"], "数据不足")
        self.assertEqual(result["volume_trend_pct"], 0)

    @patch("src.services.history_loader.load_history_df")
    def test_pattern_detects_bearish_divergence(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_get_volume_analysis

        closes = []
        volumes = []
        for i in range(20):
            if i % 2 == 0:
                closes.append(10.0 + i * 0.1)
                volumes.append(500.0)   # up days on low volume
            else:
                closes.append(9.0 + i * 0.1)
                volumes.append(5000.0)  # down days on high volume
        mock_load.return_value = (_make_df(closes, volumes=volumes), "db_cache")

        result = _handle_get_volume_analysis("600519", days=20)

        self.assertIn("背离", result["pattern"])


class AnalyzePatternToolTestCase(unittest.TestCase):
    """Tests for _handle_analyze_pattern."""

    @patch("src.services.history_loader.load_history_df")
    def test_error_when_no_history(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_analyze_pattern

        mock_load.return_value = (None, "none")

        self.assertIn("error", _handle_analyze_pattern("600519"))

    @patch("src.services.history_loader.load_history_df")
    def test_error_when_too_few_days(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_analyze_pattern

        mock_load.return_value = (_make_df([10.0] * 5), "db_cache")

        self.assertIn("Insufficient data", _handle_analyze_pattern("600519", days=5)["error"])

    @patch("src.services.history_loader.load_history_df")
    def test_detects_box_oscillation_on_flat_prices(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_analyze_pattern

        mock_load.return_value = (_make_df([10.0 + (i % 2) * 0.05 for i in range(30)], wick=0.02), "db_cache")

        result = _handle_analyze_pattern("600519", days=30)

        names = [p["pattern"] for p in result["patterns"]]
        self.assertIn("箱体震荡", names)
        self.assertEqual(result["patterns_count"], len(result["patterns"]))
        self.assertIn("箱体震荡", result["summary"])

    @patch("src.services.history_loader.load_history_df")
    def test_detects_volume_breakout(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_analyze_pattern

        closes = [10.0 + (i % 3) * 0.05 for i in range(29)] + [15.0]
        volumes = [1000.0] * 29 + [50000.0]
        mock_load.return_value = (_make_df(closes, volumes=volumes), "db_cache")

        result = _handle_analyze_pattern("600519", days=30)

        names = [p["pattern"] for p in result["patterns"]]
        self.assertIn("放量突破20日高点", names)
        self.assertEqual(result["current_price"], 15.0)

    @patch("src.services.history_loader.load_history_df")
    def test_patterns_are_deduplicated(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_analyze_pattern

        mock_load.return_value = (_make_df([10.0 + (i % 2) * 0.05 for i in range(40)], wick=0.02), "db_cache")

        result = _handle_analyze_pattern("600519", days=40)

        names = [p["pattern"] for p in result["patterns"]]
        self.assertEqual(len(names), len(set(names)))

    @patch("src.services.history_loader.load_history_df")
    def test_detects_bullish_engulfing(self, mock_load):
        from src.agent.tools.analysis_tools import _handle_analyze_pattern

        df = _make_df([10.0] * 12)
        # Previous day bearish, last day engulfs it
        df.loc[10, ["open", "close", "high", "low"]] = [10.5, 10.0, 10.6, 9.9]
        df.loc[11, ["open", "close", "high", "low"]] = [9.9, 10.6, 10.7, 9.8]
        mock_load.return_value = (df, "db_cache")

        result = _handle_analyze_pattern("600519", days=12)

        names = [p["pattern"] for p in result["patterns"]]
        self.assertIn("看涨吞没 (Bullish Engulfing)", names)


class ToolRegistrationTestCase(unittest.TestCase):
    """Tests for tool definitions exposed to the agent registry."""

    def test_all_analysis_tools_wired(self):
        from src.agent.tools.analysis_tools import ALL_ANALYSIS_TOOLS

        names = {t.name for t in ALL_ANALYSIS_TOOLS}
        self.assertEqual(names, {"analyze_trend", "calculate_ma", "get_volume_analysis", "analyze_pattern"})
        for tool in ALL_ANALYSIS_TOOLS:
            self.assertEqual(tool.category, "analysis")
            self.assertTrue(callable(tool.handler))
            self.assertEqual(tool.parameters[0].name, "stock_code")

    @patch("src.services.history_loader.load_history_df")
    def test_fetch_trend_data_uses_60_day_window(self, mock_load):
        from src.agent.tools.analysis_tools import _fetch_trend_data

        df = _make_df([10.0] * 25)
        mock_load.return_value = (df, "db_cache")

        self.assertIs(_fetch_trend_data("600519"), df)
        mock_load.assert_called_once_with("600519", days=60)


if __name__ == "__main__":
    unittest.main()
