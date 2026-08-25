"""BOSS直聘适配器：复用 eatmoreduck/boss-zhipin-scraper（Chrome CDP + 明文薪资）。
通过子进程调用其 CLI，解析输出 JSON 转 Job。需先用 `--setup-chrome` 登录一次。"""
from __future__ import annotations
import glob
import json
import os
import subprocess
import sys
import tempfile
from ..models import Job, JobQuery
from ..browser import BrowserSession
from ..jd_extractor import split_jd, clean
from .base import parse_job_salary_fields


class BossAdapter:
    platform_name = "boss"

    def __init__(self, platform_cfg: dict):
        self.cfg = platform_cfg
        self.progress = None  # 由 pipeline 注入，用于实时转发 CLI 输出

    def _script(self) -> str:
        return self.cfg.get("script_path",
                            "external/boss-zhipin-scraper/scripts/boss_cdp_raw.py")

    def _emit(self, msg: str) -> None:
        if self.progress and msg:
            self.progress({"stage": "boss_log", "platform": "boss", "msg": msg})

    def search(self, query: JobQuery, session: BrowserSession) -> list[Job]:
        kw = " ".join(query.keywords) if query.keywords else ""
        city = query.city or ""
        limit = query.limit_per_platform
        start = __import__("time").time()
        with tempfile.TemporaryDirectory() as td:
            list_json = os.path.join(td, "list.json")
            cmd = [sys.executable, self._script(),
                   "--keyword", kw, "--city", city, "--pages", "1",
                   "--output", list_json, "--format", "json",
                   "--max-details", str(limit)]
            self._emit(f"调 boss-scraper：{kw} @ {city}（详情 {limit} 条，约 {limit*25}s）")
            try:
                proc = subprocess.Popen(
                    cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace", bufsize=1)
                for line in proc.stdout:  # 实时转发 CLI 进度
                    self._emit(line.rstrip())
                proc.wait()
            except FileNotFoundError:
                self._emit("✗ boss-scraper 脚本未找到")
                return []
            if not os.path.isfile(list_json):
                self._emit("✗ 未生成列表输出（可能 Chrome CDP 未启动或未登录）")
                return []
            data = json.load(open(list_json, encoding="utf-8"))
            jobs_raw = data.get("jobs", [])
            jd_map = self._load_details(start)
            return [self._to_job(j, jd_map) for j in jobs_raw[:limit]]

    @staticmethod
    def _load_details(start_ts: float) -> dict:
        """从 boss-scraper 默认详情目录读最新 boss_details_*.json，按 job_link 建 jd 映射。"""
        d = os.path.expanduser("~/.boss-zhipin-scraper/job-result")
        out = {}
        files = glob.glob(os.path.join(d, "boss_details_*.json"))
        if not files:
            return out
        newest = max(files, key=os.path.getmtime)
        if os.path.getmtime(newest) < start_ts:
            return out  # 是旧文件，本次没产出
        try:
            arr = json.load(open(newest, encoding="utf-8"))
            for it in arr:
                key = it.get("job_link") or it.get("link") or ""
                if key:
                    out[key] = it.get("jd", "")
        except Exception:
            pass
        return out

    @staticmethod
    def _to_job(j: dict, jd_map: dict) -> Job:
        s = parse_job_salary_fields(j.get("salary", ""))
        link = j.get("job_link", "")
        # tags 形如 "经验不限 | 大专" → 经验/学历
        parts = [t.strip() for t in (j.get("tags") or "").split("|")]
        exp = parts[0] if len(parts) > 0 and parts[0] else None
        edu = parts[1] if len(parts) > 1 and parts[1] else None
        job = Job(
            platform="boss",
            title=j.get("title", ""),
            company=j.get("boss_name", ""),
            location=j.get("location", ""),
            education=edu,
            experience=exp,
            jd_url=link,
            **s,
        )
        jd = jd_map.get(link, "")
        if jd:
            resp, req = split_jd(clean(jd))
            job.responsibilities, job.requirements = resp[:800], req[:800]
            job.jd_status = "ok" if (len(resp) > 20 or len(req) > 20) else "failed"
        else:
            job.jd_status = "skipped"
        return job

    def fetch_jd(self, job: Job, session: BrowserSession) -> None:
        # JD 已在 search() 经 boss-scraper 详情抓取取得，无需再抓
        if job.jd_status != "ok":
            job.jd_status = "skipped"
        return
