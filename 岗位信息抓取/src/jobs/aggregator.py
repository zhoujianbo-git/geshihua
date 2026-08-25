from __future__ import annotations
import re
from difflib import SequenceMatcher
from .models import Job

_AREA_SUFFIX = re.compile(r"(-[南区东山区北区西区镇县]+|市|区|县)$")


def normalize_key(job: Job) -> str:
    title = re.sub(r"\s+", "", job.title).lower()
    company = re.sub(r"\s+", "", job.company)
    loc = _AREA_SUFFIX.sub("", job.location)
    loc = re.sub(r"[南东西北]区?$", "", loc)
    return f"{title}|{company}|{loc}"


def similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def _dedup_title_company(a: Job, b: Job, threshold: float) -> bool:
    return (similarity(re.sub(r"\s+", "", a.title).lower(),
                       re.sub(r"\s+", "", b.title).lower()) >= threshold
            and similarity(a.company, b.company) >= threshold
            and _AREA_SUFFIX.sub("", a.location).split("-")[0]
                == _AREA_SUFFIX.sub("", b.location).split("-")[0])


def aggregate(jobs: list[Job], config: dict) -> list[Job]:
    threshold = config.get("dedup_threshold", 0.85)
    merged: list[Job] = []
    for j in jobs:
        dup = next((m for m in merged if _dedup_title_company(j, m, threshold)), None)
        if dup:
            continue
        merged.append(j)
    merged.sort(key=lambda x: (x.salary_max is None, -(x.salary_max or 0)))
    return merged
