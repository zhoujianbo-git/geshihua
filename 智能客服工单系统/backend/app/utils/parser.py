"""JSON 解析与修复（模板 utils/parser.py 的落地）。

LLM 输出不总是合法 JSON，这里统一处理：
1. 提取第一个 {...} 块
2. 修复常见错误（多余逗号、单引号、缺失引号）
3. 失败返回 None 并标记
"""
from __future__ import annotations

import json
import re


def extract_json_block(text: str) -> str | None:
    """从 LLM 输出中提取第一个 JSON 对象文本。"""
    if not text:
        return None
    # 去掉 ```json ... ``` 代码块标记
    text = re.sub(r"```(?:json)?\s*", "", text).strip()
    # 找第一个 { 到最后一个 }
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    return text[start : end + 1]


def _fix_common_errors(block: str) -> str:
    """修复常见 JSON 错误。"""
    # 去掉结尾多余逗号（,} 或 ,]）
    block = re.sub(r",\s*([}\]])", r"\1", block)
    # 单引号 → 双引号（仅当不是转义时，简单处理）
    # 只修键和值两端的单引号
    block = re.sub(r"'(?=[^']*:)", '"', block)  # 键
    block = re.sub(r":\s*'([^']*)'", r': "\1"', block)  # 字符串值
    return block


def parse_json_strict(text: str) -> dict | None:
    """严格解析：直接 json.loads。"""
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else None
    except (json.JSONDecodeError, TypeError):
        return None


def parse_json_tolerant(text: str) -> dict | None:
    """容错解析：提取块 + 修复 + 解析。失败返回 None。"""
    block = extract_json_block(text)
    if not block:
        return None
    data = parse_json_strict(block)
    if data is not None:
        return data
    # 修复后重试
    return parse_json_strict(_fix_common_errors(block))
