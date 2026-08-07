# -*- coding: utf-8 -*-
"""Unit tests for api.v1.endpoints.stocks (quote / history / import endpoints)."""
from __future__ import annotations

import io
import sys
import unittest
from unittest.mock import MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

try:
    import litellm  # noqa: F401
except ModuleNotFoundError:
    sys.modules["litellm"] = MagicMock()


def _client() -> TestClient:
    from api.v1.endpoints import stocks

    app = FastAPI()
    app.include_router(stocks.router, prefix="/api/v1/stocks")
    return TestClient(app)


class StockQuoteEndpointTestCase(unittest.TestCase):
    """Tests for GET /{stock_code}/quote."""

    def setUp(self):
        self.client = _client()

    @patch("api.v1.endpoints.stocks.StockService")
    def test_returns_quote(self, mock_service_cls):
        mock_service_cls.return_value.get_realtime_quote.return_value = {
            "stock_code": "600519",
            "stock_name": "贵州茅台",
            "current_price": 1700.0,
            "change": 10.0,
            "change_percent": 0.59,
            "update_time": "2026-04-18T09:30:00",
        }

        resp = self.client.get("/api/v1/stocks/600519/quote")

        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["stock_code"], "600519")
        self.assertEqual(body["current_price"], 1700.0)
        self.assertIsNone(body["volume"])

    @patch("api.v1.endpoints.stocks.StockService")
    def test_404_when_quote_missing(self, mock_service_cls):
        mock_service_cls.return_value.get_realtime_quote.return_value = None

        resp = self.client.get("/api/v1/stocks/600519/quote")

        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.json()["detail"]["error"], "not_found")

    @patch("api.v1.endpoints.stocks.StockService")
    def test_500_on_service_error(self, mock_service_cls):
        mock_service_cls.return_value.get_realtime_quote.side_effect = RuntimeError("boom")

        resp = self.client.get("/api/v1/stocks/600519/quote")

        self.assertEqual(resp.status_code, 500)
        self.assertEqual(resp.json()["detail"]["error"], "internal_error")


class StockHistoryEndpointTestCase(unittest.TestCase):
    """Tests for GET /{stock_code}/history."""

    def setUp(self):
        self.client = _client()

    @patch("api.v1.endpoints.stocks.StockService")
    def test_returns_kline_data(self, mock_service_cls):
        mock_service_cls.return_value.get_history_data.return_value = {
            "stock_code": "600519",
            "stock_name": "贵州茅台",
            "period": "daily",
            "data": [
                {
                    "date": "2026-04-18",
                    "open": 10.0,
                    "high": 11.0,
                    "low": 9.0,
                    "close": 10.5,
                    "volume": 100.0,
                    "amount": None,
                    "change_percent": 1.2,
                }
            ],
        }

        resp = self.client.get("/api/v1/stocks/600519/history?days=5")

        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["period"], "daily")
        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["close"], 10.5)
        kwargs = mock_service_cls.return_value.get_history_data.call_args.kwargs
        self.assertEqual(kwargs, {"stock_code": "600519", "period": "daily", "days": 5})

    @patch("api.v1.endpoints.stocks.StockService")
    def test_422_when_service_rejects_period(self, mock_service_cls):
        mock_service_cls.return_value.get_history_data.side_effect = ValueError("暂不支持 'weekly' 周期")

        resp = self.client.get("/api/v1/stocks/600519/history?period=weekly")

        self.assertEqual(resp.status_code, 422)
        self.assertEqual(resp.json()["detail"]["error"], "unsupported_period")

    def test_422_on_invalid_period_pattern(self):
        resp = self.client.get("/api/v1/stocks/600519/history?period=hourly")

        self.assertEqual(resp.status_code, 422)

    def test_422_on_out_of_range_days(self):
        resp = self.client.get("/api/v1/stocks/600519/history?days=0")

        self.assertEqual(resp.status_code, 422)

    @patch("api.v1.endpoints.stocks.StockService")
    def test_500_on_service_error(self, mock_service_cls):
        mock_service_cls.return_value.get_history_data.side_effect = RuntimeError("boom")

        resp = self.client.get("/api/v1/stocks/600519/history")

        self.assertEqual(resp.status_code, 500)
        self.assertEqual(resp.json()["detail"]["error"], "internal_error")


class ExtractFromImageEndpointTestCase(unittest.TestCase):
    """Tests for POST /extract-from-image."""

    def setUp(self):
        self.client = _client()

    def test_400_when_no_file(self):
        resp = self.client.post("/api/v1/stocks/extract-from-image")

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["detail"]["error"], "bad_request")

    def test_400_on_unsupported_mime(self):
        resp = self.client.post(
            "/api/v1/stocks/extract-from-image",
            files={"file": ("a.txt", io.BytesIO(b"data"), "text/plain")},
        )

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["detail"]["error"], "unsupported_type")

    @patch("api.v1.endpoints.stocks.extract_stock_codes_from_image")
    def test_returns_codes_without_raw_text_by_default(self, mock_extract):
        mock_extract.return_value = ([("600519", "贵州茅台", "high")], "raw llm output")

        resp = self.client.post(
            "/api/v1/stocks/extract-from-image",
            files={"file": ("a.png", io.BytesIO(b"png"), "image/png")},
        )

        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["codes"], ["600519"])
        self.assertIsNone(body["raw_text"])

    @patch("api.v1.endpoints.stocks.extract_stock_codes_from_image")
    def test_includes_raw_text_when_requested(self, mock_extract):
        mock_extract.return_value = ([("600519", None, "low")], "raw llm output")

        resp = self.client.post(
            "/api/v1/stocks/extract-from-image?include_raw=true",
            files={"file": ("a.png", io.BytesIO(b"png"), "image/png")},
        )

        self.assertEqual(resp.json()["raw_text"], "raw llm output")

    @patch("api.v1.endpoints.stocks.extract_stock_codes_from_image")
    def test_400_on_value_error(self, mock_extract):
        mock_extract.side_effect = ValueError("图片无法识别")

        resp = self.client.post(
            "/api/v1/stocks/extract-from-image",
            files={"file": ("a.png", io.BytesIO(b"png"), "image/png")},
        )

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["detail"]["error"], "extract_failed")

    @patch("api.v1.endpoints.stocks.extract_stock_codes_from_image")
    def test_500_on_unexpected_error(self, mock_extract):
        mock_extract.side_effect = RuntimeError("boom")

        resp = self.client.post(
            "/api/v1/stocks/extract-from-image",
            files={"file": ("a.png", io.BytesIO(b"png"), "image/png")},
        )

        self.assertEqual(resp.status_code, 500)
        self.assertEqual(resp.json()["detail"]["error"], "internal_error")

    @patch("api.v1.endpoints.stocks.MAX_SIZE_BYTES", 4)
    def test_400_when_file_too_large(self):
        resp = self.client.post(
            "/api/v1/stocks/extract-from-image",
            files={"file": ("a.png", io.BytesIO(b"0123456789"), "image/png")},
        )

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["detail"]["error"], "file_too_large")


class ParseImportEndpointTestCase(unittest.TestCase):
    """Tests for POST /parse-import."""

    def setUp(self):
        self.client = _client()

    def test_400_on_unsupported_content_type(self):
        resp = self.client.post(
            "/api/v1/stocks/parse-import",
            content=b"600519",
            headers={"content-type": "text/plain"},
        )

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["detail"]["error"], "bad_request")

    def test_400_when_json_text_missing(self):
        resp = self.client.post("/api/v1/stocks/parse-import", json={})

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["detail"]["error"], "bad_request")

    def test_400_on_invalid_json(self):
        resp = self.client.post(
            "/api/v1/stocks/parse-import",
            content=b"{not json",
            headers={"content-type": "application/json"},
        )

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["detail"]["error"], "invalid_json")

    @patch("api.v1.endpoints.stocks.parse_import_from_text")
    def test_parses_text_and_dedupes_codes(self, mock_parse):
        mock_parse.return_value = [
            ("600519", "贵州茅台", "high"),
            ("600519", "贵州茅台", "high"),
            ("000001", None, "medium"),
        ]

        resp = self.client.post("/api/v1/stocks/parse-import", json={"text": "600519\n000001"})

        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["codes"], ["600519", "000001"])
        self.assertEqual(len(body["items"]), 3)

    @patch("api.v1.endpoints.stocks.parse_import_from_text")
    def test_400_when_text_parse_fails(self, mock_parse):
        mock_parse.side_effect = ValueError("未识别到股票代码")

        resp = self.client.post("/api/v1/stocks/parse-import", json={"text": "junk"})

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["detail"]["error"], "parse_failed")

    @patch("api.v1.endpoints.stocks.parse_import_from_bytes")
    def test_parses_uploaded_file(self, mock_parse):
        mock_parse.return_value = [("600519", "贵州茅台", "high")]

        resp = self.client.post(
            "/api/v1/stocks/parse-import",
            files={"file": ("holdings.csv", io.BytesIO(b"code\n600519\n"), "text/csv")},
        )

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["codes"], ["600519"])
        self.assertEqual(mock_parse.call_args.kwargs["filename"], "holdings.csv")

    @patch("api.v1.endpoints.stocks.parse_import_from_bytes")
    def test_400_when_file_parse_fails(self, mock_parse):
        mock_parse.side_effect = ValueError("不支持的文件类型")

        resp = self.client.post(
            "/api/v1/stocks/parse-import",
            files={"file": ("holdings.csv", io.BytesIO(b"junk"), "text/csv")},
        )

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["detail"]["error"], "parse_failed")

    def test_400_when_no_file_in_multipart(self):
        resp = self.client.post(
            "/api/v1/stocks/parse-import",
            data={"other": "value"},
            files={},
        )

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["detail"]["error"], "bad_request")

    @patch("api.v1.endpoints.stocks.MAX_FILE_BYTES", 4)
    def test_400_when_uploaded_file_too_large(self):
        resp = self.client.post(
            "/api/v1/stocks/parse-import",
            files={"file": ("holdings.csv", io.BytesIO(b"0123456789"), "text/csv")},
        )

        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["detail"]["error"], "file_too_large")


if __name__ == "__main__":
    unittest.main()
