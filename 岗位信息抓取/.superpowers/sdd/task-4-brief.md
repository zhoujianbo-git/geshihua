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

