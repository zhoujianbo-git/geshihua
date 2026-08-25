from src.jobs.adapters.zhaopin import ZhaopinAdapter
from src.jobs.models import JobQuery

def test_build_search_url():
    ad = ZhaopinAdapter({"search_url": "https://sou.zhaopin.com/?kw={q}"})
    q = JobQuery(raw_text="x", keywords=["AI"], city="深圳")
    url = ad.build_search_url(q)
    assert "kw=AI" in url and "jl=765" in url

def test_build_search_url_unknown_city_omits_jl():
    ad = ZhaopinAdapter({"search_url": "https://sou.zhaopin.com/?kw={q}"})
    q = JobQuery(raw_text="x", keywords=["AI"], city="未知")
    url = ad.build_search_url(q)
    assert "kw=AI" in url and "jl=" not in url

def test_dict_to_job_maps_real_fields():
    ad = ZhaopinAdapter({"search_url": "x"})
    j = {"name": "AI测试工程师", "companyName": "某科技公司", "salary60": "7000-8000元·13薪",
         "workCity": "深圳", "cityDistrict": "坪山", "streetName": "坪山街道",
         "education": "大专", "workingExp": "1年以下",
         "positionURL": "http://www.zhaopin.com/jobdetail/CCL123.htm"}
    job = ad._dict_to_job(j)
    assert job.title == "AI测试工程师"
    assert job.company == "某科技公司"
    assert job.salary_raw == "7000-8000元·13薪"
    assert job.salary_min == 7000.0 and job.salary_max == 8000.0
    assert job.salary_months == 13
    assert "深圳" in job.location and "坪山" in job.location
    assert job.education == "大专"
    assert job.experience == "1年以下"
    assert job.jd_url == "http://www.zhaopin.com/jobdetail/CCL123.htm"
    assert job.jd_status == "skipped"  # 列表无JD

def test_dict_to_job_fills_jd_from_list():
    ad = ZhaopinAdapter({"search_url": "x"})
    j = {"name": "AI工程师", "companyName": "某公司", "salary60": "20-30K",
         "workCity": "深圳", "education": "本科", "workingExp": "3-5年",
         "jobDetailData": {"position": {"desc": {"description":
            "工作内容：1.负责AI算法研发与模型训练 2.对接业务线需求 3.编写技术文档\n任职要求：1.本科及以上 2.熟练Python 3.NLP经验优先"}}}}
    job = ad._dict_to_job(j)
    assert job.jd_status == "ok"
    assert "AI算法研发" in job.responsibilities
    assert "Python" in job.requirements
