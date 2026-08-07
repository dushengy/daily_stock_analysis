# -*- coding: utf-8 -*-
"""
决策仪表盘 Markdown 区块构造器

`NotificationService.generate_dashboard_report()`（日报）与
`HistoryService._generate_single_stock_markdown()`（历史单股报告）共用同一套
仪表盘区块，这里集中维护，避免两处结构漂移。

每个函数都是"追加到 lines"的写法，便于调用方按需组合区块顺序。
"""

from typing import Any, Dict, List, Optional

from src.report_language import (
    get_bias_status_emoji,
    localize_bias_status,
    localize_chip_health,
    localize_operation_advice,
    localize_trend_prediction,
)
from src.utils.markdown import clean_sniper_value

_HEALTHY_CHIP_VALUES = {"健康", "healthy"}
_AVERAGE_CHIP_VALUES = {"一般", "average"}


def append_intelligence_section(
    lines: List[str],
    dashboard: Optional[Dict[str, Any]],
    labels: Dict[str, str],
) -> None:
    """舆情与基本面概览。"""
    intel = dashboard.get('intelligence', {}) if dashboard else {}
    if not intel:
        return

    lines.extend([
        f"### 📰 {labels['info_heading']}",
        "",
    ])
    # 舆情情绪总结
    if intel.get('sentiment_summary'):
        lines.append(f"**💭 {labels['sentiment_summary_label']}**: {intel['sentiment_summary']}")
    # 业绩预期
    if intel.get('earnings_outlook'):
        lines.append(f"**📊 {labels['earnings_outlook_label']}**: {intel['earnings_outlook']}")
    # 风险警报（醒目显示）
    risk_alerts = intel.get('risk_alerts', [])
    if risk_alerts:
        lines.append("")
        lines.append(f"**🚨 {labels['risk_alerts_label']}**:")
        for alert in risk_alerts:
            lines.append(f"- {alert}")
    # 利好催化
    catalysts = intel.get('positive_catalysts', [])
    if catalysts:
        lines.append("")
        lines.append(f"**✨ {labels['positive_catalysts_label']}**:")
        for cat in catalysts:
            lines.append(f"- {cat}")
    # 最新消息
    if intel.get('latest_news'):
        lines.append("")
        lines.append(f"**📢 {labels['latest_news_label']}**: {intel['latest_news']}")
    lines.append("")


def append_core_conclusion_section(
    lines: List[str],
    result: Any,
    dashboard: Optional[Dict[str, Any]],
    labels: Dict[str, str],
    report_language: str,
    signal_text: str,
    signal_emoji: str,
) -> None:
    """核心结论 + 持仓分类建议。"""
    core = dashboard.get('core_conclusion', {}) if dashboard else {}
    one_sentence = core.get('one_sentence', result.analysis_summary)
    time_sense = core.get('time_sensitivity', labels['default_time_sensitivity'])
    pos_advice = core.get('position_advice', {})

    lines.extend([
        f"### 📌 {labels['core_conclusion_heading']}",
        "",
        f"**{signal_emoji} {signal_text}** | {localize_trend_prediction(result.trend_prediction, report_language)}",
        "",
        f"> **{labels['one_sentence_label']}**: {one_sentence}",
        "",
        f"⏰ **{labels['time_sensitivity_label']}**: {time_sense}",
        "",
    ])
    if pos_advice:
        lines.extend([
            f"| {labels['position_status_label']} | {labels['action_advice_label']} |",
            "|---------|---------|",
            f"| 🆕 **{labels['no_position_label']}** | "
            f"{pos_advice.get('no_position', localize_operation_advice(result.operation_advice, report_language))} |",
            f"| 💼 **{labels['has_position_label']}** | {pos_advice.get('has_position', labels['continue_holding'])} |",
            "",
        ])


def append_data_perspective_section(
    lines: List[str],
    dashboard: Optional[Dict[str, Any]],
    labels: Dict[str, str],
    report_language: str,
    with_status_emoji: bool = False,
) -> None:
    """
    数据透视：趋势状态 / 价格位置 / 量能 / 筹码。

    Args:
        with_status_emoji: True 时对乖离与筹码状态附加 emoji 并本地化乖离文案
            （历史单股报告样式）；False 时保持日报原样式。
    """
    data_persp = dashboard.get('data_perspective', {}) if dashboard else {}
    if not data_persp:
        return

    trend_data = data_persp.get('trend_status', {})
    price_data = data_persp.get('price_position', {})
    vol_data = data_persp.get('volume_analysis', {})
    chip_data = data_persp.get('chip_structure', {})

    lines.extend([
        f"### 📊 {labels['data_perspective_heading']}",
        "",
    ])
    # 趋势状态
    if trend_data:
        is_bullish = (
            f"✅ {labels['yes_label']}"
            if trend_data.get('is_bullish', False)
            else f"❌ {labels['no_label']}"
        )
        lines.extend([
            f"**{labels['ma_alignment_label']}**: {trend_data.get('ma_alignment', 'N/A')} | "
            f"{labels['bullish_alignment_label']}: {is_bullish} | "
            f"{labels['trend_strength_label']}: {trend_data.get('trend_score', 'N/A')}/100",
            "",
        ])
    # 价格位置
    if price_data:
        raw_bias_status = price_data.get('bias_status', 'N/A')
        if with_status_emoji:
            bias_status = f"{get_bias_status_emoji(raw_bias_status)}{localize_bias_status(raw_bias_status, report_language)}"
        else:
            bias_status = raw_bias_status
        lines.extend([
            f"| {labels['price_metrics_label']} | {labels['current_price_label']} |",
            "|---------|------|",
            f"| {labels['current_price_label']} | {price_data.get('current_price', 'N/A')} |",
            f"| {labels['ma5_label']} | {price_data.get('ma5', 'N/A')} |",
            f"| {labels['ma10_label']} | {price_data.get('ma10', 'N/A')} |",
            f"| {labels['ma20_label']} | {price_data.get('ma20', 'N/A')} |",
            f"| {labels['bias_ma5_label']} | {price_data.get('bias_ma5', 'N/A')}% {bias_status} |",
            f"| {labels['support_level_label']} | {price_data.get('support_level', 'N/A')} |",
            f"| {labels['resistance_level_label']} | {price_data.get('resistance_level', 'N/A')} |",
            "",
        ])
    # 量能分析
    if vol_data:
        lines.extend([
            f"**{labels['volume_label']}**: {labels['volume_ratio_label']} {vol_data.get('volume_ratio', 'N/A')} "
            f"({vol_data.get('volume_status', '')}) | {labels['turnover_rate_label']} {vol_data.get('turnover_rate', 'N/A')}%",
            f"💡 *{vol_data.get('volume_meaning', '')}*",
            "",
        ])
    # 筹码结构
    if chip_data:
        raw_chip_health = chip_data.get('chip_health', 'N/A')
        chip_health = localize_chip_health(raw_chip_health, report_language)
        chip_emoji = _chip_health_emoji(raw_chip_health) if with_status_emoji else ""
        lines.extend([
            f"**{labels['chip_label']}**: {chip_data.get('profit_ratio', 'N/A')} | {chip_data.get('avg_cost', 'N/A')} | "
            f"{chip_data.get('concentration', 'N/A')} {chip_emoji}{chip_health}",
            "",
        ])


def append_battle_plan_section(
    lines: List[str],
    dashboard: Optional[Dict[str, Any]],
    labels: Dict[str, str],
) -> None:
    """作战计划：狙击点位 / 仓位策略 / 检查清单。"""
    battle = dashboard.get('battle_plan', {}) if dashboard else {}
    if not battle:
        return

    lines.extend([
        f"### 🎯 {labels['battle_plan_heading']}",
        "",
    ])
    # 狙击点位
    sniper = battle.get('sniper_points', {})
    if sniper:
        lines.extend([
            f"**📍 {labels['action_points_heading']}**",
            "",
            f"| {labels['action_points_heading']} | {labels['current_price_label']} |",
            "|---------|------|",
            f"| 🎯 {labels['ideal_buy_label']} | {clean_sniper_value(sniper.get('ideal_buy', 'N/A'))} |",
            f"| 🔵 {labels['secondary_buy_label']} | {clean_sniper_value(sniper.get('secondary_buy', 'N/A'))} |",
            f"| 🛑 {labels['stop_loss_label']} | {clean_sniper_value(sniper.get('stop_loss', 'N/A'))} |",
            f"| 🎊 {labels['take_profit_label']} | {clean_sniper_value(sniper.get('take_profit', 'N/A'))} |",
            "",
        ])
    # 仓位策略
    position = battle.get('position_strategy', {})
    if position:
        lines.extend([
            f"**💰 {labels['suggested_position_label']}**: {position.get('suggested_position', 'N/A')}",
            f"- {labels['entry_plan_label']}: {position.get('entry_plan', 'N/A')}",
            f"- {labels['risk_control_label']}: {position.get('risk_control', 'N/A')}",
            "",
        ])
    # 检查清单
    checklist = battle.get('action_checklist', [])
    if checklist:
        lines.extend([
            f"**✅ {labels['checklist_heading']}**",
            "",
        ])
        for item in checklist:
            lines.append(f"- {item}")
        lines.append("")


def append_legacy_detail_section(
    lines: List[str],
    result: Any,
    report_language: str,
) -> None:
    """无 dashboard 数据时的传统格式：操作理由 / 风险提示 / 技术面 / 消息面。"""
    is_en = report_language == "en"
    reason_label = "Rationale" if is_en else "操作理由"
    risk_warning_label = "Risk Warning" if is_en else "风险提示"
    technical_heading = "Technicals" if is_en else "技术面"
    ma_label = "Moving Averages" if is_en else "均线"
    volume_analysis_label = "Volume" if is_en else "量能"
    news_heading = "News Flow" if is_en else "消息面"

    if result.buy_reason:
        lines.extend([
            f"**💡 {reason_label}**: {result.buy_reason}",
            "",
        ])
    if result.risk_warning:
        lines.extend([
            f"**⚠️ {risk_warning_label}**: {result.risk_warning}",
            "",
        ])
    if result.ma_analysis or result.volume_analysis:
        lines.extend([
            f"### 📊 {technical_heading}",
            "",
        ])
        if result.ma_analysis:
            lines.append(f"**{ma_label}**: {result.ma_analysis}")
        if result.volume_analysis:
            lines.append(f"**{volume_analysis_label}**: {result.volume_analysis}")
        lines.append("")
    if result.news_summary:
        lines.extend([
            f"### 📰 {news_heading}",
            f"{result.news_summary}",
            "",
        ])


def _chip_health_emoji(value: Any) -> str:
    normalized = str(value or "").strip().lower()
    if normalized in _HEALTHY_CHIP_VALUES:
        return "✅"
    if normalized in _AVERAGE_CHIP_VALUES:
        return "⚠️"
    return "🚨"
