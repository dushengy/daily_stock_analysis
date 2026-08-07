# -*- coding: utf-8 -*-
"""DingTalk webhook signature verification tests."""

import base64
import hashlib
import hmac
import time
import unittest

from tests.litellm_stub import ensure_litellm_stub

ensure_litellm_stub()

from bot.platforms.dingtalk import DingtalkPlatform


def _build_platform(app_secret):
    platform = DingtalkPlatform.__new__(DingtalkPlatform)
    platform._app_key = "app-key"
    platform._app_secret = app_secret
    return platform


def _sign(app_secret: str, timestamp: str) -> str:
    digest = hmac.new(
        app_secret.encode("utf-8"),
        f"{timestamp}\n{app_secret}".encode("utf-8"),
        digestmod=hashlib.sha256,
    ).digest()
    return base64.b64encode(digest).decode("utf-8")


class DingtalkVerifyRequestTestCase(unittest.TestCase):
    def test_rejects_request_without_signature_headers(self) -> None:
        platform = _build_platform("app-secret")
        self.assertFalse(platform.verify_request({}, b"{}"))

    def test_rejects_request_when_secret_not_configured(self) -> None:
        platform = _build_platform(None)
        timestamp = str(int(time.time() * 1000))
        headers = {"timestamp": timestamp, "sign": "whatever"}
        self.assertFalse(platform.verify_request(headers, b"{}"))

    def test_rejects_invalid_signature(self) -> None:
        platform = _build_platform("app-secret")
        timestamp = str(int(time.time() * 1000))
        headers = {"timestamp": timestamp, "sign": _sign("other-secret", timestamp)}
        self.assertFalse(platform.verify_request(headers, b"{}"))

    def test_accepts_valid_signature_case_insensitive_headers(self) -> None:
        platform = _build_platform("app-secret")
        timestamp = str(int(time.time() * 1000))
        headers = {"Timestamp": timestamp, "Sign": _sign("app-secret", timestamp)}
        self.assertTrue(platform.verify_request(headers, b"{}"))

    def test_rejects_expired_timestamp(self) -> None:
        platform = _build_platform("app-secret")
        timestamp = str(int(time.time() * 1000) - 2 * 3600 * 1000)
        headers = {"timestamp": timestamp, "sign": _sign("app-secret", timestamp)}
        self.assertFalse(platform.verify_request(headers, b"{}"))


if __name__ == "__main__":
    unittest.main()
