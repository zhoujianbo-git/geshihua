"""时间处理工具

统一东八区时区处理，时间戳/字符串/datetime 互转。
参考 docs/大纲.md 阶段 2.4a。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

# 东八区
CST = timezone(timedelta(hours=8))

_DEFAULT_FMT = "%Y-%m-%d %H:%M:%S"


def now_ts() -> float:
    """当前时间戳（秒，东八区）"""
    return datetime.now(CST).timestamp()


def now_dt() -> datetime:
    """当前东八区 datetime（带 tzinfo）"""
    return datetime.now(CST)


def now_iso() -> str:
    """当前 ISO8601 字符串"""
    return now_dt().isoformat()


def ts_to_dt(ts: float) -> datetime:
    """时间戳转 datetime"""
    return datetime.fromtimestamp(ts, tz=CST)


def ts_to_iso(ts: float) -> str:
    """时间戳转 ISO 字符串"""
    return ts_to_dt(ts).isoformat()


def iso_to_dt(iso_str: str) -> datetime:
    """ISO 字符串转 datetime

    无时区信息时按东八区处理。
    """
    dt = datetime.fromisoformat(iso_str)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=CST)
    return dt


def iso_to_ts(iso_str: str) -> float:
    """ISO 字符串转时间戳"""
    return iso_to_dt(iso_str).timestamp()


def dt_to_iso(dt: datetime) -> str:
    """datetime 转 ISO 字符串

    无时区信息时按东八区处理。
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=CST)
    return dt.isoformat()


def format_dt(dt: datetime, fmt: str = _DEFAULT_FMT) -> str:
    """格式化 datetime 为字符串"""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=CST)
    return dt.strftime(fmt)


def parse_dt(text: str, fmt: str = _DEFAULT_FMT) -> datetime:
    """解析字符串为 datetime（默认东八区）"""
    dt = datetime.strptime(text, fmt)
    return dt.replace(tzinfo=CST)


def humanize_duration(seconds: float) -> str:
    """将秒数转为人类可读时长

    Examples:
        30 -> "30秒"
        90 -> "1分钟"
        3700 -> "1小时"
        90000 -> "1天"
    """
    if seconds < 0:
        return "0秒"
    if seconds < 60:
        return f"{int(seconds)}秒"
    if seconds < 3600:
        return f"{int(seconds // 60)}分钟"
    if seconds < 86400:
        return f"{int(seconds // 3600)}小时"
    return f"{int(seconds // 86400)}天"
