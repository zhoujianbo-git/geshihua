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
