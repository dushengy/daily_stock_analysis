# -*- coding: utf-8 -*-
"""Regression tests for the shared markdown / report-section / fetcher helpers."""

import typing

import pandas as pd
import pytest

from api.v1.schemas.system_config import NotificationTestChannel
from data_provider.base import BaseFetcher
from src.notification_routing import ROUTABLE_NOTIFICATION_CHANNELS
from src.report_language import get_report_labels
from src.report_sections import (
    append_battle_plan_section,
    append_intelligence_section,
)
from src.services.system_config_service import SystemConfigService
from src.utils.markdown import clean_sniper_value, escape_markdown, safe_format_number


class _StatsFetcher(BaseFetcher):
    """Minimal concrete fetcher used to exercise the shared stats helper."""

    def _fetch_raw_data(self, code, days=60):  # pragma: no cover - unused
        raise NotImplementedError

    def _normalize_data(self, raw_data, code):  # pragma: no cover - unused
        raise NotImplementedError

    def get_daily_data(self, code, days=60):  # pragma: no cover - unused
        raise NotImplementedError

    def get_stock_name(self, code):  # pragma: no cover - unused
        raise NotImplementedError

    def get_market_index_data(self):  # pragma: no cover - unused
        raise NotImplementedError

    def get_market_stats(self):  # pragma: no cover - unused
        raise NotImplementedError

    def is_available(self):  # pragma: no cover - unused
        return True


def _make_quotes(rows):
    return pd.DataFrame(
        rows,
        columns=["代码", "名称", "最新价", "昨收", "成交额"],
    )


def test_calc_market_stats_counts_up_down_flat_and_amount():
    df = _make_quotes([
        ["600519", "贵州茅台", 10.5, 10.0, 1e8],
        ["000001", "平安银行", 9.5, 10.0, 2e8],
        ["600000", "浦发银行", 10.0, 10.0, 3e8],
    ])

    stats = _StatsFetcher()._calc_market_stats(df)

    assert stats["up_count"] == 1
    assert stats["down_count"] == 1
    assert stats["flat_count"] == 1
    assert stats["total_amount"] == pytest.approx(6.0)


def test_calc_market_stats_applies_per_board_limit_ratios():
    df = _make_quotes([
        ["600519", "贵州茅台", 11.0, 10.0, 1e8],      # 主板 10% 涨停
        ["300001", "特锐德", 12.0, 10.0, 1e8],        # 创业板 20% 涨停
        ["920001", "北交所股", 13.0, 10.0, 1e8],      # 北交所 30% 涨停
        ["600001", "ST示例", 10.5, 10.0, 1e8],        # ST 5% 涨停
        ["000002", "万科A", 9.0, 10.0, 1e8],          # 主板 10% 跌停
    ])

    stats = _StatsFetcher()._calc_market_stats(df)

    assert stats["limit_up_count"] == 4
    assert stats["limit_down_count"] == 1


def test_calc_market_stats_skips_suspended_rows():
    df = _make_quotes([
        ["600519", "贵州茅台", 11.0, 10.0, 1e8],
        ["600000", "停牌股", 0.0, 10.0, 0.0],
        ["000001", "缺价股", None, 10.0, 1e8],
    ])

    stats = _StatsFetcher()._calc_market_stats(df)

    assert stats["up_count"] == 1
    assert stats["down_count"] == 0
    assert stats["flat_count"] == 0


def test_calc_market_stats_returns_none_for_unusable_frames():
    assert _StatsFetcher()._calc_market_stats(pd.DataFrame()) is None
    assert _StatsFetcher()._calc_market_stats(pd.DataFrame({"foo": [1]})) is None


def test_base_fetcher_shares_user_agent_and_rate_limit_helpers():
    fetcher = _StatsFetcher()
    fetcher.session = None
    assert hasattr(fetcher, "_set_random_user_agent")
    assert hasattr(fetcher, "_enforce_rate_limit")
    assert BaseFetcher.sleep_min <= BaseFetcher.sleep_max


@pytest.mark.parametrize("value,expected", [
    ("*ST贵州茅台", r"\*ST贵州茅台"),
    ("", ""),
    (None, ""),
])
def test_escape_markdown(value, expected):
    assert escape_markdown(value) == expected


def test_escape_markdown_optional_underscore():
    assert escape_markdown("a_b") == "a_b"
    assert escape_markdown("a_b", escape_underscore=True) == r"a\_b"


@pytest.mark.parametrize("value,expected", [
    ("理想买入点：95.0", "95.0"),
    ("止损位:90.0", "90.0"),
    ("Stop Loss: 90.0", " 90.0"),
    ("-", "N/A"),
    ("", "N/A"),
    (None, "N/A"),
    (12.5, "12.5"),
    ("102.30", "102.30"),
])
def test_clean_sniper_value(value, expected):
    assert clean_sniper_value(value) == expected


@pytest.mark.parametrize("value,fmt,expected", [
    (12.345, ".2f", "12.35"),
    ("12.345", ".2f", "12.35"),
    (1.2, "+.2f", "+1.20"),
    ("N/A", ".2f", "N/A"),
    (None, ".2f", "N/A"),
    ("abc", ".2f", "abc"),
])
def test_safe_format_number(value, fmt, expected):
    assert safe_format_number(value, fmt) == expected


def test_append_sections_are_noop_without_dashboard_data():
    labels = get_report_labels("zh")
    lines = []
    append_intelligence_section(lines, {}, labels)
    append_battle_plan_section(lines, None, labels)
    assert lines == []


def test_append_battle_plan_section_strips_label_prefixes():
    labels = get_report_labels("zh")
    lines = []
    append_battle_plan_section(
        lines,
        {"battle_plan": {"sniper_points": {"ideal_buy": "理想买入点：95.0", "stop_loss": "-"}}},
        labels,
    )
    rendered = "\n".join(lines)
    assert "| 95.0 |" in rendered
    assert "理想买入点：95.0" not in rendered
    assert "| N/A |" in rendered


def test_notification_channel_lists_stay_in_sync():
    assert SystemConfigService._NOTIFICATION_TEST_CHANNELS == ROUTABLE_NOTIFICATION_CHANNELS
    assert typing.get_args(NotificationTestChannel) == ROUTABLE_NOTIFICATION_CHANNELS
