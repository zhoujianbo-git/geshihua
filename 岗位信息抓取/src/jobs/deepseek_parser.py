from __future__ import annotations
import json
import re
from typing import Optional
from openai import OpenAI
from .models import JobQuery

_SYSTEM_PROMPT = """你是岗位需求解析器。把用户的中文岗位需求解析成JSON，字段：
keywords(数组), city, salary_min(数字), salary_max(数字), salary_unit("K/月"|"元/天"|"面议"),
experience, education(本科|硕士|大专|学历不限), job_type("实习"|"全职"), exclude_keywords(数组)
只输出JSON，不要解释。无法判断的字段用null。薪资"15k以下"转成 salary_max=15,salary_unit="K/月"。"""


def _call_deepseek(text: str, config: dict):
    client = OpenAI(api_key=config["deepseek_api_key"], base_url=config["deepseek_base_url"])
    return client.chat.completions.create(
        model=config.get("deepseek_model", "deepseek-chat"),
        messages=[{"role": "system", "content": _SYSTEM_PROMPT},
                  {"role": "user", "content": text}],
        temperature=0,
    )


_EDU = ["硕士", "本科", "大专", "学历不限"]
_EXP = ["应届", "1年", "3年", "5年", "10年"]
_CITIES = ["深圳", "北京", "上海", "广州", "杭州", "成都", "武汉", "南京", "苏州", "西安", "长沙", "重庆"]


def _naive_parse(text: str) -> JobQuery:
    """DeepSeek 不可用/输出非法时的兜底解析。"""
    keywords = []
    exclude = []
    t = text
    for c in _CITIES:
        if c in t:
            t = t.replace(c, " ")
            city = c
            break
    else:
        city = None
    edu = next((e for e in _EDU if e in t), None)
    jt = "实习" if "实习" in t else ("全职" if "全职" in t else None)
    sal = re.search(r"(\d+(?:\.\d+)?)\s*[kK](?:以下|以内)", t)
    sal_max = float(sal.group(1)) if sal else None
    sal_min_m = re.search(r"(\d+(?:\.\d+)?)\s*[-~]\s*(\d+(?:\.\d+)?)\s*[kK]", t)
    if sal_min_m:
        sal_min, sal_max = float(sal_min_m.group(1)), float(sal_min_m.group(2))
    else:
        sal_min = None
    unit = "K/月" if (sal or sal_min_m) else "面议"
    # 剩余中文词作为关键词
    for w in re.findall(r"[\u4e00-\u9fa5]+|[A-Za-z]+", t):
        if w in (city or "") or w == edu or w in _EDU:
            continue
        if w in ("以下", "以内", "实习", "全职"):
            continue
        keywords.append(w)
    return JobQuery(raw_text=text, keywords=keywords or [text], city=city,
                    salary_min=sal_min, salary_max=sal_max, salary_unit=unit,
                    education=edu, job_type=jt, exclude_keywords=exclude)


def parse_requirement(text: str, config: dict) -> JobQuery:
    try:
        resp = _call_deepseek(text, config)
        content = resp.choices[0].message.content.strip()
        data = json.loads(re.sub(r"^```json|```$", "", content.strip(), flags=re.M).strip())
        return JobQuery(
            raw_text=text,
            keywords=data.get("keywords") or [text],
            city=data.get("city"),
            salary_min=data.get("salary_min"),
            salary_max=data.get("salary_max"),
            salary_unit=data.get("salary_unit") or "面议",
            experience=data.get("experience"),
            education=data.get("education"),
            job_type=data.get("job_type"),
            exclude_keywords=data.get("exclude_keywords") or [],
        )
    except Exception:
        return _naive_parse(text)
