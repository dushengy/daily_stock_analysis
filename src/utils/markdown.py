# -*- coding: utf-8 -*-
"""
Shared Markdown rendering helpers used by report/notification builders.
"""

from typing import Any, Optional

# 空值占位符：命中后统一渲染为 N/A
PLACEHOLDER_VALUES = ("", "-", "—", "N/A", "None")

# 大模型有时会把标签一起写进点位字段，渲染前需要剥掉
_SNIPER_LABEL_PREFIXES = (
    "理想买入点：", "次优买入点：", "止损位：", "目标位：",
    "理想买入点:", "次优买入点:", "止损位:", "目标位:",
    "Ideal Entry:", "Secondary Entry:", "Stop Loss:", "Target:",
)


def escape_markdown(text: Optional[str], escape_underscore: bool = False) -> str:
    """Escape Markdown special characters in plain text (e.g. *ST → \\*ST)."""
    if not text:
        return ""
    escaped = text.replace("*", r"\*")
    if escape_underscore:
        escaped = escaped.replace("_", r"\_")
    return escaped


def clean_sniper_value(value: Any) -> str:
    """Normalize a sniper point value for display and strip label prefixes."""
    if value is None:
        return "N/A"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value).strip()
    if text in PLACEHOLDER_VALUES:
        return "N/A"
    for prefix in _SNIPER_LABEL_PREFIXES:
        if text.startswith(prefix):
            return text[len(prefix):]
    return text


def safe_format_number(value: Any, fmt: str = ".2f") -> str:
    """
    Format a numeric value that may arrive as a string.

    Args:
        value: int / float / string such as "12.34" or "N/A"
        fmt: format spec applied to numeric values

    Returns:
        Formatted string, "N/A" for empty/placeholder values, or the original
        string when it cannot be parsed as a number.
    """
    if value is None:
        return "N/A"
    if isinstance(value, (int, float)):
        return f"{value:{fmt}}"
    if isinstance(value, str):
        text = value.strip()
        if text in PLACEHOLDER_VALUES:
            return "N/A"
        try:
            return f"{float(text):{fmt}}"
        except (ValueError, TypeError):
            return text
    return str(value)
