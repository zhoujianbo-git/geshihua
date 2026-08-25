## Task 3: 薪资解析器

**Files:**
- Create: `src/jobs/salary_parser.py`
- Test: `tests/test_salary_parser.py`

**Interfaces:**
- Consumes: 无
- Produces: `parse_salary(raw: str) -> tuple[Optional[float], Optional[float], Optional[int], Literal["K/月","元/天","面议"]]`，返回 `(min, max, months, unit)`

- [ ] **Step 1: 写失败测试 `tests/test_salary_parser.py`**

```python
from src.jobs.salary_parser import parse_salary

def test_daily_range():
    assert parse_salary("100-200元/天") == (100.0, 200.0, None, "元/天")

def test_daily_single():
    assert parse_salary("200元/天") == (200.0, 200.0, None, "元/天")

def test_monthly_k_with_months():
    assert parse_salary("15-25K·13薪") == (15.0, 25.0, 13, "K/月")

def test_monthly_k_no_months():
    assert parse_salary("20-40K") == (20.0, 40.0, None, "K/月")

def test_negotiable():
    assert parse_salary("薪资面议") == (None, None, None, "面议")

def test_empty():
    assert parse_salary("") == (None, None, None, "面议")

def test_k_lowercase_with_months():
    assert parse_salary("15-25k·14薪") == (15.0, 25.0, 14, "K/月")
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_salary_parser.py -v`
Expected: FAIL（`ModuleNotFoundError`）

- [ ] **Step 3: 实现 `src/jobs/salary_parser.py`**

```python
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
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_salary_parser.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/jobs/salary_parser.py tests/test_salary_parser.py
git commit -m "feat: 薪资解析器(含发薪月数)"
```

---

