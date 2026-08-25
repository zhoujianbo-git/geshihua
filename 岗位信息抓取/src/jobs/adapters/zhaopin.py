from __future__ import annotations
import json
from urllib.parse import quote
from ..models import Job, JobQuery
from ..browser import BrowserSession
from ..jd_extractor import split_jd, clean
from .base import random_delay, parse_job_salary_fields


class ZhaopinAdapter:
    platform_name = "zhaopin"

    # 智联城市代码（jl 参数）。实测深圳=765、北京=530
    _CITY_CODES = {
        "北京": "530", "上海": "538", "深圳": "765", "广州": "763",
        "杭州": "653", "南京": "536", "成都": "545", "武汉": "531",
        "苏州": "540", "西安": "535", "长沙": "548", "重庆": "546",
        "天津": "537",
    }

    def __init__(self, platform_cfg: dict):
        self.cfg = platform_cfg

    def build_search_url(self, query: JobQuery) -> str:
        kw = quote(" ".join(query.keywords)) if query.keywords else ""
        url = self.cfg["search_url"].format(q=kw)
        code = self._CITY_CODES.get(query.city) if query.city else None
        if code:
            url += f"&jl={code}"
        return url

    def search(self, query: JobQuery, session: BrowserSession) -> list[Job]:
        """stealth 打开搜索页，解析 SSR __INITIAL_STATE__.positionList 取岗位。
        搜索数据在 SSR 里，不需要登录。JD 在详情页，由 fetch_jd 取。"""
        page = session.new_page()
        page.goto(self.build_search_url(query), wait_until="domcontentloaded")
        page.wait_for_timeout(5000)
        random_delay(session.config)

        state = self._extract_initial_state(page)
        items = state.get("positionList", []) if isinstance(state, dict) else []
        return [self._dict_to_job(it) for it in items[: query.limit_per_platform]]

    @staticmethod
    def _extract_initial_state(page) -> dict:
        """从页面 <script> 提取 __INITIAL_STATE__ 的 JSON（括号平衡解析）。"""
        text = page.evaluate("""() => {
          const ss = Array.from(document.querySelectorAll('script'));
          for (const s of ss) {
            const t = s.textContent || '';
            if (t.indexOf('__INITIAL_STATE__') >= 0) return t;
          }
          return '';
        }""")
        if not text:
            return {}
        eq = text.find('=', text.find('__INITIAL_STATE__'))
        start = text.find('{', eq)
        if start < 0:
            return {}
        depth = 0
        in_str = False
        esc = False
        for i in range(start, len(text)):
            ch = text[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == '\\':
                    esc = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == '{':
                    depth += 1
                elif ch == '}':
                    depth -= 1
                    if depth == 0:
                        try:
                            return json.loads(text[start:i + 1])
                        except Exception:
                            return {}
        return {}

    def _dict_to_job(self, j: dict) -> Job:
        # 薪资用 salary60（如 "7000-8000元·13薪"），回退 salaryReal/salary
        salary_raw = j.get("salary60", "") or j.get("salaryReal", "") or j.get("salary", "")
        s = parse_job_salary_fields(salary_raw)
        # 地点：workCity + cityDistrict + streetName
        loc_parts = [p for p in [j.get("workCity", ""), j.get("cityDistrict", ""),
                                  j.get("streetName", "")] if p]
        location = "·".join(loc_parts) if loc_parts else ""
        edu = j.get("education", "")
        edu = edu.get("name", "") if isinstance(edu, dict) else (edu or "")
        we = j.get("workingExp", "")
        we = we.get("name", "") if isinstance(we, dict) else (we or "")
        job = Job(
            platform="zhaopin",
            title=j.get("name", "") or j.get("positionName", "") or j.get("jobName", ""),
            company=j.get("companyName", "") or "",
            location=location,
            education=edu,
            experience=we,
            jd_url=j.get("positionURL", "") or j.get("positionUrl", "") or "",
            **s,
        )
        # JD 直接从搜索页 SSR 取：jobDetailData.position.desc.description
        # （含"工作内容/任职要求"，免抓详情页、绕开 EdgeOne 验证墙）
        desc = (((j.get("jobDetailData") or {}).get("position") or {})
                .get("desc", {}) or {}).get("description", "")
        if desc:
            resp, req = split_jd(clean(desc))
            job.responsibilities, job.requirements = resp[:800], req[:800]
            job.jd_status = "ok" if (len(resp) > 20 or len(req) > 20) else "failed"
        else:
            job.jd_status = "skipped"
        return job

    def fetch_jd(self, job: Job, session: BrowserSession) -> None:
        # JD 已在 search() 从 SSR 的 jobDetailData.position.desc.description 取得，
        # 不再抓详情页（www.zhaopin.com 详情页有 EdgeOne 人机验证墙）。
        if job.jd_status != "ok":
            job.jd_status = "skipped"
        return
