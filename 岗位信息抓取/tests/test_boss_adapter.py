from src.jobs.adapters.boss import BossAdapter

def test_to_job_maps_fields_and_tags():
    j = {"title": "AI Agent工程师", "salary": "20-40K·15薪", "location": "深圳·南山区·科技园",
         "boss_name": "某科技公司", "tags": "3-5年 | 本科",
         "job_link": "https://www.zhipin.com/job_detail/abc.html",
         "encrypt_job_id": "abc"}
    job = BossAdapter._to_job(j, {})
    assert job.title == "AI Agent工程师"
    assert job.company == "某科技公司"
    assert job.salary_raw == "20-40K·15薪"
    assert job.salary_min == 20.0 and job.salary_max == 40.0 and job.salary_months == 15
    assert job.location == "深圳·南山区·科技园"
    assert job.experience == "3-5年"
    assert job.education == "本科"
    assert job.jd_url == "https://www.zhipin.com/job_detail/abc.html"
    assert job.jd_status == "skipped"  # 无 JD

def test_to_job_fills_jd_from_detail_map():
    j = {"title": "AI工程师", "salary": "20-40K", "location": "深圳",
         "boss_name": "C", "tags": "经验不限 | 本科",
         "job_link": "https://www.zhipin.com/job_detail/x.html"}
    jd = "岗位职责：1.负责AI算法研发与模型训练 2.对接业务线 3.写文档\n任职要求：1.本科及以上 2.熟练Python 3.NLP经验优先"
    job = BossAdapter._to_job(j, {"https://www.zhipin.com/job_detail/x.html": jd})
    assert job.jd_status == "ok"
    assert "AI算法研发" in job.responsibilities
    assert "Python" in job.requirements

def test_to_job_tags_without_exp():
    j = {"title": "T", "salary": "10K", "boss_name": "C", "tags": "",
         "job_link": "x"}
    job = BossAdapter._to_job(j, {})
    assert job.experience is None
    assert job.education is None
