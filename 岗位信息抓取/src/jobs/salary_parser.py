from __future__ import annotations
import re
from typing import Literal, Optional

Unit = Literal["K/月", "元/天", "面议"]

_MONTHS_RE = re.compile(r"[·•]\s*(\d{1,2})\s*薪")
_RANGE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*[-~]\s*(\d+(?:\.\d+)?)")
_SINGLE_RE = re.compile(r"(\d+(?:\.\d+)?)")
_K_RE = re.compile(r"[kK]")
_DAY_RE = re.compile(r"元\s*/\s*天|元/天|日")


def parse_salary(raw: str):
    """解析薪资串 -> (min, max, months, unit)。无法识别视为面议。"""
    if not raw:
        return None, None, None, "面议"
    if "面议" in raw or " negotiab" in raw.lower():
        return None, None, None, "面议"

    is_day = bool(_DAY_RE.search(raw))
    is_k = bool(_K_RE.search(raw))
    unit: Unit = "元/天" if is_day else ("K/月" if is_k else "K/月")

    months = None
    m = _MONTHS_RE.search(raw)
    if m:
        months = int(m.group(1))

    rng = _RANGE_RE.search(raw)
    if rng:
        lo, hi = float(rng.group(1)), float(rng.group(2))
    else:
        s = _SINGLE_RE.search(raw)
        if s:
            lo = hi = float(s.group(1))
        else:
            return None, None, None, "面议"
    return lo, hi, months, unit
