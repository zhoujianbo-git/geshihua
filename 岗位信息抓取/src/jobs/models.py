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
