"""可复用抓取流水线：解析需求 → 各平台抓取 → 聚合 → 报告。
CLI(main.py) 与 Web(web.py) 共用，通过 progress 回调推送实时进度。"""
from __future__ import annotations
from .config import load_config
from .models import JobQuery
from .deepseek_parser import parse_requirement
from .browser import BrowserSession
from .adapters.liepin import LiepinAdapter
from .adapters.zhaopin import ZhaopinAdapter
from .adapters.boss import BossAdapter
from .adapters.job51 import Job51Adapter
from .aggregator import aggregate
from .reporter import write_report

ADAPTERS = {
    "liepin": LiepinAdapter,
    "zhaopin": ZhaopinAdapter,
    "boss": BossAdapter,
    "job51": Job51Adapter,
}
DEFAULT_PLATFORMS = ["liepin", "zhaopin", "job51"]


def run_pipeline(requirement: str, platforms: list[str], limit: int | None,
                 progress) -> dict:
    """运行完整流水线。progress(dict) 在每个阶段被调用（线程安全，供 SSE 推送）。
    返回 {"jobs": [Job...], "json": path, "md": path, "query": JobQuery}。"""
    cfg = load_config()
    progress({"stage": "parse", "msg": "用 DeepSeek 解析需求..."})
    query: JobQuery = parse_requirement(requirement, cfg)
    if limit:
        query.limit_per_platform = limit
    progress({"stage": "parsed", "query": query.to_dict()})

    all_jobs = []
    for name in platforms:
        plat_cfg = cfg["platforms"][name]
        adapter = ADAPTERS[name](plat_cfg)
        adapter.progress = progress  # 供需要转发 CLI 输出的适配器(BOSS)用
        session = BrowserSession(cfg)
        progress({"stage": "platform_start", "platform": name})
        try:
            session.start(name)
            jobs = adapter.search(query, session)
            cap = min(len(jobs), query.limit_per_platform)
            progress({"stage": "platform_searched", "platform": name, "count": cap})
            for i, j in enumerate(jobs[:query.limit_per_platform]):
                adapter.fetch_jd(j, session)
                progress({"stage": "jd_progress", "platform": name,
                          "i": i + 1, "total": cap})
            all_jobs.extend(jobs)
        except Exception as e:
            progress({"stage": "platform_error", "platform": name, "error": str(e)})
        finally:
            try:
                session.stop()
            except Exception:
                pass

    progress({"stage": "aggregate", "msg": "去重 + 排序..."})
    merged = aggregate(all_jobs, cfg)
    jp, mp = write_report(merged, query, cfg)
    progress({"stage": "done", "count": len(merged),
              "jobs": [j.to_dict() for j in merged], "json": jp, "md": mp})
    return {"jobs": merged, "json": jp, "md": mp, "query": query}
