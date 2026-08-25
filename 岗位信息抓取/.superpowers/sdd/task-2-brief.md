## Task 2: 数据模型 JobQuery / Job

**Files:**
- Create: `src/jobs/models.py`
- Test: `tests/test_models.py`

**Interfaces:**
- Produces: `JobQuery`（字段见下）、`Job`（字段见下）；`Job.to_dict()`、`JobQuery.to_dict()`

- [ ] **Step 1: 写失败测试 `tests/test_models.py`**

```python
from src.jobs.models import JobQuery, Job

def test_jobquery_defaults():
    q = JobQuery(raw_text="深圳 AI 实习", keywords=["AI"], city="深圳")
    assert q.salary_min is None
    assert q.salary_unit == "面议"  # 默认未指定时
    assert q.limit_per_platform == 30
    assert q.exclude_keywords == []

def test_job_to_dict_roundtrip():
    j = Job(
        platform="liepin", title="AI实习生", company="某公司", location="深圳-南山区",
        salary_raw="200-300元/天", salary_min=200.0, salary_max=300.0,
        salary_months=None, experience="实习", education="本科",
        jd_url="https://www.liepin.com/lptjob/123", responsibilities="做AI",
        requirements="会Python", jd_status="ok",
    )
    d = j.to_dict()
    assert d["platform"] == "liepin"
    assert d["salary_months"] is None
    assert d["jd_status"] == "ok"
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_models.py -v`
Expected: FAIL（`ModuleNotFoundError`）

- [ ] **Step 3: 实现 `src/jobs/models.py`**

```python
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Literal, Optional


@dataclass
class JobQuery:
    raw_text: str
    keywords: list[str] = field(default_factory=list)
    city: Optional[str] = None
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    salary_unit: Literal["K/月", "元/天", "面议"] = "面议"
    experience: Optional[str] = None
    education: Optional[str] = None
    job_type: Optional[str] = None  # 实习 | 全职 | None
    exclude_keywords: list[str] = field(default_factory=list)
    limit_per_platform: int = 30

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Job:
    platform: str
    title: str
    company: str
    location: str
    salary_raw: str
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    salary_months: Optional[int] = None
    experience: Optional[str] = None
    education: Optional[str] = None
    jd_url: str = ""
    responsibilities: str = ""
    requirements: str = ""
    jd_status: Literal["ok", "failed", "skipped"] = "skipped"
    fetched_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    def to_dict(self) -> dict:
        return asdict(self)
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_models.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/jobs/models.py tests/test_models.py
git commit -m "feat: JobQuery/Job 数据模型"
```

---

