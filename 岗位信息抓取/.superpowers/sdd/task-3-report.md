# Task 3 报告：薪资解析器

## 实现摘要

按 brief 逐字照搬实现 `parse_salary` 纯函数，处理三类薪资形态并返回 `(min, max, months, unit)`。

- **文件:** `src/jobs/salary_parser.py`（新建）
- **测试:** `tests/test_salary_parser.py`（新建，7 用例）
- **签名:** `parse_salary(raw: str) -> tuple[Optional[float], Optional[float], Optional[int], Literal["K/月","元/天","面议"]]`
- **逻辑要点:**
  - 空 / 含"面议" / 含" negotiab"(小写子串) -> `(None, None, None, "面议")`
  - `_DAY_RE`(含 `元/天`/`日`) 命中 -> unit=`元/天`，否则 `K/月`
  - `_MONTHS_RE` `[·•]\s*(\d{1,2})\s*薪` 抽取发薪月数；未命中为 None
  - `_RANGE_RE` 抽取 `lo-hi`；否则 `_SINGLE_RE` 抽取单值 `lo=hi`；再否则归"面议"

## TDD 证据

### RED (Step 2)

运行 `python -m pytest tests/test_salary_parser.py -v`，收集阶段即失败：

```
E   ModuleNotFoundError: No module named 'src.jobs.salary_parser'
=========================== short test summary info ===========================
ERROR tests/test_salary_parser.py
!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
============================== 1 error in 0.65s ===============================
---EXIT:2---
```

### GREEN (Step 4)

实现后重跑，7/7 通过，退出码 0：

```
tests/test_salary_parser.py::test_daily_range PASSED                     [ 14%]
tests/test_salary_parser.py::test_daily_single PASSED                    [ 28%]
tests/test_salary_parser.py::test_monthly_k_with_months PASSED          [ 42%]
tests/test_salary_parser.py::test_monthly_k_no_months PASSED            [ 57%]
tests/test_salary_parser.py::test_negotiable PASSED                     [ 71%]
tests/test_salary_parser.py::test_empty PASSED                          [ 85%]
tests/test_salary_parser.py::test_k_lowercase_with_months PASSED        [100%]
============================== 7 passed in 0.03s ==============================
```

全量回归 `python -m pytest`（含上游 config/models）共 10/10 通过，无破坏。

## 改动文件

| 文件 | 动作 | 行数 |
|------|------|------|
| `src/jobs/salary_parser.py` | 新建 | 39 |
| `tests/test_salary_parser.py` | 新建 | 22 |

## 提交

- 分支: `feat/job-scraper`
- SHA: `b83a78b`
- Subject: `feat: 薪资解析器(含发薪月数)`
- `git add` 使用显式路径（`src/jobs/salary_parser.py tests/test_salary_parser.py`），未用 `-A`/`.`
- 工作树干净，无残留改动

## 自检

- [x] brief 实现逐字照搬，未自行改写
- [x] brief 测试逐字照搬
- [x] RED 先于 GREEN 顺序确认
- [x] `git add` 显式路径
- [x] 单次提交，中文 `feat:` 前缀
- [x] 全量回归通过，未破坏上游 `models.py`/`config.py`
- [x] 仅产出 `parse_salary` 纯函数，未触碰 models（留给 Task 7 `parse_job_salary_fields` 调用）

## 顾虑

1. **`is_k` 分支冗余（逐字保留）:** `unit = "元/天" if is_day else ("K/月" if is_k else "K/月")` 中三元两支结果相同，`is_k` 实质不影响输出。任何非"元/天"且非"面议"的输入（如无单位的纯数字串 `"15-25"`）都会被标 `K/月`。按 brief 约定逐字保留，未自作主张修正；如后续 Task 7 需要区分"无单位裸数字"请在此函数或调用方补充。
2. **`_DAY_RE` 含 `日` 字:** 可能误命中含"日"的非薪资串，但 brief 测试范围内无冲突，保留逐字实现。
3. **`_MONTHS_RE` 要求分隔符 `[·•]`:** 形如 `"13薪"`（无 `·`）不会被识别为发薪月数，会得到 `months=None`。brief 用例均带 `·` 分隔符，已覆盖；若实际平台出现无分隔写法需后续增强。
4. **CRLF 警告:** 提交时 Git 提示 LF 将被规范化为 CRLF（win32 平台），不影响内容与测试通过。
