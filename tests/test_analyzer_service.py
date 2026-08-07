# -*- coding: utf-8 -*-
"""Unit tests for src.services.analyzer_service (analysis service layer)."""
from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch


class AnalyzeStockTestCase(unittest.TestCase):
    """Tests for analyze_stock."""

    @patch("src.services.analyzer_service.StockAnalysisPipeline")
    @patch("src.services.analyzer_service.get_config")
    def test_uses_singleton_config_when_not_provided(self, mock_get_config, mock_pipeline_cls):
        from src.services.analyzer_service import analyze_stock

        config = MagicMock()
        mock_get_config.return_value = config
        pipeline = mock_pipeline_cls.return_value
        pipeline.process_single_stock.return_value = "result"

        result = analyze_stock("600519")

        self.assertEqual(result, "result")
        mock_get_config.assert_called_once_with()
        self.assertIs(mock_pipeline_cls.call_args.kwargs["config"], config)
        self.assertEqual(mock_pipeline_cls.call_args.kwargs["query_source"], "cli")

    @patch("src.services.analyzer_service.StockAnalysisPipeline")
    @patch("src.services.analyzer_service.get_config")
    def test_simple_report_type_without_notifier(self, mock_get_config, mock_pipeline_cls):
        from src.enums import ReportType
        from src.services.analyzer_service import analyze_stock

        pipeline = mock_pipeline_cls.return_value
        pipeline.process_single_stock.return_value = "result"
        config = MagicMock()

        analyze_stock("600519", config=config)

        mock_get_config.assert_not_called()
        kwargs = pipeline.process_single_stock.call_args.kwargs
        self.assertEqual(kwargs["code"], "600519")
        self.assertEqual(kwargs["report_type"], ReportType.SIMPLE)
        self.assertFalse(kwargs["single_stock_notify"])
        self.assertFalse(kwargs["skip_analysis"])

    @patch("src.services.analyzer_service.StockAnalysisPipeline")
    def test_full_report_and_notifier_injection(self, mock_pipeline_cls):
        from src.enums import ReportType
        from src.services.analyzer_service import analyze_stock

        pipeline = mock_pipeline_cls.return_value
        pipeline.process_single_stock.return_value = "result"
        notifier = MagicMock()

        analyze_stock("600519", config=MagicMock(), full_report=True, notifier=notifier)

        self.assertIs(pipeline.notifier, notifier)
        kwargs = pipeline.process_single_stock.call_args.kwargs
        self.assertEqual(kwargs["report_type"], ReportType.FULL)
        self.assertTrue(kwargs["single_stock_notify"])

    @patch("src.services.analyzer_service.StockAnalysisPipeline")
    def test_each_call_uses_unique_query_id(self, mock_pipeline_cls):
        from src.services.analyzer_service import analyze_stock

        mock_pipeline_cls.return_value.process_single_stock.return_value = "result"
        config = MagicMock()

        analyze_stock("600519", config=config)
        analyze_stock("600519", config=config)

        query_ids = [c.kwargs["query_id"] for c in mock_pipeline_cls.call_args_list]
        self.assertEqual(len(set(query_ids)), 2)


class AnalyzeStocksTestCase(unittest.TestCase):
    """Tests for analyze_stocks."""

    @patch("src.services.analyzer_service.analyze_stock")
    def test_skips_none_results(self, mock_analyze_stock):
        from src.services.analyzer_service import analyze_stocks

        mock_analyze_stock.side_effect = ["a", None, "c"]
        config = MagicMock()

        results = analyze_stocks(["1", "2", "3"], config=config)

        self.assertEqual(results, ["a", "c"])
        self.assertEqual(mock_analyze_stock.call_count, 3)

    @patch("src.services.analyzer_service.analyze_stock")
    def test_empty_list_returns_empty(self, mock_analyze_stock):
        from src.services.analyzer_service import analyze_stocks

        self.assertEqual(analyze_stocks([], config=MagicMock()), [])
        mock_analyze_stock.assert_not_called()

    @patch("src.services.analyzer_service.analyze_stock")
    @patch("src.services.analyzer_service.get_config")
    def test_resolves_config_once_and_forwards_flags(self, mock_get_config, mock_analyze_stock):
        from src.services.analyzer_service import analyze_stocks

        config = MagicMock()
        mock_get_config.return_value = config
        mock_analyze_stock.return_value = "r"
        notifier = MagicMock()

        analyze_stocks(["1", "2"], full_report=True, notifier=notifier)

        mock_get_config.assert_called_once_with()
        self.assertEqual(
            [c.args for c in mock_analyze_stock.call_args_list],
            [("1", config, True, notifier), ("2", config, True, notifier)],
        )


class PerformMarketReviewTestCase(unittest.TestCase):
    """Tests for perform_market_review."""

    @patch("src.services.analyzer_service.run_market_review")
    @patch("src.services.analyzer_service.StockAnalysisPipeline")
    def test_prefers_explicit_notifier(self, mock_pipeline_cls, mock_run_review):
        from src.services.analyzer_service import perform_market_review

        pipeline = mock_pipeline_cls.return_value
        mock_run_review.return_value = "report"
        notifier = MagicMock()

        result = perform_market_review(config=MagicMock(), notifier=notifier)

        self.assertEqual(result, "report")
        kwargs = mock_run_review.call_args.kwargs
        self.assertIs(kwargs["notifier"], notifier)
        self.assertIs(kwargs["analyzer"], pipeline.analyzer)
        self.assertIs(kwargs["search_service"], pipeline.search_service)

    @patch("src.services.analyzer_service.run_market_review")
    @patch("src.services.analyzer_service.StockAnalysisPipeline")
    @patch("src.services.analyzer_service.get_config")
    def test_falls_back_to_pipeline_notifier(self, mock_get_config, mock_pipeline_cls, mock_run_review):
        from src.services.analyzer_service import perform_market_review

        pipeline = mock_pipeline_cls.return_value
        mock_run_review.return_value = "report"

        perform_market_review()

        mock_get_config.assert_called_once_with()
        self.assertIs(mock_run_review.call_args.kwargs["notifier"], pipeline.notifier)


if __name__ == "__main__":
    unittest.main()
