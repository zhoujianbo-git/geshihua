# Task 4 报告：JD 提取器

## 实现

移植历史已验证的 `final_liepin_jd.py` 逻辑，逐字照 brief 产出纯函数模块 `src/jobs/jd_extractor.py`，导出三个公共函数：

- `clean(text) -> str`：去 HTML 标签、`\u00a0`→空格、`\u200b`删除、合并多余空格与空行。
- `split_jd(desc) -> tuple[str, str]`：基于 `RESP_MARKERS`/`REQ_MARKERS` 关键词定位拆分，双 marker 按 `resp_idx < req_idx` 分前后段；单 marker 取其后全部；无 marker 走 `3//5` 启发式切分。末尾统一剥离"截止日期/招聘人数"截断、行首编号与项目符号。
- `extract_from_html(html) -> tuple[str, str]`：优先解析 `<script type="application/ld+json">` JobPosting 的 `description`（经 `_fix_json` 修复字符串内裸换行/制表符后 `json.loads`）；无 JSON-LD 时退到可见 HTML 文本兜底，按 `职位描述/岗位职责/工作职责` 关键词取首 3000 字符再 `split_jd`；都没命中返回 `("", "")`。

`RESP_MARKERS`（18 项）、`REQ_MARKERS`（17 项）及全部辅助函数 `_fix_json`/`_first_marker_idx`/`_after` 均逐字照搬，未做"优化"。

## TDD 证据

### RED（Step 3）

```
ERROR tests/test_jd_extractor.py
tests\test_jd_extractor.py:3: in <module>
    from src.jobs.jd_extractor import clean, split_jd, extract_from_html
E   ModuleNotFoundError: No module named 'src.jobs.jd_extractor'
1 error during collection
```

### GREEN（Step 5）

```
tests/test_jd_extractor.py::test_clean_strips_tags PASSED                [ 25%]
tests/test_jd_extractor.py::test_split_jd_with_markers PASSED            [ 50%]
tests/test_jd_extractor.py::test_split_jd_no_markers_heuristic PASSED    [ 75%]
tests/test_jd_extractor.py::test_extract_from_jsonld PASSED              [100%]
4 passed in 0.09s
```

### 全量回归

```
python -m pytest -q
..............                                                           [100%]
14 passed in 0.14s
```

前序 10 个用例（config/models/salary_parser）无回归。

## 改动文件

| 文件 | 状态 |
|---|---|
| `src/jobs/jd_extractor.py` | 新增（约 100 行，逐字照 brief） |
| `tests/fixtures/sample_jd_jsonld.html` | 新增（JSON-LD JobPosting 夹具，逐字照 brief） |
| `tests/test_jd_extractor.py` | 新增（4 个用例，逐字照 brief） |

## 自检

- [x] `clean`/`split_jd`/`extract_from_html`/`RESP_MARKERS`/`REQ_MARKERS` 逐字照 brief，未改动逻辑。
- [x] 夹具 `tests/fixtures/sample_jd_jsonld.html` 内容逐字照 brief。
- [x] `test_clean_strips_tags` 断言用的是真 `\u00a0` 字符（`"<p>你好\u00a0</p>"`），非 `&nbsp;` 字面量——按 brief 原样，未替换。
- [x] `git add` 仅显式三路径，未用 `-A`/`.`。
- [x] 单次提交，信息 `feat: JD提取器(移植split_jd/JSON-LD兜底)`（中文 + `feat:` 前缀）。
- [x] TDD 顺序：夹具→失败测试→RED 确认→实现→GREEN 确认→提交。
- [x] 全量 14 用例通过，无回归。
- [x] 签名 `extract_from_html(html)`、`split_jd(desc)`、`clean(text)` 保持，下游 Task 8-11 可直接调用。

## 提交

- 分支：`feat/job-scraper`
- 提交 SHA：`1f3e7ca`
- subject：`feat: JD提取器(移植split_jd/JSON-LD兜底)`
- parent：`b83a78b`（HEAD 推进一格）
- `3 files changed, 140 insertions(+)`

## 顾虑

1. **Git LF→CRLF 警告**：win32 平台 `git add` 对三个新文件报 `LF will be replaced by CRLF`，属平台正常行为，仓库 `.gitattributes` 未强制 LF，不影响内容与测试。
2. **`\u00a0` 处理边界**：`clean` 先 `re.sub(r"<[^>]+>", " ")` 把 `<p>`/`</p>` 替成空格，再 `replace("\u00a0", " ")`，最后 `.strip()` + 合并多余空格得 `"你好"`，与断言一致。若未来出现连续 `\u00a0\u00a0` 也能被 `[ \t]+` 合并，无需额外处理。
3. **JSON-LD 兜底健壮性**：`_fix_json` 只处理字符串内的 `\n\r\t`，未处理其它非法控制字符；历史逻辑如此，移植保持原样。若上游出现更复杂畸形 JSON，`except Exception: continue` 会跳过该 block 转可见文本兜底，不抛错。
4. **无 marker 启发式**：`3//5` 按字符长度切分，对极短描述（如 10 字符）会得 `resp=6 字 / req=4 字`，能过 `assert resp and req`，但语义准确性有限——这是历史行为，未改。
