# 四大平台岗位信息抓取工具 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建一个 Python CLI 工具，用 DeepSeek 解析自然语言岗位需求，用 Playwright 持久化登录 + XHR 拦截 + DOM 兜底抓取 BOSS/智联/前程无忧/猎聘 四平台的岗位列表与 JD/薪资，产出 JSON + Markdown 报告。

**Architecture:** 分层流水线：CLI → DeepSeek 解析 → `JobQuery` → 四个平台适配器（共享 `BrowserSession`）→ `JdExtractor`（移植历史 `split_jd`）→ `Aggregator` 去重排序 → `Reporter` 出 JSON+MD。层间用数据类传递，纯函数可单测，浏览器相关部分用夹具回放 + 手动冒烟。

**Tech Stack:** Python 3.10+、Playwright、openai SDK（DeepSeek 兼容）、pyyaml、python-dotenv、pytest。

## Global Constraints

- 平台：BOSS直聘、智联招聘、前程无忧51job、猎聘，缺一不可。
- 登录：Playwright `launch_persistent_context`，每平台独立持久化 profile，首次手动扫码。
- DeepSeek 仅做需求→结构化参数解析；JD 拆分沿用关键词标记法（移植 `final_liepin_jd.py` 的 `split_jd/clean/RESP_MARKERS/REQ_MARKERS/extract_from_html`）。
- 抓取架构：浏览器登录 + 打开搜索页 + `page.on("response")` 拦截平台 XHR JSON + DOM/JSON-LD 兜底。
- 薪资解析记录 `salary_months`（如 13 薪的 13）；去重相似度阈值 `dedup_threshold` 可配置（默认 0.85）。
- 四平台串行抓取，请求间随机 1.5–4s 延迟，每平台默认上限 30。
- JD 抓取失败不中断：`jd_status=failed`、JD 留空。
- 产物：`output/<timestamp>/jobs.json` + `report.md`，沿用 `Agent_Jobs_Guangdong_JD.md` 的概览表+逐岗位JD格式。
- 仓库说明：当前 git 仓库根在用户主目录 `C:\Users\32584`，本项目位于其子目录 `Desktop/岗位信息抓取`。所有 `git add` 必须用项目内显式路径，禁止 `git add -A`（避免暂存主目录其它未跟踪文件）。
- 提交粒度：每个 Task 结束提交一次，提交信息中文 `feat:`/`test:`/`docs:` 前缀。

---

## File Structure

```
岗位信息抓取/
  .gitignore                          # output/ profiles/ .env __pycache__ *.pyc
  README.md                            # 安装、配置、使用、手动冒烟
  requirements.txt                     # playwright openai pyyaml python-dotenv pytest
  .env.example                         # DEEPSEEK_API_KEY OUTPUT_DIR PROFILE_DIR
  config.yaml                          # 限流/dedup_threshold/默认limit/各平台url与xhr规则
  main.py                              # CLI: run / login / check
  src/jobs/
    __init__.py
    config.py                          # load_config(): 读 .env + config.yaml
    models.py                          # JobQuery, Job dataclass
    salary_parser.py                   # parse_salary() 纯函数
    jd_extractor.py                    # split_jd/clean/extract_from_html
    deepseek_parser.py                 # parse_requirement() -> JobQuery
    browser.py                         # BrowserSession
    aggregator.py                      # merge/dedup/sort
    reporter.py                        # write_json/write_markdown
    adapters/
      __init__.py
      base.py                          # JobAdapter Protocol + 共享helper
      liepin.py
      zhaopin.py
      boss.py
      job51.py
  tests/
    __init__.py
    conftest.py                        # 共享夹具路径
    test_config.py
    test_models.py
    test_salary_parser.py
    test_jd_extractor.py
    test_deepseek_parser.py
    test_aggregator.py
    test_reporter.py
    fixtures/                          # 各平台保存的 HTML/JSON
      sample_jd_jsonld.html
      zhaopin_search_sample.json
      liepin_detail_sample.html
```

---

## Task 1: 项目脚手架与配置加载

**Files:**
- Create: `requirements.txt`、`.env.example`、`config.yaml`、`.gitignore`、`src/jobs/__init__.py`、`src/jobs/config.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces: `load_config() -> dict`（合并 `.env` 与 `config.yaml`，键见下）

- [ ] **Step 1: 创建 `.gitignore`**

```gitignore
# Python
__pycache__/
*.pyc
*.pyo
.pytest_cache/
.venv/
venv/

# Secrets
.env

# Runtime artifacts
output/
profiles/
```

- [ ] **Step 2: 创建 `requirements.txt`**

```
playwright>=1.45
openai>=1.30
pyyaml>=6.0
python-dotenv>=1.0
pytest>=8.0
```

- [ ] **Step 3: 创建 `.env.example`**

```env
DEEPSEEK_API_KEY=sk-your-key-here
DEEPSEEK_BASE_URL=https://api.deepseek.com
OUTPUT_DIR=output
PROFILE_DIR=profiles
```

- [ ] **Step 4: 创建 `config.yaml`**

```yaml
# 每平台抓取上限
limit_per_platform: 30
# 请求间随机延迟(秒) [min, max]
delay_range: [1.5, 4.0]
# 去重相似度阈值(0-1)
dedup_threshold: 0.85
# DeepSeek 模型
deepseek_model: deepseek-chat
# 各平台配置(具体 xhr_endpoint 经现场探查后填入)
platforms:
  boss:
    login_url: https://login.zhipin.com/
    search_url: https://www.zhipin.com/web/geek/job?query={q}&city={city}
    xhr_endpoint_pattern: ""
  zhaopin:
    login_url: https://passport.zhaopin.com/
    search_url: https://sou.zhaopin.com/?kw={q}&jl={city}
    xhr_endpoint_pattern: "fe-api.zhaopin.com"
  job51:
    login_url: https://login.51job.com/
    search_url: https://we.51job.com/pc/search?keyword={q}&jobArea={city}
    xhr_endpoint_pattern: ""
  liepin:
    login_url: https://login.liepin.com/
    search_url: https://www.liepin.com/zhaopin/?key={q}&dqs={city}
    xhr_endpoint_pattern: "api-c.liepin.com"
    detail_url: https://www.liepin.com/lptjob/{job_id}
```

- [ ] **Step 5: 创建 `src/jobs/__init__.py`（空）与 `tests/__init__.py`（空）**

- [ ] **Step 5b: 安装依赖（一次性，后续任务复用）**

Run: `pip install -r requirements.txt`
Expected: 安装 playwright/openai/pyyaml/python-dotenv/pytest 成功。

- [ ] **Step 6: 写失败测试 `tests/test_config.py`**

```python
import os
from src.jobs.config import load_config

def test_load_config_merges_env_and_yaml(tmp_path, monkeypatch):
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(
        "limit_per_platform: 5\n"
        "dedup_threshold: 0.9\n"
        "platforms:\n"
        "  liepin:\n"
        "    detail_url: https://www.liepin.com/lptjob/{job_id}\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    monkeypatch.chdir(tmp_path)  # 让 load_dotenv() 在临时目录找 .env（此处无 .env，不污染）

    cfg = load_config(config_path=str(cfg_file))

    assert cfg["limit_per_platform"] == 5
    assert cfg["dedup_threshold"] == 0.9
    assert cfg["deepseek_api_key"] == "test-key"
    assert cfg["platforms"]["liepin"]["detail_url"] == "https://www.liepin.com/lptjob/{job_id}"
```

- [ ] **Step 7: 运行测试确认失败**

Run: `python -m pytest tests/test_config.py -v`
Expected: FAIL（`ModuleNotFoundError: src.jobs.config`）

- [ ] **Step 8: 实现 `src/jobs/config.py`**

```python
import os
import yaml
from dotenv import load_dotenv

_DEFAULT_CONFIG_PATH = "config.yaml"


def load_config(config_path: str = _DEFAULT_CONFIG_PATH) -> dict:
    load_dotenv()
    with open(config_path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    cfg["deepseek_api_key"] = os.getenv("DEEPSEEK_API_KEY")
    cfg["deepseek_base_url"] = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    cfg["output_dir"] = os.getenv("OUTPUT_DIR", "output")
    cfg["profile_dir"] = os.getenv("PROFILE_DIR", "profiles")
    return cfg
```

- [ ] **Step 9: 运行测试确认通过**

Run: `python -m pytest tests/test_config.py -v`
Expected: PASS

- [ ] **Step 10: 提交**

```bash
git add .gitignore requirements.txt .env.example config.yaml src/jobs/__init__.py src/jobs/config.py tests/__init__.py tests/test_config.py
git commit -m "feat: 项目脚手架与配置加载"
```

---

## Task 2: 数据模型 JobQuery / Job

**Files:**
- Create: `src/jobs/models.py`
- Test: `tests/test_models.py`

**Interfaces:**
- Produces: `JobQuery`（字段见下）、`Job`（字段见下）；`Job.to_dict()`、`JobQuery.to_dict()`

- [ ] **Step 1: 写失败测试 `tests/test_models.py`**

```python
from src.jobs.models import JobQuery, Job

def test_jobquery_defaults():
    q = JobQuery(raw_text="深圳 AI 实习", keywords=["AI"], city="深圳")
    assert q.salary_min is None
    assert q.salary_unit == "面议"  # 默认未指定时
    assert q.limit_per_platform == 30
    assert q.exclude_keywords == []

def test_job_to_dict_roundtrip():
    j = Job(
        platform="liepin", title="AI实习生", company="某公司", location="深圳-南山区",
        salary_raw="200-300元/天", salary_min=200.0, salary_max=300.0,
        salary_months=None, experience="实习", education="本科",
        jd_url="https://www.liepin.com/lptjob/123", responsibilities="做AI",
        requirements="会Python", jd_status="ok",
    )
    d = j.to_dict()
    assert d["platform"] == "liepin"
    assert d["salary_months"] is None
    assert d["jd_status"] == "ok"
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_models.py -v`
Expected: FAIL（`ModuleNotFoundError`）

- [ ] **Step 3: 实现 `src/jobs/models.py`**

```python
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Literal, Optional


@dataclass
class JobQuery:
    raw_text: str
    keywords: list[str] = field(default_factory=list)
    city: Optional[str] = None
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    salary_unit: Literal["K/月", "元/天", "面议"] = "面议"
    experience: Optional[str] = None
    education: Optional[str] = None
    job_type: Optional[str] = None  # 实习 | 全职 | None
    exclude_keywords: list[str] = field(default_factory=list)
    limit_per_platform: int = 30

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Job:
    platform: str
    title: str
    company: str
    location: str
    salary_raw: str
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    salary_months: Optional[int] = None
    experience: Optional[str] = None
    education: Optional[str] = None
    jd_url: str = ""
    responsibilities: str = ""
    requirements: str = ""
    jd_status: Literal["ok", "failed", "skipped"] = "skipped"
    fetched_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    def to_dict(self) -> dict:
        return asdict(self)
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_models.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/jobs/models.py tests/test_models.py
git commit -m "feat: JobQuery/Job 数据模型"
```

---

## Task 3: 薪资解析器

**Files:**
- Create: `src/jobs/salary_parser.py`
- Test: `tests/test_salary_parser.py`

**Interfaces:**
- Consumes: 无
- Produces: `parse_salary(raw: str) -> tuple[Optional[float], Optional[float], Optional[int], Literal["K/月","元/天","面议"]]`，返回 `(min, max, months, unit)`

- [ ] **Step 1: 写失败测试 `tests/test_salary_parser.py`**

```python
from src.jobs.salary_parser import parse_salary

def test_daily_range():
    assert parse_salary("100-200元/天") == (100.0, 200.0, None, "元/天")

def test_daily_single():
    assert parse_salary("200元/天") == (200.0, 200.0, None, "元/天")

def test_monthly_k_with_months():
    assert parse_salary("15-25K·13薪") == (15.0, 25.0, 13, "K/月")

def test_monthly_k_no_months():
    assert parse_salary("20-40K") == (20.0, 40.0, None, "K/月")

def test_negotiable():
    assert parse_salary("薪资面议") == (None, None, None, "面议")

def test_empty():
    assert parse_salary("") == (None, None, None, "面议")

def test_k_lowercase_with_months():
    assert parse_salary("15-25k·14薪") == (15.0, 25.0, 14, "K/月")
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_salary_parser.py -v`
Expected: FAIL（`ModuleNotFoundError`）

- [ ] **Step 3: 实现 `src/jobs/salary_parser.py`**

```python
from __future__ import annotations
import re
from typing import Literal, Optional

Unit = Literal["K/月", "元/天", "面议"]

_MONTHS_RE = re.compile(r"[·•]\s*(\d{1,2})\s*薪")
_RANGE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*[-~]\s*(\d+(?:\.\d+)?)")
_SINGLE_RE = re.compile(r"(\d+(?:\.\d+)?)")
_K_RE = re.compile(r"[kK]")
_DAY_RE = re.compile(r"元\s*/\s*天|元/天|日")


def parse_salary(raw: str):
    """解析薪资串 -> (min, max, months, unit)。无法识别视为面议。"""
    if not raw:
        return None, None, None, "面议"
    if "面议" in raw or " negotiab" in raw.lower():
        return None, None, None, "面议"

    is_day = bool(_DAY_RE.search(raw))
    is_k = bool(_K_RE.search(raw))
    unit: Unit = "元/天" if is_day else ("K/月" if is_k else "K/月")

    months = None
    m = _MONTHS_RE.search(raw)
    if m:
        months = int(m.group(1))

    rng = _RANGE_RE.search(raw)
    if rng:
        lo, hi = float(rng.group(1)), float(rng.group(2))
    else:
        s = _SINGLE_RE.search(raw)
        if s:
            lo = hi = float(s.group(1))
        else:
            return None, None, None, "面议"
    return lo, hi, months, unit
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_salary_parser.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/jobs/salary_parser.py tests/test_salary_parser.py
git commit -m "feat: 薪资解析器(含发薪月数)"
```

---

## Task 4: JD 提取器（移植历史 split_jd）

**Files:**
- Create: `src/jobs/jd_extractor.py`、`tests/fixtures/sample_jd_jsonld.html`
- Test: `tests/test_jd_extractor.py`

**Interfaces:**
- Consumes: 无
- Produces: `clean(text) -> str`、`split_jd(desc) -> tuple[str, str]`（responsibilities, requirements）、`extract_from_html(html) -> tuple[str, str]`

- [ ] **Step 1: 写夹具 `tests/fixtures/sample_jd_jsonld.html`**

```html
<html><head>
<script type="application/ld+json">{"@type":"JobPosting","description":"岗位职责：1. 负责AI Agent开发\n2. 对接业务\n任职要求：1. 本科及以上\n2. 会Python"}</script>
</head><body>visible</body></html>
```

- [ ] **Step 2: 写失败测试 `tests/test_jd_extractor.py`**

```python
import os
from pathlib import Path
from src.jobs.jd_extractor import clean, split_jd, extract_from_html

FIX = Path(__file__).parent / "fixtures"

def test_clean_strips_tags():
    assert clean("<p>你好\u00a0</p>") == "你好"

def test_split_jd_with_markers():
    desc = "岗位职责：做AI\n任职要求：会Python"
    resp, req = split_jd(desc)
    assert "做AI" in resp
    assert "会Python" in req

def test_split_jd_no_markers_heuristic():
    desc = "AAA\nBBB\nCCC\nDDD\nEEE\nFFF\nGGG\nHHH\nIII\nJJJ"
    resp, req = split_jd(desc)
    assert resp and req

def test_extract_from_jsonld():
    html = (FIX / "sample_jd_jsonld.html").read_text(encoding="utf-8")
    resp, req = extract_from_html(html)
    assert "AI Agent" in resp
    assert "Python" in req
```

- [ ] **Step 3: 运行测试确认失败**

Run: `python -m pytest tests/test_jd_extractor.py -v`
Expected: FAIL（`ModuleNotFoundError`）

- [ ] **Step 4: 实现 `src/jobs/jd_extractor.py`**（移植自历史 `final_liepin_jd.py`，逻辑不变）

```python
from __future__ import annotations
import json
import re

RESP_MARKERS = [
    "岗位职责", "工作职责", "职位描述", "工作内容", "职责描述", "主要职责",
    "岗位描述", "核心工作", "你将参与", "你会参与", "你将做什么", "你要做什么",
    "你将会", "工作重点", "负责什么", "具体职责", "工作范围", "你的工作",
]
REQ_MARKERS = [
    "任职要求", "岗位要求", "职位要求", "任职资格", "应聘条件", "工作要求",
    "我们需要", "我们希望", "我们寻找", "理想经验", "希望你具备", "希望你",
    "任职条件", "加分项", "基本要求", "我们期待", "我们希望你",
]


def clean(desc: str) -> str:
    desc = re.sub(r"<[^>]+>", " ", desc)
    desc = desc.replace("\u00a0", " ").replace("\u200b", "").strip()
    desc = re.sub(r"[ \t]+", " ", desc)
    desc = re.sub(r"\n\s*\n+", "\n", desc)
    return desc.strip()


def _fix_json(text: str) -> str:
    out, in_string, i = [], False, 0
    while i < len(text):
        ch = text[i]
        if ch == '"' and (i == 0 or text[i-1] != '\\'):
            in_string = not in_string
        if in_string and ch in '\n\r\t':
            out.append(' ')
            i += 1
            continue
        out.append(ch)
        i += 1
    return ''.join(out)


def _first_marker_idx(text, markers):
    best = -1
    for kw in markers:
        idx = text.find(kw)
        if idx > -1 and (best == -1 or idx < best):
            best = idx
    return best


def _after(idx, markers, desc):
    for kw in markers:
        if desc.startswith(kw, idx):
            return idx + len(kw)
    return idx + 4


def split_jd(desc: str):
    """拆分 cleaned description -> (responsibilities, requirements)。"""
    resp, req = "", ""
    if not desc:
        return resp, req
    resp_idx = _first_marker_idx(desc, RESP_MARKERS)
    req_idx = _first_marker_idx(desc, REQ_MARKERS)
    if resp_idx > -1 and req_idx > -1:
        if resp_idx < req_idx:
            resp = desc[_after(resp_idx, RESP_MARKERS, desc):req_idx].strip()
            req = desc[_after(req_idx, REQ_MARKERS, desc):].strip()
        else:
            req = desc[_after(req_idx, REQ_MARKERS, desc):resp_idx].strip()
            resp = desc[_after(resp_idx, RESP_MARKERS, desc):].strip()
    elif resp_idx > -1:
        resp = desc[_after(resp_idx, RESP_MARKERS, desc):].strip()
    elif req_idx > -1:
        req = desc[_after(req_idx, REQ_MARKERS, desc):].strip()
    else:
        resp = desc[:len(desc) * 3 // 5].strip()
        req = desc[len(desc) * 3 // 5:].strip()

    for key in ("resp", "req"):
        v = locals()[key]
        v = re.split(r"(截止日期[:：]|招聘人数[:：])", v)[0].strip()
        v = re.sub(r"^\d+[、.．\)）]\s*", "", v, flags=re.M)
        v = re.sub(r"^[-•·∙]\s*", "", v, flags=re.M)
        v = v.strip()
        if key == "resp":
            resp = v
        else:
            req = v
    return resp, req


def extract_from_html(html: str):
    # 1) JSON-LD JobPosting
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        if 'JobPosting' not in block:
            continue
        try:
            data = json.loads(_fix_json(block))
            desc = data.get("description", "") or ""
            if desc:
                return split_jd(clean(desc))
        except Exception:
            continue
    # 2) 可见 HTML 文本兜底
    body = re.sub(r"<script.*?</script>", " ", html, flags=re.S)
    body = re.sub(r"<style.*?</style>", " ", body, flags=re.S)
    body = re.sub(r"<[^>]+>", "\n", body)
    body = clean(body)
    for kw in ["职位描述", "岗位职责", "工作职责"]:
        idx = body.find(kw)
        if idx > -1:
            return split_jd(body[idx:idx + 3000])
    return "", ""
```

- [ ] **Step 5: 运行测试确认通过**

Run: `python -m pytest tests/test_jd_extractor.py -v`
Expected: PASS

- [ ] **Step 6: 提交**

```bash
git add src/jobs/jd_extractor.py tests/test_jd_extractor.py tests/fixtures/sample_jd_jsonld.html
git commit -m "feat: JD提取器(移植split_jd/JSON-LD兜底)"
```

---

## Task 5: DeepSeek 需求解析

**Files:**
- Create: `src/jobs/deepseek_parser.py`
- Test: `tests/test_deepseek_parser.py`

**Interfaces:**
- Consumes: `config` dict（`deepseek_api_key`、`deepseek_base_url`、`deepseek_model`）、`JobQuery`
- Produces: `parse_requirement(text: str, config: dict) -> JobQuery`

- [ ] **Step 1: 写失败测试 `tests/test_deepseek_parser.py`**

```python
from unittest.mock import patch, MagicMock
from src.jobs.deepseek_parser import parse_requirement, _naive_parse

def test_naive_parse_fallback():
    q = _naive_parse("深圳 AI Agent 实习 15k以下 硕士")
    assert q.city == "深圳"
    assert q.salary_max == 15.0
    assert q.education == "硕士"
    assert q.job_type == "实习"
    assert "AI" in q.keywords

def test_parse_requirement_uses_api_and_parses_json():
    cfg = {"deepseek_api_key": "k", "deepseek_base_url": "https://api.deepseek.com",
           "deepseek_model": "deepseek-chat"}
    fake = MagicMock()
    fake.choices = [MagicMock(message=MagicMock(content='{"keywords":["AI"],"city":"深圳","salary_max":15,"salary_unit":"K/月","job_type":"实习","education":"硕士"}'))]
    with patch("src.jobs.deepseek_parser._call_deepseek", return_value=fake) as m:
        q = parse_requirement("深圳 AI Agent 实习 15k以下 硕士", cfg)
    assert m.called
    assert q.city == "深圳"
    assert q.salary_max == 15.0
    assert q.education == "硕士"

def test_parse_requirement_falls_back_on_bad_json():
    cfg = {"deepseek_api_key": "k", "deepseek_base_url": "https://api.deepseek.com",
           "deepseek_model": "deepseek-chat"}
    fake = MagicMock()
    fake.choices = [MagicMock(message=MagicMock(content="not json"))]
    with patch("src.jobs.deepseek_parser._call_deepseek", return_value=fake):
        q = parse_requirement("深圳 AI 实习", cfg)
    assert q.city == "深圳"  # 朴素回退
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_deepseek_parser.py -v`
Expected: FAIL（`ModuleNotFoundError`）

- [ ] **Step 3: 实现 `src/jobs/deepseek_parser.py`**

```python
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
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_deepseek_parser.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/jobs/deepseek_parser.py tests/test_deepseek_parser.py
git commit -m "feat: DeepSeek需求解析+朴素回退"
```

---

## Task 6: BrowserSession（持久化登录）

**Files:**
- Create: `src/jobs/browser.py`
- Test: 纯函数部分 `tests/test_browser_helpers.py`（登录态检测/URL匹配可单测）；浏览器驱动部分做手动冒烟（见 README，Task 15）

**Interfaces:**
- Consumes: `config`（`profile_dir`、平台 `login_url`）
- Produces: `BrowserSession`（`start()`、`new_page()`、`stop()`、`login(platform_cfg)`）、纯函数 `is_login_expired(page_text) -> bool`、`url_matches_pattern(url, pattern) -> bool`

- [ ] **Step 1: 写失败测试 `tests/test_browser_helpers.py`**

```python
from src.jobs.browser import is_login_expired, url_matches_pattern

def test_login_expired_detects_keywords():
    assert is_login_expired("请扫码登录后查看")
    assert is_login_expired("请完成验证")
    assert not is_login_expired("岗位职责：负责AI开发")

def test_url_matches_pattern():
    assert url_matches_pattern("https://fe-api.zhaopin.com/c/i/search/positions", "fe-api.zhaopin.com")
    assert not url_matches_pattern("https://www.zhaopin.com/", "fe-api.zhaopin.com")
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_browser_helpers.py -v`
Expected: FAIL（`ModuleNotFoundError`）

- [ ] **Step 3: 实现 `src/jobs/browser.py`**

```python
from __future__ import annotations
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, Page

_EXPIRED_KEYWORDS = ["扫码登录", "请登录", "请完成验证", "滑动验证", "登录后查看"]


def is_login_expired(page_text: str) -> bool:
    return any(k in page_text for k in _EXPIRED_KEYWORDS)


def url_matches_pattern(url: str, pattern: str) -> bool:
    return bool(pattern) and pattern in url


class BrowserSession:
    """Playwright 持久化 context 封装。每平台独立 profile 子目录。"""

    def __init__(self, config: dict):
        self.config = config
        self._pw = None
        self._ctx = None

    def _profile_dir(self, platform: str) -> str:
        base = self.config.get("profile_dir", "profiles")
        p = os.path.join(base, platform)
        Path(p).mkdir(parents=True, exist_ok=True)
        return p

    def start(self, platform: str):
        self._pw = sync_playwright().start()
        self._ctx = self._pw.chromium.launch_persistent_context(
            user_data_dir=self._profile_dir(platform),
            headless=False,
            locale="zh-CN",
            viewport={"width": 1366, "height": 800},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        )
        return self

    def new_page(self) -> Page:
        if self._ctx is None:
            raise RuntimeError("BrowserSession 未 start")
        return self._ctx.new_page()

    def login(self, platform_cfg: dict, timeout_ms: int = 180000):
        """打开登录页，等待用户扫码完成（靠登录页 URL 跳走判定）。"""
        page = self.new_page()
        page.goto(platform_cfg["login_url"])
        origin = platform_cfg["login_url"]
        page.wait_for_url(lambda url: url != origin and "login" not in url, timeout=timeout_ms)

    def stop(self):
        if self._ctx:
            self._ctx.close()
        if self._pw:
            self._pw.stop()
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_browser_helpers.py -v`
Expected: PASS

- [ ] **Step 5: 安装 Playwright 浏览器（一次性）**

Run: `python -m playwright install chromium`
Expected: 下载完成无报错。

- [ ] **Step 6: 手动冒烟（登录态）——记录在 README，这里先验证可启动**

Run: `python -c "from src.jobs.browser import BrowserSession; from src.jobs.config import load_config; s=BrowserSession(load_config()); s.start('liepin'); s.stop()"`，应弹出一个浏览器窗口后关闭。

- [ ] **Step 7: 提交**

```bash
git add src/jobs/browser.py tests/test_browser_helpers.py
git commit -m "feat: BrowserSession持久化登录+纯函数helper"
```

---

## Task 7: 适配器基类与共享 helper

**Files:**
- Create: `src/jobs/adapters/__init__.py`、`src/jobs/adapters/base.py`
- Test: `tests/test_adapter_base.py`

**Interfaces:**
- Consumes: `JobQuery`、`Job`、`BrowserSession`、`parse_salary`
- Produces: `JobAdapter` Protocol（`platform_name`、`search(query, session)->list[Job]`、`fetch_jd(job, session)->None`）、`random_delay(cfg)`、`paginate(page_idx)`

- [ ] **Step 1: 写失败测试 `tests/test_adapter_base.py`**

```python
from src.jobs.adapters.base import random_delay, JobAdapter, parse_job_salary_fields

def test_random_delay_in_range():
    for _ in range(20):
        d = random_delay({"delay_range": [1.5, 4.0]})
        assert 1.5 <= d <= 4.0

def test_parse_job_salary_fields():
    fields = parse_job_salary_fields("15-25K·13薪")
    assert fields == {"salary_raw": "15-25K·13薪", "salary_min": 15.0, "salary_max": 25.0, "salary_months": 13}
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_adapter_base.py -v`
Expected: FAIL（`ModuleNotFoundError`）

- [ ] **Step 3: 实现 `src/jobs/adapters/__init__.py`（空）与 `src/jobs/adapters/base.py`**

```python
from __future__ import annotations
import random
import time
from typing import Protocol
from ..models import Job, JobQuery
from ..salary_parser import parse_salary
from ..browser import BrowserSession


class JobAdapter(Protocol):
    platform_name: str

    def search(self, query: JobQuery, session: BrowserSession) -> list[Job]: ...
    def fetch_jd(self, job: Job, session: BrowserSession) -> None: ...


def random_delay(config: dict) -> float:
    lo, hi = config.get("delay_range", [1.5, 4.0])
    d = random.uniform(lo, hi)
    time.sleep(d)
    return d


def parse_job_salary_fields(raw: str) -> dict:
    lo, hi, months, _unit = parse_salary(raw)
    return {"salary_raw": raw, "salary_min": lo, "salary_max": hi, "salary_months": months}


def paginate(page_idx: int) -> None:
    """翻页占位：由各适配器具体实现。基类仅提供签名约定。"""
    raise NotImplementedError
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_adapter_base.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/jobs/adapters/__init__.py src/jobs/adapters/base.py tests/test_adapter_base.py
git commit -m "feat: 适配器基类与共享helper"
```

---

## Task 8: 猎聘适配器（首个，已有历史经验）

**Files:**
- Create: `src/jobs/adapters/liepin.py`、`tests/fixtures/liepin_detail_sample.html`
- Test: `tests/test_liepin_adapter.py`（用夹具回放，不联网）

**Interfaces:**
- Consumes: `JobQuery`、`BrowserSession`、`extract_from_html`、`parse_job_salary_fields`、`config["platforms"]["liepin"]`
- Produces: `LiepinAdapter`（实现 `JobAdapter`）

- [ ] **Step 1: 写夹具 `tests/fixtures/liepin_detail_sample.html`**

```html
<html><head>
<script type="application/ld+json">{"@type":"JobPosting","description":"岗位职责：负责AI Agent的开发与对接，完成业务需求\n任职要求：本科及以上学历，熟练使用Python编程语言"}</script>
</head><body>
<div class="job-title-box">AI Agent开发实习生</div>
<div class="job-item">深圳-南山区 · 200-300元/天 · 本科 · 实习</div>
</body></html>
```

- [ ] **Step 2: 写失败测试 `tests/test_liepin_adapter.py`**

```python
from pathlib import Path
from unittest.mock import MagicMock
from src.jobs.adapters.liepin import LiepinAdapter
from src.jobs.models import Job, JobQuery

FIX = Path(__file__).parent / "fixtures"

def test_parse_detail_html_to_job():
    html = (FIX / "liepin_detail_sample.html").read_text(encoding="utf-8")
    job = Job(platform="liepin", title="AI Agent开发实习生", company="某公司",
              location="深圳-南山区", salary_raw="200-300元/天",
              jd_url="https://www.liepin.com/lptjob/123")
    ad = LiepinAdapter({"search_url": "x", "detail_url": "x"})
    ad._fill_jd_from_html(job, html)
    assert job.responsibilities
    assert "Python" in job.requirements
    assert job.jd_status == "ok"

def test_build_search_url():
    ad = LiepinAdapter({"search_url": "https://www.liepin.com/zhaopin/?key={q}&dqs={city}",
                        "detail_url": "https://www.liepin.com/lptjob/{job_id}"})
    q = JobQuery(raw_text="x", keywords=["AI"], city="深圳")
    url = ad.build_search_url(q)
    assert "key=AI" in url and "dqs=深圳" in url
```

- [ ] **Step 3: 运行测试确认失败**

Run: `python -m pytest tests/test_liepin_adapter.py -v`
Expected: FAIL（`ModuleNotFoundError`）

- [ ] **Step 4: 实现 `src/jobs/adapters/liepin.py`**

```python
from __future__ import annotations
import re
from ..models import Job, JobQuery
from ..browser import BrowserSession, url_matches_pattern
from ..jd_extractor import extract_from_html
from .base import JobAdapter, random_delay, parse_job_salary_fields


class LiepinAdapter:
    platform_name = "liepin"

    def __init__(self, platform_cfg: dict):
        self.cfg = platform_cfg

    def build_search_url(self, query: JobQuery) -> str:
        q = "+".join(query.keywords) if query.keywords else ""
        return self.cfg["search_url"].format(q=q, city=query.city or "")

    def search(self, query: JobQuery, session: BrowserSession) -> list[Job]:
        """打开搜索页，拦截 XHR 拿岗位列表；XHR 未命中则回退从搜索页 DOM 取 job id。"""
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
        page.goto(self.build_search_url(query))
        page.wait_for_load_state("networkidle")
        random_delay(session.config)

        jobs = []
        for item in captured[: query.limit_per_platform]:
            jobs.append(self._dict_to_job(item))
        if not jobs:
            jobs = self._fallback_from_dom(page, query.limit_per_platform)
        return jobs

    def _extract_jobs_from_json(self, data: dict) -> list[dict]:
        """从猎聘搜索 XHR JSON 提取岗位项。字段名待现场探查确认，先用常见键。"""
        arr = data.get("data", {}).get("data", {}).get("jobCardList") or \
              data.get("data", {}).get("list") or []
        out = []
        for j in arr:
            out.append({
                "job_id": j.get("jobId") or j.get("id"),
                "title": j.get("jobTitle") or j.get("title", ""),
                "company": (j.get("compName") or j.get("companyName") or {}).get("compName", "")
                           if isinstance(j.get("compName") or j.get("companyName"), dict)
                           else (j.get("compName") or j.get("companyName") or ""),
                "location": j.get("jobCitys") or j.get("city", ""),
                "salary": j.get("salary") or "",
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
        jd_url = self.cfg["detail_url"].format(job_id=job_id) if job_id else ""
        s = parse_job_salary_fields(item.get("salary", ""))
        return Job(platform="liepin", title=item.get("title", ""), company=item.get("company", ""),
                   location=item.get("location", ""), jd_url=jd_url, **s)

    def fetch_jd(self, job: Job, session: BrowserSession) -> None:
        page = session.new_page()
        try:
            page.goto(job.jd_url)
            page.wait_for_load_state("networkidle")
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
```

- [ ] **Step 5: 运行测试确认通过**

Run: `python -m pytest tests/test_liepin_adapter.py -v`
Expected: PASS

- [ ] **Step 6: 提交**

```bash
git add src/jobs/adapters/liepin.py tests/test_liepin_adapter.py tests/fixtures/liepin_detail_sample.html
git commit -m "feat: 猎聘适配器(XHR拦截+DOM兜底)"
```

---

## Task 9: 智联适配器

**Files:**
- Create: `src/jobs/adapters/zhaopin.py`、`tests/fixtures/zhaopin_search_sample.json`
- Test: `tests/test_zhaopin_adapter.py`

**Interfaces:**
- Consumes: 同 Task 8 的基础件
- Produces: `ZhaopinAdapter`

- [ ] **Step 1: 写夹具 `tests/fixtures/zhaopin_search_sample.json`**（基于历史 `zhaopin_api.json` 的真实结构）

```json
{"code":200,"data":{"results":[{"jobName":"AI实习生","city":{"display":"深圳-南山区"},"salary":"200-300元/天","education":"本科","workYear":"实习","company":{"name":"某公司"},"number":"CZ123"}],"numTotal":1}}
```

- [ ] **Step 2: 写失败测试 `tests/test_zhaopin_adapter.py`**

```python
import json
from pathlib import Path
from src.jobs.adapters.zhaopin import ZhaopinAdapter

FIX = Path(__file__).parent / "fixtures"

def test_extract_jobs_from_json():
    data = json.loads((FIX / "zhaopin_search_sample.json").read_text(encoding="utf-8"))
    ad = ZhaopinAdapter({"search_url": "https://sou.zhaopin.com/?kw={q}&jl={city}",
                         "xhr_endpoint_pattern": "fe-api.zhaopin.com"})
    items = ad._extract_jobs_from_json(data)
    assert items[0]["title"] == "AI实习生"
    assert items[0]["salary"] == "200-300元/天"
    assert items[0]["job_id"] == "CZ123"

def test_dict_to_job():
    ad = ZhaopinAdapter({"search_url": "x", "xhr_endpoint_pattern": "fe-api.zhaopin.com",
                         "detail_url": "https://jobs.zhaopin.com/{job_id}.htm"})
    item = {"job_id": "CZ1", "title": "T", "company": "C", "location": "深圳", "salary": "20-40K"}
    job = ad._dict_to_job(item)
    assert job.salary_min == 20.0 and job.salary_max == 40.0
    assert job.jd_url == "https://jobs.zhaopin.com/CZ1.htm"
```

- [ ] **Step 3: 运行测试确认失败**

Run: `python -m pytest tests/test_zhaopin_adapter.py -v`
Expected: FAIL

- [ ] **Step 4: 实现 `src/jobs/adapters/zhaopin.py`**

```python
from __future__ import annotations
from ..models import Job, JobQuery
from ..browser import BrowserSession, url_matches_pattern
from ..jd_extractor import extract_from_html
from .base import random_delay, parse_job_salary_fields


class ZhaopinAdapter:
    platform_name = "zhaopin"

    def __init__(self, platform_cfg: dict):
        self.cfg = platform_cfg

    def build_search_url(self, query: JobQuery) -> str:
        q = "+".join(query.keywords) if query.keywords else ""
        return self.cfg["search_url"].format(q=q, city=query.city or "")

    def search(self, query: JobQuery, session: BrowserSession) -> list[Job]:
        page = session.new_page()
        captured: list[dict] = []

        def on_response(resp):
            if url_matches_pattern(resp.url, self.cfg.get("xhr_endpoint_pattern", "")):
                try:
                    captured.extend(self._extract_jobs_from_json(resp.json()))
                except Exception:
                    pass

        page.on("response", on_response)
        page.goto(self.build_search_url(query))
        page.wait_for_load_state("networkidle")
        random_delay(session.config)
        return [self._dict_to_job(it) for it in captured[: query.limit_per_platform]]

    def _extract_jobs_from_json(self, data: dict) -> list[dict]:
        results = (data.get("data") or {}).get("results") or []
        out = []
        for j in results:
            city = j.get("city")
            city_disp = city.get("display") if isinstance(city, dict) else (city or "")
            comp = j.get("company") or {}
            out.append({
                "job_id": j.get("number") or j.get("id"),
                "title": j.get("jobName", ""),
                "company": comp.get("name", "") if isinstance(comp, dict) else str(comp),
                "location": city_disp,
                "salary": j.get("salary", ""),
                "education": j.get("education"),
                "experience": j.get("workYear"),
            })
        return out

    def _dict_to_job(self, item: dict) -> Job:
        job_id = item.get("job_id")
        jd_url = self.cfg.get("detail_url", "").format(job_id=job_id) if job_id else ""
        s = parse_job_salary_fields(item.get("salary", ""))
        return Job(platform="zhaopin", title=item.get("title", ""), company=item.get("company", ""),
                   location=item.get("location", ""), education=item.get("education"),
                   experience=item.get("experience"), jd_url=jd_url, **s)

    def fetch_jd(self, job: Job, session: BrowserSession) -> None:
        if not job.jd_url:
            job.jd_status = "skipped"
            return
        page = session.new_page()
        try:
            page.goto(job.jd_url)
            page.wait_for_load_state("networkidle")
            resp, req = extract_from_html(page.content())
            job.responsibilities, job.requirements = resp[:800], req[:800]
            job.jd_status = "ok" if (len(resp) > 20 or len(req) > 20) else "failed"
        except Exception:
            job.jd_status = "failed"
        finally:
            random_delay(session.config)
```

- [ ] **Step 5: 运行测试确认通过**

Run: `python -m pytest tests/test_zhaopin_adapter.py -v`
Expected: PASS

- [ ] **Step 6: 现场探查并回填 `config.yaml` 智联 `detail_url` 与确认 `xhr_endpoint_pattern`**

Run（手动，headed）：用 `login` 子命令（Task 14 实现）登录智联后，访问 `https://sou.zhaopin.com/?kw=AI&jl=深圳`，在 DevTools Network 面板找到返回 `{"data":{"results":[...]}}` 的请求 host/path，把 host 填入 `config.yaml` 的 `zhaopin.xhr_endpoint_pattern`，并把详情页 URL 规律填入 `zhaopin.detail_url`（若 51job 模板不同则补 `detail_url` 字段到 `config.yaml`）。
Expected: 配置项不再是空串/占位。

- [ ] **Step 7: 提交**

```bash
git add src/jobs/adapters/zhaopin.py tests/test_zhaopin_adapter.py tests/fixtures/zhaopin_search_sample.json config.yaml
git commit -m "feat: 智联适配器(XHR results解析)"
```

---

## Task 10: BOSS 适配器

**Files:**
- Create: `src/jobs/adapters/boss.py`
- Test: `tests/test_boss_adapter.py`

**Interfaces:**
- Consumes: 同基础件
- Produces: `BossAdapter`

- [ ] **Step 1: 写失败测试 `tests/test_boss_adapter.py`**

```python
from src.jobs.adapters.boss import BossAdapter
from src.jobs.models import JobQuery

def test_build_search_url():
    ad = BossAdapter({"search_url": "https://www.zhipin.com/web/geek/job?query={q}&city={city}",
                       "xhr_endpoint_pattern": ""})
    q = JobQuery(raw_text="x", keywords=["AI"], city="深圳")
    url = ad.build_search_url(q)
    assert "query=AI" in url and "city=深圳" in url

def test_dict_to_job():
    ad = BossAdapter({"search_url": "x", "xhr_endpoint_pattern": "x", "detail_url": "https://www.zhipin.com/job_detail/{job_id}.html"})
    job = ad._dict_to_job({"job_id": "J1", "title": "T", "company": "C", "location": "深圳", "salary": "20-40K"})
    assert job.salary_max == 40.0
    assert job.jd_url.endswith("J1.html")
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_boss_adapter.py -v`
Expected: FAIL

- [ ] **Step 3: 实现 `src/jobs/adapters/boss.py`**

```python
from __future__ import annotations
from ..models import Job, JobQuery
from ..browser import BrowserSession, url_matches_pattern
from ..jd_extractor import extract_from_html
from .base import random_delay, parse_job_salary_fields


class BossAdapter:
    platform_name = "boss"

    def __init__(self, platform_cfg: dict):
        self.cfg = platform_cfg

    def build_search_url(self, query: JobQuery) -> str:
        q = "+".join(query.keywords) if query.keywords else ""
        return self.cfg["search_url"].format(q=q, city=query.city or "")

    def search(self, query: JobQuery, session: BrowserSession) -> list[Job]:
        page = session.new_page()
        captured: list[dict] = []

        def on_response(resp):
            if url_matches_pattern(resp.url, self.cfg.get("xhr_endpoint_pattern", "")):
                try:
                    captured.extend(self._extract_jobs_from_json(resp.json()))
                except Exception:
                    pass

        page.on("response", on_response)
        page.goto(self.build_search_url(query))
        page.wait_for_load_state("networkidle")
        random_delay(session.config)
        return [self._dict_to_job(it) for it in captured[: query.limit_per_platform]]

    def _extract_jobs_from_json(self, data: dict) -> list[dict]:
        # BOSS 搜索 XHR 字段名待现场探查确认；先用常见结构兼容多种键。
        arr = data.get("zpData", {}).get("jobList") or data.get("data", {}).get("list") or []
        out = []
        for j in arr:
            out.append({
                "job_id": j.get("encryptJobId") or j.get("jobId") or j.get("id"),
                "title": j.get("jobName") or j.get("postName", ""),
                "company": (j.get("brandName") or j.get("bossBrand") or {}).get("name", "")
                           if isinstance(j.get("brandName") or j.get("bossBrand"), dict)
                           else (j.get("brandName") or ""),
                "location": j.get("cityName") or j.get("locationName", ""),
                "salary": j.get("salaryDesc") or j.get("salary", ""),
            })
        return out

    def _dict_to_job(self, item: dict) -> Job:
        job_id = item.get("job_id")
        jd_url = self.cfg.get("detail_url", "").format(job_id=job_id) if job_id else ""
        s = parse_job_salary_fields(item.get("salary", ""))
        return Job(platform="boss", title=item.get("title", ""), company=item.get("company", ""),
                   location=item.get("location", ""), jd_url=jd_url, **s)

    def fetch_jd(self, job: Job, session: BrowserSession) -> None:
        if not job.jd_url:
            job.jd_status = "skipped"
            return
        page = session.new_page()
        try:
            page.goto(job.jd_url)
            page.wait_for_load_state("networkidle")
            resp, req = extract_from_html(page.content())
            job.responsibilities, job.requirements = resp[:800], req[:800]
            job.jd_status = "ok" if (len(resp) > 20 or len(req) > 20) else "failed"
        except Exception:
            job.jd_status = "failed"
        finally:
            random_delay(session.config)
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_boss_adapter.py -v`
Expected: PASS

- [ ] **Step 5: 现场探查回填 `config.yaml` 的 `boss.xhr_endpoint_pattern` 与 `boss.detail_url`**

Run（手动，headed）：登录 BOSS 后访问搜索页，DevTools Network 找返回 `zpData.jobList` 的请求 host（常见 `www.zhipin.com/wapi/...`），填入 `xhr_endpoint_pattern`；详情页 URL 规律填 `detail_url`。
Expected: 配置项不再为空。

- [ ] **Step 6: 提交**

```bash
git add src/jobs/adapters/boss.py tests/test_boss_adapter.py config.yaml
git commit -m "feat: BOSS适配器(XHR拦截骨架)"
```

---

## Task 11: 前程无忧 51job 适配器

**Files:**
- Create: `src/jobs/adapters/job51.py`
- Test: `tests/test_job51_adapter.py`

**Interfaces:**
- Consumes: 同基础件
- Produces: `Job51Adapter`

- [ ] **Step 1: 写失败测试 `tests/test_job51_adapter.py`**

```python
from src.jobs.adapters.job51 import Job51Adapter
from src.jobs.models import JobQuery

def test_build_search_url():
    ad = Job51Adapter({"search_url": "https://we.51job.com/pc/search?keyword={q}&jobArea={city}",
                       "xhr_endpoint_pattern": ""})
    q = JobQuery(raw_text="x", keywords=["AI"], city="深圳")
    assert "keyword=AI" in ad.build_search_url(q)

def test_dict_to_job():
    ad = Job51Adapter({"search_url": "x", "xhr_endpoint_pattern": "x",
                       "detail_url": "https://we.51job.com/job/{job_id}.html"})
    job = ad._dict_to_job({"job_id": "J1", "title": "T", "company": "C", "location": "深圳", "salary": "15-25K·13薪"})
    assert job.salary_months == 13
    assert job.salary_min == 15.0
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_job51_adapter.py -v`
Expected: FAIL

- [ ] **Step 3: 实现 `src/jobs/adapters/job51.py`**

```python
from __future__ import annotations
from ..models import Job, JobQuery
from ..browser import BrowserSession, url_matches_pattern
from ..jd_extractor import extract_from_html
from .base import random_delay, parse_job_salary_fields


class Job51Adapter:
    platform_name = "job51"

    def __init__(self, platform_cfg: dict):
        self.cfg = platform_cfg

    def build_search_url(self, query: JobQuery) -> str:
        q = "+".join(query.keywords) if query.keywords else ""
        return self.cfg["search_url"].format(q=q, city=query.city or "")

    def search(self, query: JobQuery, session: BrowserSession) -> list[Job]:
        page = session.new_page()
        captured: list[dict] = []

        def on_response(resp):
            if url_matches_pattern(resp.url, self.cfg.get("xhr_endpoint_pattern", "")):
                try:
                    captured.extend(self._extract_jobs_from_json(resp.json()))
                except Exception:
                    pass

        page.on("response", on_response)
        page.goto(self.build_search_url(query))
        page.wait_for_load_state("networkidle")
        random_delay(session.config)
        return [self._dict_to_job(it) for it in captured[: query.limit_per_platform]]

    def _extract_jobs_from_json(self, data: dict) -> list[dict]:
        arr = data.get("resultbody", {}).get("job", {}).get("items") or \
              data.get("data", {}).get("result") or []
        out = []
        for j in arr:
            out.append({
                "job_id": j.get("jobid") or j.get("jobId"),
                "title": j.get("jobname") or j.get("jobName", ""),
                "company": j.get("companyname") or j.get("cname", ""),
                "location": j.get("workarea") or j.get("workAreaText", ""),
                "salary": j.get("providesalary") or j.get("salary", ""),
            })
        return out

    def _dict_to_job(self, item: dict) -> Job:
        job_id = item.get("job_id")
        jd_url = self.cfg.get("detail_url", "").format(job_id=job_id) if job_id else ""
        s = parse_job_salary_fields(item.get("salary", ""))
        return Job(platform="job51", title=item.get("title", ""), company=item.get("company", ""),
                   location=item.get("location", ""), jd_url=jd_url, **s)

    def fetch_jd(self, job: Job, session: BrowserSession) -> None:
        if not job.jd_url:
            job.jd_status = "skipped"
            return
        page = session.new_page()
        try:
            page.goto(job.jd_url)
            page.wait_for_load_state("networkidle")
            resp, req = extract_from_html(page.content())
            job.responsibilities, job.requirements = resp[:800], req[:800]
            job.jd_status = "ok" if (len(resp) > 20 or len(req) > 20) else "failed"
        except Exception:
            job.jd_status = "failed"
        finally:
            random_delay(session.config)
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_job51_adapter.py -v`
Expected: PASS

- [ ] **Step 5: 现场探查回填 `config.yaml` 的 `job51.xhr_endpoint_pattern` 与 `job51.detail_url`**

Run（手动，headed）：登录 51job 后访问 `https://we.51job.com/pc/search?keyword=AI`，DevTools Network 找返回岗位列表的 XHR host（常见 `we.51job.com/api/...`），填入；详情页 URL 规律填 `detail_url`。
Expected: 配置项不再为空。

- [ ] **Step 6: 提交**

```bash
git add src/jobs/adapters/job51.py tests/test_job51_adapter.py config.yaml
git commit -m "feat: 51job适配器(XHR拦截骨架)"
```

---

## Task 12: 聚合器（合并 + 去重 + 排序）

**Files:**
- Create: `src/jobs/aggregator.py`
- Test: `tests/test_aggregator.py`

**Interfaces:**
- Consumes: `list[Job]`、`config["dedup_threshold"]`
- Produces: `aggregate(jobs: list[Job], config: dict) -> list[Job]`、`normalize_key(job) -> str`、`similarity(a: str, b: str) -> float`

- [ ] **Step 1: 写失败测试 `tests/test_aggregator.py`**

```python
from src.jobs.aggregator import aggregate, normalize_key, similarity
from src.jobs.models import Job

def j(t, c, loc="深圳-南山区", sal=20.0):
    return Job(platform="x", title=t, company=c, location=loc, salary_raw="",
               salary_min=sal, salary_max=sal)

def test_normalize_key():
    assert normalize_key(j("AI 工程师", "某公司", "深圳-南山区")) == "ai工程师|某公司|深圳"

def test_similarity_high():
    assert similarity("ai工程师", "ai 工程师") > 0.85

def test_dedup_merges_same_job_diff_platform():
    jobs = [j("AI工程师", "某公司"), j("AI 工程师", "某公司", sal=20.0)]
    out = aggregate(jobs, {"dedup_threshold": 0.85})
    assert len(out) == 1

def test_sort_by_salary_max_desc_negotiable_last():
    jobs = [j("A", "c", sal=None), j("B", "c", sal=30.0), j("C", "c", sal=20.0)]
    jobs[0].salary_max = None
    out = aggregate(jobs, {"dedup_threshold": 0.85})
    assert out[0].salary_max == 30.0
    assert out[-1].salary_max is None
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_aggregator.py -v`
Expected: FAIL

- [ ] **Step 3: 实现 `src/jobs/aggregator.py`**

```python
from __future__ import annotations
import re
from difflib import SequenceMatcher
from .models import Job

_AREA_SUFFIX = re.compile(r"(-[南区东山区北区西区镇县]+|市|区|县)$")


def normalize_key(job: Job) -> str:
    title = re.sub(r"\s+", "", job.title).lower()
    company = re.sub(r"\s+", "", job.company)
    loc = _AREA_SUFFIX.sub("", job.location)
    loc = re.sub(r"[南东西北]区?$", "", loc)
    return f"{title}|{company}|{loc}"


def similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def _dedup_title_company(a: Job, b: Job, threshold: float) -> bool:
    return (similarity(re.sub(r"\s+", "", a.title).lower(),
                       re.sub(r"\s+", "", b.title).lower()) >= threshold
            and similarity(a.company, b.company) >= threshold
            and _AREA_SUFFIX.sub("", a.location).split("-")[0]
                == _AREA_SUFFIX.sub("", b.location).split("-")[0])


def aggregate(jobs: list[Job], config: dict) -> list[Job]:
    threshold = config.get("dedup_threshold", 0.85)
    merged: list[Job] = []
    for j in jobs:
        dup = next((m for m in merged if _dedup_title_company(j, m, threshold)), None)
        if dup:
            continue
        merged.append(j)
    merged.sort(key=lambda x: (x.salary_max is None, -(x.salary_max or 0)))
    return merged
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_aggregator.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/jobs/aggregator.py tests/test_aggregator.py
git commit -m "feat: 聚合器(去重+排序)"
```

---

## Task 13: 报告器（JSON + Markdown）

**Files:**
- Create: `src/jobs/reporter.py`
- Test: `tests/test_reporter.py`

**Interfaces:**
- Consumes: `list[Job]`、`JobQuery`、`config["output_dir"]`
- Produces: `write_report(jobs, query, config) -> tuple[str, str]`（json_path, md_path）

- [ ] **Step 1: 写失败测试 `tests/test_reporter.py`**

```python
from pathlib import Path
from src.jobs.reporter import write_report
from src.jobs.models import Job, JobQuery

def test_write_report_creates_json_and_md(tmp_path):
    q = JobQuery(raw_text="深圳 AI 实习", keywords=["AI"], city="深圳")
    jobs = [Job(platform="liepin", title="AI实习生", company="某公司", location="深圳-南山区",
                salary_raw="200-300元/天", salary_min=200.0, salary_max=300.0,
                responsibilities="做AI", requirements="会Python", jd_status="ok")]
    jp, mp = write_report(jobs, q, {"output_dir": str(tmp_path)})
    assert Path(jp).exists() and Path(jp).suffix == ".json"
    assert Path(mp).exists() and Path(mp).suffix == ".md"
    md = Path(mp).read_text(encoding="utf-8")
    assert "AI实习生" in md
    assert "概览" in md
    assert "职责" in md and "要求" in md
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_reporter.py -v`
Expected: FAIL

- [ ] **Step 3: 实现 `src/jobs/reporter.py`**

```python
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
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_reporter.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/jobs/reporter.py tests/test_reporter.py
git commit -m "feat: 报告器(JSON+Markdown)"
```

---

## Task 14: CLI 入口（run / login / check）

**Files:**
- Create: `main.py`
- Test: `tests/test_cli.py`（仅测参数解析与分发，mock 依赖）

**Interfaces:**
- Consumes: 全部上游组件
- Produces: `main(argv=None)`、命令行入口 `python main.py run "..."` / `login --platform X` / `check`

- [ ] **Step 1: 写失败测试 `tests/test_cli.py`**

```python
from unittest.mock import patch, MagicMock
from main import main

def test_run_dispatches_pipeline(tmp_path, monkeypatch):
    cfg = {"deepseek_api_key": "k", "deepseek_base_url": "u", "deepseek_model": "m",
           "output_dir": str(tmp_path), "profile_dir": str(tmp_path / "p"),
           "limit_per_platform": 1, "delay_range": [0, 0], "dedup_threshold": 0.9,
           "platforms": {"liepin": {"login_url": "x", "search_url": "x", "xhr_endpoint_pattern": "",
                                     "detail_url": "x"}}}
    fake_session = MagicMock()
    fake_adapter = MagicMock()
    fake_adapter.search.return_value = []
    with patch("main.load_config", return_value=cfg), \
         patch("main.parse_requirement", return_value=__import__("src.jobs.models", fromlist=["JobQuery"]).JobQuery(raw_text="x")), \
         patch("main.BrowserSession", return_value=fake_session), \
         patch("main.LiepinAdapter", return_value=fake_adapter), \
         patch("main.aggregate", return_value=[]) as agg, \
         patch("main.write_report", return_value=("a.json", "a.md")) as wr:
        code = main(["run", "深圳 AI", "--platforms", "liepin"])
    assert code == 0
    assert wr.called

def test_check_no_key_exits_nonzero(monkeypatch):
    with patch("main.load_config", return_value={"deepseek_api_key": None, "platforms": {}}):
        assert main(["check"]) == 2
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/test_cli.py -v`
Expected: FAIL（`ModuleNotFoundError: main`）

- [ ] **Step 3: 实现 `main.py`**

```python
from __future__ import annotations
import argparse
import sys

from src.jobs.config import load_config
from src.jobs.models import JobQuery
from src.jobs.deepseek_parser import parse_requirement
from src.jobs.browser import BrowserSession
from src.jobs.adapters.liepin import LiepinAdapter
from src.jobs.adapters.zhaopin import ZhaopinAdapter
from src.jobs.adapters.boss import BossAdapter
from src.jobs.adapters.job51 import Job51Adapter
from src.jobs.aggregator import aggregate
from src.jobs.reporter import write_report

_ADAPTERS = {
    "liepin": LiepinAdapter,
    "zhaopin": ZhaopinAdapter,
    "boss": BossAdapter,
    "job51": Job51Adapter,
}


def _run(args) -> int:
    cfg = load_config()
    query: JobQuery = parse_requirement(args.requirement, cfg)
    if args.limit:
        query.limit_per_platform = args.limit
    names = args.platforms.split(",") if args.platforms else list(_ADAPTERS.keys())
    all_jobs = []
    for name in names:
        plat_cfg = cfg["platforms"][name]
        adapter = _ADAPTERS[name](plat_cfg)
        session = BrowserSession(cfg)
        try:
            session.start(name)
            jobs = adapter.search(query, session)
            for j in jobs[: query.limit_per_platform]:
                adapter.fetch_jd(j, session)
            all_jobs.extend(jobs)
        except Exception as e:
            print(f"[warn] {name} 抓取失败: {e}", file=sys.stderr)
        finally:
            session.stop()
    merged = aggregate(all_jobs, cfg)
    jp, mp = write_report(merged, query, cfg)
    print(f"完成：{len(merged)} 条\nJSON: {jp}\nMD:   {mp}")
    return 0


def _login(args) -> int:
    cfg = load_config()
    plat_cfg = cfg["platforms"][args.platform]
    session = BrowserSession(cfg)
    session.start(args.platform)
    try:
        session.login(plat_cfg)
        print(f"{args.platform} 登录完成，profile 已保存。")
    finally:
        session.stop()
    return 0


def _check(args) -> int:
    cfg = load_config()
    if not cfg.get("deepseek_api_key"):
        print("错误：未配置 DEEPSEEK_API_KEY（见 .env.example）", file=sys.stderr)
        return 2
    print("配置 OK；平台：", ", ".join(cfg.get("platforms", {}).keys()))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="四大平台岗位信息抓取")
    sub = p.add_subparsers(dest="cmd", required=True)

    pr = sub.add_parser("run", help="抓取岗位")
    pr.add_argument("requirement", help='自然语言需求，如 "深圳 AI Agent 实习 15k以下 硕士"')
    pr.add_argument("--platforms", default=None, help="逗号分隔：boss,zhaopin,job51,liepin")
    pr.add_argument("--limit", type=int, default=None, help="每平台抓取上限")
    pr.set_defaults(func=_run)

    pl = sub.add_parser("login", help="首次扫码登录某平台")
    pl.add_argument("--platform", required=True, choices=list(_ADAPTERS.keys()))
    pl.set_defaults(func=_login)

    pc = sub.add_parser("check", help="校验配置")
    pc.set_defaults(func=_check)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_cli.py -v`
Expected: PASS

- [ ] **Step 5: 运行全部单测**

Run: `python -m pytest -q`
Expected: 全部 PASS。

- [ ] **Step 6: 提交**

```bash
git add main.py tests/test_cli.py
git commit -m "feat: CLI入口(run/login/check)"
```

---

## Task 15: README 与手动冒烟文档

**Files:**
- Create: `README.md`

- [ ] **Step 1: 写 `README.md`**

````markdown
# 四大平台岗位信息抓取工具

用 DeepSeek 解析自然语言需求，用 Playwright 抓取 BOSS直聘/智联招聘/前程无忧/猎聘 的岗位列表、JD、薪资，产出 JSON + Markdown 报告。

## 安装

```bash
pip install -r requirements.txt
python -m playwright install chromium
cp .env.example .env  # 填入 DEEPSEEK_API_KEY
```

## 首次登录（每平台一次，扫码）

```bash
python main.py login --platform liepin
python main.py login --platform zhaopin
python main.py login --platform boss
python main.py login --platform job51
```

## 校验配置

```bash
python main.py check
```

## 抓取

```bash
python main.py run "深圳 AI Agent 实习 15k以下 硕士"
python main.py run "上海 Java 全职 20-30k 本科" --platforms boss,liepin --limit 20
```

产物：`output/<时间戳>/jobs.json` 与 `report.md`。

## 字段探查（首次使用前必做）

各平台 `config.yaml` 中的 `xhr_endpoint_pattern` 与 `detail_url` 需现场确认：
1. `python main.py login --platform <p>` 登录。
2. 手动访问搜索页，打开浏览器 DevTools → Network。
3. 找到返回岗位列表 JSON 的请求，把其 host 填入 `xhr_endpoint_pattern`。
4. 打开任一岗位详情页，把 URL 规律填入 `detail_url`（用 `{job_id}` 占位）。

## 测试

```bash
python -m pytest -q
```

## 手动冒烟（真实反爬无法 CI）

1. 完成 4 平台 `login`。
2. `python main.py run "深圳 AI 实习" --platforms liepin --limit 3`。
3. 确认 `output/*/report.md` 含 3 条岗位、职责/要求非空。
4. 逐平台重复，确认 4 个适配器均能出数据。

## 限制

- 四平台串行抓取，请求间随机 1.5–4s 延迟。
- JD 抓取失败不中断，报告中标 `jd_status=failed`。
- 各平台反爬强度不同，登录态可能过期，过期时需重新 `login`。
````

- [ ] **Step 2: 提交**

```bash
git add README.md
git commit -m "docs: README与使用说明"
```

---

## Self-Review（计划自检）

**1. Spec coverage**（逐条对照设计文档）：
- 四平台 ✅ Task 8-11
- 持久化登录 ✅ Task 6
- DeepSeek 仅解析 ✅ Task 5（含朴素回退）
- JD 拆分复用 split_jd ✅ Task 4
- XHR 拦截 + DOM 兜底 ✅ Task 7-11
- 薪资含发薪月数 ✅ Task 3 + Task 7 `parse_job_salary_fields`
- 去重阈值可配置 ✅ Task 12
- 串行+随机延迟 ✅ Task 7 `random_delay` + Task 14 串行循环
- JD 失败不中断 ✅ Task 8-11 `fetch_jd` try/except + Task 14 try/except
- JSON+MD 报告 ✅ Task 13
- 数据模型 ✅ Task 2
- 配置加载 ✅ Task 1
- CLI 三子命令 ✅ Task 14
- README+冒烟 ✅ Task 15

**2. Placeholder scan**：无 "TBD/TODO/后补" 占位。各适配器的 `_extract_jobs_from_json` 字段名因未现场探查而用常见键兼容多形态，且每个适配器 Task 末尾都有"现场探查回填 config"的显式步骤——这是必要的现场动作步骤，非占位。

**3. Type consistency**：`Job` 字段名（`salary_months`/`jd_status`/`responsibilities`/`requirements`）在 Task 2 定义，Task 8-11、13 使用一致。`JobQuery.limit_per_platform` 在 Task 2 定义，Task 8-11、14 使用一致。`parse_job_salary_fields` 返回 `{"salary_raw","salary_min","salary_max","salary_months"}`，在 Task 7 定义、Task 8-11 用 `**s` 解包到 `Job` 构造——字段名与 `Job` 一致 ✅。`load_config()` 键名（`platforms`/`dedup_threshold`/`delay_range`/`output_dir`/`profile_dir`/`deepseek_*`）在 Task 1 定义，Task 5/6/12/13/14 使用一致 ✅。

---

## Execution Handoff

计划已保存至 `docs/superpowers/plans/2026-08-12-job-scraper.md`。两种执行方式：

**1. Subagent-Driven（推荐）** —— 每个 Task 派一个全新 subagent 执行，任务间二阶段评审，迭代快。

**2. Inline Execution** —— 在当前会话用 executing-plans 批量执行，带检查点评审。

选哪种？
