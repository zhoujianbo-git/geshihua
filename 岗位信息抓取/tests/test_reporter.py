from pathlib import Path
from src.jobs.reporter import write_report
from src.jobs.models import Job, JobQuery

def test_write_report_creates_json_and_md(tmp_path):
    q = JobQuery(raw_text="深圳 AI 实习", keywords=["AI"], city="深圳")
    jobs = [Job(platform="liepin", title="AI实习生", company="某公司", location="深圳-南山区",
                salary_raw="200-300元/天", salary_min=200.0, salary_max=300.0,
                responsibilities="做AI", requirements="会Python", jd_status="ok")]
    jp, mp = write_report(jobs, q, {"output_dir": str(tmp_path)})
    assert Path(jp).exists() and Path(jp).suffix == ".json"
    assert Path(mp).exists() and Path(mp).suffix == ".md"
    md = Path(mp).read_text(encoding="utf-8")
    assert "AI实习生" in md
    assert "概览" in md
    assert "职责" in md and "要求" in md
