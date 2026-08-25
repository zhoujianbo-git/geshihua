from src.jobs.adapters.job51 import Job51Adapter
from src.jobs.models import JobQuery

def test_build_search_url():
    ad = Job51Adapter({"search_url": "https://we.51job.com/pc/search?keyword={q}",
                       "xhr_endpoint_pattern": "cupid.51job.com"})
    q = JobQuery(raw_text="x", keywords=["AI"], city="深圳")
    url = ad.build_search_url(q)
    assert "keyword=AI" in url and "jobArea=040000" in url

def test_build_search_url_unknown_city_omits_jobarea():
    ad = Job51Adapter({"search_url": "https://we.51job.com/pc/search?keyword={q}",
                       "xhr_endpoint_pattern": "cupid.51job.com"})
    q = JobQuery(raw_text="x", keywords=["AI"], city="未知城市")
    url = ad.build_search_url(q)
    assert "keyword=AI" in url and "jobArea=" not in url

def test_extract_jobs_from_json():
    data = {"resultbody": {"job": {"items": [{
        "jobId": "170982201", "jobName": "AI工程师", "companyName": "某公司",
        "provideSalaryString": "20-40万/年", "jobAreaString": "深圳·福田区",
        "workYearString": "3-5年", "degreeString": "本科",
        "jobHref": "https://jobs.51job.com/shenzhen-ftq/170982201.html",
        "jobDescribe": "岗位职责：负责AI开发\n任职要求：会Python",
    }]}}}
    ad = Job51Adapter({"search_url": "x", "xhr_endpoint_pattern": "cupid.51job.com"})
    items = ad._extract_jobs_from_json(data)
    it = items[0]
    assert it["title"] == "AI工程师"
    assert it["company"] == "某公司"
    assert it["salary"] == "20-40万/年"
    assert it["location"] == "深圳·福田区"
    assert it["experience"] == "3-5年"
    assert it["education"] == "本科"
    assert it["jd_url"] == "https://jobs.51job.com/shenzhen-ftq/170982201.html"
    assert "AI开发" in it["job_describe"]

def test_dict_to_job_fills_jd_from_list():
    ad = Job51Adapter({"search_url": "x", "xhr_endpoint_pattern": "x"})
    item = {"job_id": "J1", "title": "T", "company": "C", "location": "深圳",
            "salary": "20-40万/年",
            "job_describe": "岗位职责：1.负责AI算法研发与模型训练 2.对接业务线需求 3.编写技术文档\n任职要求：1.本科及以上 2.熟练Python/PyTorch 3.有NLP经验优先",
            "jd_url": "https://jobs.51job.com/x.html"}
    job = ad._dict_to_job(item)
    assert job.jd_status == "ok"
    assert "AI算法研发" in job.responsibilities
    assert "Python" in job.requirements

def test_fetch_jd_skips_when_already_ok():
    ad = Job51Adapter({"search_url": "x", "xhr_endpoint_pattern": "x"})
    from src.jobs.models import Job
    job = Job(platform="job51", title="T", company="C", location="深圳",
              salary_raw="20-40万/年", jd_status="ok", responsibilities="x", requirements="y")
    # 已 ok，fetch_jd 应直接返回，不报错（不实际开浏览器）
    ad.fetch_jd(job, None)
    assert job.jd_status == "ok"
