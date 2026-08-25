from pathlib import Path
from unittest.mock import MagicMock
from src.jobs.adapters.liepin import LiepinAdapter
from src.jobs.models import Job, JobQuery

FIX = Path(__file__).parent / "fixtures"

def test_parse_detail_html_to_job():
    html = (FIX / "liepin_detail_sample.html").read_text(encoding="utf-8")
    job = Job(platform="liepin", title="AI Agent开发实习生", company="某公司",
              location="深圳-南山区", salary_raw="200-300元/天",
              jd_url="https://www.liepin.com/lptjob/123")
    ad = LiepinAdapter({"search_url": "x", "detail_url": "x"})
    ad._fill_jd_from_html(job, html)
    assert job.responsibilities
    assert "Python" in job.requirements
    assert job.jd_status == "ok"

def test_build_search_url():
    ad = LiepinAdapter({"search_url": "https://www.liepin.com/zhaopin/?key={q}",
                        "detail_url": "https://www.liepin.com/lptjob/{job_id}"})
    q = JobQuery(raw_text="x", keywords=["AI"], city="深圳")
    url = ad.build_search_url(q)
    assert "key=AI" in url and "dq=050090" in url

def test_build_search_url_unknown_city_omits_dq():
    ad = LiepinAdapter({"search_url": "https://www.liepin.com/zhaopin/?key={q}",
                        "detail_url": "x"})
    q = JobQuery(raw_text="x", keywords=["AI"], city="未知城市")
    url = ad.build_search_url(q)
    assert "key=AI" in url and "dq=" not in url
