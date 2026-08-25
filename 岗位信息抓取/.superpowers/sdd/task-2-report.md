# Task 2 报告：数据模型 JobQuery / Job

## 状态
- 分支 `feat/job-scraper`，前置 HEAD `cfedb11`，本任务 HEAD `ecc049a`。
- 测试：`tests/test_models.py` 2 passed；全量 `python -m pytest` 3 passed（含 Task 1 的 `test_config.py`，无回归）。
- 工作树干净，`.superpowers/` 未被暂存。

## 实现内容
按 brief 逐字照搬，未改动字段名、默认值、`to_dict()` 实现。

### 新增文件
- `src/jobs/models.py`
  - `JobQuery` dataclass：`raw_text`（必填）+ `keywords/city/salary_min/salary_max/salary_unit/experience/education/job_type/exclude_keywords/limit_per_platform`。默认：`salary_unit="面议"`、`limit_per_platform=30`、`keywords/exclude_keywords=[]`。`to_dict()` 用 `asdict()`。
  - `Job` dataclass：`platform/title/company/location/salary_raw`（必填）+ 其余可选。`salary_months: Optional[int]`、`jd_status: Literal["ok","failed","skipped"]`（默认 `"skipped"`）、`jd_url/responsibilities/requirements` 默认 `""`、`fetched_at` 默认 `datetime.now().isoformat(timespec="seconds")`。`to_dict()` 用 `asdict()`。
  - 顶部 `from __future__ import annotations`，`list[str]` 注解在 3.9+ 安全；运行环境 Python 3.12.2。
- `tests/test_models.py`：`test_jobquery_defaults`、`test_job_to_dict_roundtrip`，逐字照搬 brief。

## TDD 证据

### RED（先写测试，确认失败）
命令：`python -m pytest tests/test_models.py -v`

关键输出：
```
collected 0 items / 1 error
ERROR collecting tests/test_models.py
tests\test_models.py:1: in <module>
    from src.jobs.models import JobQuery, Job
E   ModuleNotFoundError: No module named 'src.jobs.models'
ERROR tests/test_models.py
1 error in 0.63s
```
符合 brief 预期 `FAIL (ModuleNotFoundError)`。

### GREEN（实现后确认通过）
命令：`python -m pytest tests/test_models.py -v`

输出：
```
collected 2 items
tests/test_models.py::test_jobquery_defaults PASSED                      [ 50%]
tests/test_models.py::test_job_to_dict_roundtrip PASSED                  [100%]
2 passed in 0.03s
```

全量回归命令：`python -m pytest`
```
collected 3 items
tests\test_config.py .                                                   [ 33%]
tests\test_models.py ..                                                  [100%]
3 passed in 0.08s
```

## 改动文件
- 新增 `src/jobs/models.py`
- 新增 `tests/test_models.py`
- 提交：`ecc049a feat: JobQuery/Job 数据模型`（`git add src/jobs/models.py tests/test_models.py` 显式路径）

## 自检发现
1. **提交粒度**：仅本任务两个文件，未触及 `config.py`/`__init__.py` 等上游产物；`.superpowers/` 未进暂存区。
2. **字段名锁定**：`salary_months`、`jd_status` 名称与类型与 brief 完全一致，后续 parser/adapter/reporter 可安全引用。
3. **默认值**：`JobQuery.salary_unit="面议"`、`limit_per_platform=30`、`exclude_keywords=[]` 与测试断言一致；`Job.jd_status="skipped"`、`jd_url/responsibilities/requirements=""`、`fetched_at` 为构造期 ISO 字符串。
4. **`to_dict()` 行为**：`asdict()` 深拷贝可变默认（`list`），调用方修改返回 dict 不影响原实例。
5. **line-ending 警告**：git 提示 `LF will be replaced by CRLF`，win32 正常现象，仓库内存储为 LF，不影响内容。

## 顾虑
1. **`fetched_at` 是 `str` 而非 `datetime`**：下游 reporter/序列化若需时序排序或时区处理，须自行 `datetime.fromisoformat()` 解析。按 brief 设计如此，但需在后续任务中显式约定。
2. **无运行时校验**：`salary_unit`/`jd_status` 为 `Literal`，但 dataclass 不在构造期校验，parser/adapter 写入越界字符串不会报错。建议下游解析器自检取值范围，必要时后续可加 `__post_init__`。
3. **`Job.to_dict()` 仅扁平化**：不区分必填/可选、不脱空。若后续报告器需要按字段非空过滤，需在 reporter 侧处理，而非改本模型。
4. **测试覆盖偏浅**：仅覆盖默认值与 `to_dict()` 三个键；未覆盖 `salary_unit="K/月"`/`"元/天"`、`exclude_keywords` 非空、`jd_status="failed"/"skipped"` 等分支。后续解析器任务会以集成方式间接覆盖，本任务不扩写测试以严守 brief 边界。
