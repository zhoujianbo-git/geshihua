from __future__ import annotations
from urllib.parse import quote
from ..models import Job, JobQuery
from ..browser import BrowserSession, url_matches_pattern
from ..jd_extractor import split_jd, clean, extract_from_html
from .base import random_delay, parse_job_salary_fields


class Job51Adapter:
    platform_name = "job51"

    # 51job 城市代码（jobArea 参数，6位）。深圳=040000。
    _CITY_CODES = {
        "北京": "010000", "上海": "020000", "广州": "030200", "深圳": "040000",
        "杭州": "080200", "南京": "070200", "成都": "090200", "武汉": "180200",
        "苏州": "070300", "西安": "200200", "长沙": "190200", "重庆": "060000",
        "天津": "050000", "东莞": "030800", "佛山": "030600",
    }

    def __init__(self, platform_cfg: dict):
        self.cfg = platform_cfg

    def build_search_url(self, query: JobQuery) -> str:
        kw = quote(" ".join(query.keywords)) if query.keywords else ""
        url = self.cfg["search_url"].format(q=kw)
        code = self._CITY_CODES.get(query.city) if query.city else None
        if code:
            url += f"&jobArea={code}"
        return url

    def search(self, query: JobQuery, session: BrowserSession) -> list[Job]:
        """打开搜索页，拦截 cupid.51job.com XHR，取 resultbody.job.items。
        列表响应自带 jobDescribe（JD），直接拆分，无需再抓详情页。"""
        page = session.new_page()
        captured: list[dict] = []

        def on_response(resp):
            if url_matches_pattern(resp.url, self.cfg.get("xhr_endpoint_pattern", "")):
                try:
                    captured.extend(self._extract_jobs_from_json(resp.json()))
                except Exception:
                    pass

        page.on("response", on_response)
        page.goto(self.build_search_url(query), wait_until="domcontentloaded")
        page.wait_for_timeout(5000)  # 等搜索 XHR 触发
        random_delay(session.config)
        return [self._dict_to_job(it) for it in captured[: query.limit_per_platform]]

    def _extract_jobs_from_json(self, data: dict) -> list[dict]:
        items = data.get("resultbody", {}).get("job", {}).get("items") or \
            data.get("data", {}).get("result") or []
        out = []
        for j in items:
            out.append({
                "job_id": j.get("jobId"),
                "title": j.get("jobName", ""),
                "company": j.get("companyName", ""),
                "location": j.get("jobAreaString", ""),
                "salary": j.get("provideSalaryString", ""),
                "experience": j.get("workYearString"),
                "education": j.get("degreeString"),
                "jd_url": j.get("jobHref", ""),
                "job_describe": j.get("jobDescribe", ""),
            })
        return out

    def _dict_to_job(self, item: dict) -> Job:
        s = parse_job_salary_fields(item.get("salary", ""))
        job = Job(platform="job51", title=item.get("title", ""), company=item.get("company", ""),
                  location=item.get("location", ""), education=item.get("education"),
                  experience=item.get("experience"), jd_url=item.get("jd_url", ""), **s)
        # 列表自带 JD -> 直接拆分，标记 ok，fetch_jd 无需再抓
        desc = item.get("job_describe", "")
        if desc:
            resp, req = split_jd(clean(desc))
            job.responsibilities, job.requirements = resp[:800], req[:800]
            job.jd_status = "ok" if (len(resp) > 20 or len(req) > 20) else "failed"
        else:
            job.jd_status = "skipped"
        return job

    def fetch_jd(self, job: Job, session: BrowserSession) -> None:
        # 列表已自带 jobDescribe，无需再抓详情页
        if job.jd_status == "ok":
            return
        if not job.jd_url:
            job.jd_status = "skipped"
            return
        page = session.new_page()
        try:
            page.goto(job.jd_url, wait_until="domcontentloaded")
            page.wait_for_timeout(2500)
            resp, req = extract_from_html(page.content())
            job.responsibilities, job.requirements = resp[:800], req[:800]
            job.jd_status = "ok" if (len(resp) > 20 or len(req) > 20) else "failed"
        except Exception:
            job.jd_status = "failed"
        finally:
            random_delay(session.config)
