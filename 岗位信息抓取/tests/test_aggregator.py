from src.jobs.aggregator import aggregate, normalize_key, similarity
from src.jobs.models import Job

def j(t, c, loc="深圳-南山区", sal=20.0):
    return Job(platform="x", title=t, company=c, location=loc, salary_raw="",
               salary_min=sal, salary_max=sal)

def test_normalize_key():
    assert normalize_key(j("AI 工程师", "某公司", "深圳-南山区")) == "ai工程师|某公司|深圳"

def test_similarity_high():
    assert similarity("ai工程师", "ai 工程师") > 0.85

def test_dedup_merges_same_job_diff_platform():
    jobs = [j("AI工程师", "某公司"), j("AI 工程师", "某公司", sal=20.0)]
    out = aggregate(jobs, {"dedup_threshold": 0.85})
    assert len(out) == 1

def test_sort_by_salary_max_desc_negotiable_last():
    jobs = [j("A", "c", sal=None), j("B", "c", sal=30.0), j("C", "c", sal=20.0)]
    jobs[0].salary_max = None
    out = aggregate(jobs, {"dedup_threshold": 0.85})
    assert out[0].salary_max == 30.0
    assert out[-1].salary_max is None
