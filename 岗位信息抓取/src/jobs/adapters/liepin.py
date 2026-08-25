from __future__ import annotations
import re
from ..models import Job, JobQuery
from ..browser import BrowserSession, url_matches_pattern
from ..jd_extractor import extract_from_html
from .base import JobAdapter, random_delay, parse_job_salary_fields


class LiepinAdapter:
    platform_name = "liepin"

    # 猎聘城市代码（dq 参数必须用代码，城市名返回 0 结果）
    _CITY_CODES = {
        "北京": "010", "上海": "020", "深圳": "050090", "广州": "050020",
        "杭州": "070020", "成都": "090020", "南京": "060020", "武汉": "080020",
        "苏州": "060030", "西安": "100020", "长沙": "090030", "重庆": "080030",
        "天津": "050030", "东莞": "050090", "佛山": "050040",
    }

    def __init__(self, platform_cfg: dict):
        self.cfg = platform_cfg

    def build_search_url(self, query: JobQuery) -> str:
        q = "+".join(query.keywords) if query.keywords else ""
        base = self.cfg["search_url"].format(q=q)
        code = self._CITY_CODES.get(query.city) if query.city else None
        if code:
            base += f"&dq={code}"
        return base

    def search(self, query: JobQuery, session: BrowserSession) -> list[Job]:
        """打开搜索页，拦截 XHR 拿岗位列表；XHR 未命中则回退从搜索页 DOM 取 job id。
        遇到安全验证/登录墙则保持浏览器打开，等用户手动通过后继续。"""
        page = session.new_page()
        captured: list[dict] = []

        def on_response(resp):
            if url_matches_pattern(resp.url, self.cfg.get("xhr_endpoint_pattern", "")):
                try:
                    data = resp.json()
                    captured.extend(self._extract_jobs_from_json(data))
                except Exception:
                    pass

        page.on("response", on_response)
        page.goto(self.build_search_url(query), wait_until="domcontentloaded")

        if self._is_wall(page):
            print("[liepin] 检测到安全验证/登录页，请在浏览器中完成验证，完成后将继续...",
                  flush=True)
            try:
                page.wait_for_selector("a[href*='lptjob/']", timeout=300000)
            except Exception:
                pass
        else:
            page.wait_for_timeout(4000)  # 等 XHR 触发
        random_delay(session.config)

        jobs = []
        for item in captured[: query.limit_per_platform]:
            jobs.append(self._dict_to_job(item))
        if not jobs:
            jobs = self._fallback_from_dom(page, query.limit_per_platform)
        return jobs

    @staticmethod
    def _is_wall(page) -> bool:
        try:
            url = page.url
            if "safe." in url or "captcha" in url or "login" in url:
                return True
            body = page.inner_text("body", timeout=2000)[:800]
            # 安全验证墙 或 未登录登录弹窗
            return any(k in body for k in [
                "安全验证", "点击验证", "扫码登录",
                "密码登录", "获取验证码", "登 录", "登 录",
            ])
        except Exception:
            return False

    def _extract_jobs_from_json(self, data: dict) -> list[dict]:
        """从猎聘 pc-search-job XHR JSON 提取岗位项。
        真实结构：data['data']['jobCardList'][i] 每项含 job/comp/recruiter 子对象。
        字段映射据 OSS 实测：
          job: jobId, title, salary, dq(城市), requireWorkYears, requireEduLevel, link(详情URL)
          comp: compName
        """
        arr = data.get("data", {}).get("data", {}).get("jobCardList") or []
        out = []
        for it in arr:
            job = it.get("job", {}) or {}
            comp = it.get("comp", {}) or {}
            out.append({
                "job_id": job.get("jobId"),
                "title": job.get("title", ""),
                "company": comp.get("compName", ""),
                "location": job.get("dq", ""),
                "salary": job.get("salary", ""),
                "experience": job.get("requireWorkYears"),
                "education": job.get("requireEduLevel"),
                "jd_url": job.get("link", ""),
            })
        return out

    def _fallback_from_dom(self, page, limit: int) -> list[Job]:
        """从搜索页 <a href*='/lptjob/'> 提取 job id 与标题。"""
        jobs = []
        els = page.query_selector_all(f"a[href*='lptjob/']")[:limit]
        for el in els:
            href = el.get_attribute("href") or ""
            m = re.search(r"lptjob/(\d+)", href)
            if m:
                jobs.append(Job(platform="liepin", title=(el.inner_text() or "").strip(),
                                company="", location="", salary_raw="",
                                jd_url=self.cfg["detail_url"].format(job_id=m.group(1))))
        return jobs

    def _dict_to_job(self, item: dict) -> Job:
        job_id = item.get("job_id")
        # 优先用 API 返回的 link，否则用 detail_url 模板构造
        jd_url = item.get("jd_url") or ""
        if not jd_url and job_id:
            jd_url = self.cfg.get("detail_url", "").format(job_id=job_id)
        s = parse_job_salary_fields(item.get("salary", ""))
        return Job(platform="liepin", title=item.get("title", ""), company=item.get("company", ""),
                   location=item.get("location", ""), education=item.get("education"),
                   experience=item.get("experience"), jd_url=jd_url, **s)

    def fetch_jd(self, job: Job, session: BrowserSession) -> None:
        page = session.new_page()
        try:
            page.goto(job.jd_url, wait_until="domcontentloaded")
            page.wait_for_timeout(2500)
            html = page.content()
            self._fill_jd_from_html(job, html)
        except Exception:
            job.jd_status = "failed"
        finally:
            random_delay(session.config)

    def _fill_jd_from_html(self, job: Job, html: str) -> None:
        resp, req = extract_from_html(html)
        job.responsibilities, job.requirements = resp[:800], req[:800]
        job.jd_status = "ok" if (len(resp) > 20 or len(req) > 20) else "failed"
