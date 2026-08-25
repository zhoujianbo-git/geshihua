from __future__ import annotations
import json
import os
from datetime import datetime
from .models import Job, JobQuery


def _salary_display(j: Job) -> str:
    return j.salary_raw or "薪资面议"


def write_report(jobs: list[Job], query: JobQuery, config: dict) -> tuple[str, str]:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = os.path.join(config.get("output_dir", "output"), ts)
    os.makedirs(out_dir, exist_ok=True)
    json_path = os.path.join(out_dir, "jobs.json")
    md_path = os.path.join(out_dir, "report.md")

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump([j.to_dict() for j in jobs], f, ensure_ascii=False, indent=2)

    lines = []
    lines.append(f"# {query.city or '全国'} {' '.join(query.keywords)} 岗位信息（{len(jobs)}条）\n")
    lines.append(f"> **数据来源**：BOSS直聘 / 智联招聘 / 前程无忧 / 猎聘  ")
    lines.append(f"> **抓取时间**：{datetime.now().strftime('%Y-%m-%d %H:%M')}  ")
    lines.append(f"> **筛选条件**：{query.raw_text}  ")
    lines.append(f"> **岗位数**：{len(jobs)}\n")
    lines.append("---\n")
    lines.append("## 📋 岗位列表概览\n")
    lines.append("| # | 平台 | 岗位名称 | 公司 | 地点 | 薪资 | 学历 |")
    lines.append("|---|------|---------|------|------|------|------|")
    for i, j in enumerate(jobs, 1):
        lines.append(f"| {i} | {j.platform} | {j.title} | {j.company} | {j.location} | {_salary_display(j)} | {j.education or ''} |")
    lines.append("\n---\n")
    lines.append("## 📄 岗位 JD 详情\n")
    for i, j in enumerate(jobs, 1):
        lines.append(f"### {i}. {j.title}\n")
        lines.append(f"- **平台**：{j.platform}  |  **公司**：{j.company}")
        lines.append(f"- **地点**：{j.location}  |  **薪资**：{_salary_display(j)}")
        lines.append(f"- **经验**：{j.experience or ''}  |  **学历**：{j.education or ''}")
        lines.append(f"- **JD 链接**：{j.jd_url}")
        lines.append(f"- **抓取状态**：{j.jd_status}\n")
        lines.append("**职责：**\n")
        lines.append(j.responsibilities or "_（无）_\n")
        lines.append("\n**要求：**\n")
        lines.append(j.requirements or "_（无）_\n")
        lines.append("\n---\n")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return json_path, md_path
