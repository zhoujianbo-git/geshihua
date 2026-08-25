"""Token 统计工具

提供基于字符数的轻量估算，防止上下文溢出。
精确计数可后续替换为 tiktoken 或各厂商 SDK 的计数接口。
"""

from __future__ import annotations

import re

# 粗略估算系数（中文 1 字符 ≈ 1.5 token，英文 4 字符 ≈ 1 token）
_CN_CHAR_WEIGHT = 1.5
_EN_CHAR_WEIGHT = 0.25

# 中文 unicode 范围（基本汉字）
_CN_PATTERN = re.compile(r"[\u4e00-\u9fff]")


def estimate_text_tokens(text: str) -> int:
    """估算单段文本的 token 数

    中文按字符数 * 1.5，英文按字符数 * 0.25，向上取整。
    """
    if not text:
        return 0
    cn_count = len(_CN_PATTERN.findall(text))
    en_count = len(text) - cn_count
    tokens = cn_count * _CN_CHAR_WEIGHT + en_count * _EN_CHAR_WEIGHT
    return int(tokens) + (1 if tokens > int(tokens) else 0)


def estimate_messages_tokens(messages: list[dict[str, str]]) -> int:
    """估算 messages 列表的总 token 数

    每条消息额外计入 4 token 的结构开销（role/content 包装）。
    """
    total = 0
    for msg in messages:
        total += 4  # 消息结构开销
        total += estimate_text_tokens(msg.get("content", ""))
        total += estimate_text_tokens(msg.get("role", ""))
    return total + 2  # 结尾标记


def is_over_limit(
    messages: list[dict[str, str]],
    limit: int = 6000,
    reserved: int = 1024,
) -> tuple[bool, int]:
    """判断 messages 是否超过上下文限制

    Args:
        messages: 消息列表
        limit: 模型上下文窗口大小
        reserved: 为回复预留的 token 数

    Returns:
        (是否超限, 当前 token 数)
    """
    used = estimate_messages_tokens(messages)
    return used + reserved > limit, used


def trim_messages(
    messages: list[dict[str, str]],
    limit: int = 6000,
    reserved: int = 1024,
    *,
    keep_system: bool = True,
) -> list[dict[str, str]]:
    """裁剪消息历史，确保不超过上下文限制

    策略：保留 system 消息 + 最新的若干条对话，从最早的非 system 消息开始删除。
    """
    if not messages:
        return []

    over, _ = is_over_limit(messages, limit, reserved)
    if not over:
        return list(messages)

    # 分离 system 与其他消息
    system_msgs = [m for m in messages if m.get("role") == "system"]
    other_msgs = [m for m in messages if m.get("role") != "system"]

    # 从最早的非 system 消息开始删除
    while other_msgs and is_over_limit(system_msgs + other_msgs, limit, reserved)[0]:
        other_msgs.pop(0)

    result = system_msgs + other_msgs if keep_system else other_msgs
    return result
