from __future__ import annotations
import random
import time
from typing import Protocol
from ..models import Job, JobQuery
from ..salary_parser import parse_salary
from ..browser import BrowserSession


class JobAdapter(Protocol):
    platform_name: str

    def search(self, query: JobQuery, session: BrowserSession) -> list[Job]: ...
    def fetch_jd(self, job: Job, session: BrowserSession) -> None: ...


def random_delay(config: dict) -> float:
    lo, hi = config.get("delay_range", [1.5, 4.0])
    d = random.uniform(lo, hi)
    time.sleep(d)
    return d


def parse_job_salary_fields(raw: str) -> dict:
    lo, hi, months, _unit = parse_salary(raw)
    return {"salary_raw": raw, "salary_min": lo, "salary_max": hi, "salary_months": months}


def paginate(page_idx: int) -> None:
    """翻页占位：由各适配器具体实现。基类仅提供签名约定。"""
    raise NotImplementedError
