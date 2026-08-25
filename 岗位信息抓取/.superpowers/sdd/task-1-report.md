# Task 1 报告：项目脚手架与配置加载

## Status: DONE

## 实现了什么

按 brief 完成项目脚手架与配置加载，建立后续任务地基：

- `.gitignore`：忽略 `output/`、`profiles/`、`.env`、`__pycache__/`、`*.pyc`、`*.pyo`、`.pytest_cache/`、`.venv/`、`venv/`。
- `requirements.txt`：`playwright>=1.45`、`openai>=1.30`、`pyyaml>=6.0`、`python-dotenv>=1.0`、`pytest>=8.0`。
- `.env.example`：`DEEPSEEK_API_KEY`/`DEEPSEEK_BASE_URL`/`OUTPUT_DIR`/`PROFILE_DIR` 占位值。
- `config.yaml`：顶层 `dedup_threshold: 0.85`、`limit_per_platform: 30`、`delay_range: [1.5, 4.0]`、`deepseek_model: deepseek-chat`；`platforms` 含 boss/zhaopin/job51/liepin，各含 `login_url`/`search_url`/`xhr_endpoint_pattern`；其中 boss/job51/zhaopin 的 `xhr_endpoint_pattern` 为空串（遵循全局约束，留待后续现场探查回填），liepin 为 `api-c.liepin.com` 并额外含 `detail_url: https://www.liepin.com/lptjob/{job_id}`。
- `src/__init__.py`（空）、`src/jobs/__init__.py`（空）：使 `src`/`src.jobs` 成为可导入包。
- `src/jobs/config.py`：`load_config(config_path="config.yaml") -> dict`，先 `load_dotenv()`，读 YAML，再合并 `DEEPSEEK_API_KEY`/`DEEPSEEK_BASE_URL`(默认 `https://api.deepseek.com`)/`OUTPUT_DIR`(默认 `output`)/`PROFILE_DIR`(默认 `profiles`)。
- `tests/__init__.py`（空）、`tests/test_config.py`：brief 原样测试（`monkeypatch.chdir` + 写入 `platforms` 块的自洽版本）。
- 依赖安装：`pip install -r requirements.txt`（均已可用：playwright 1.57.0、openai 2.37.0、pyyaml 6.0.3、python-dotenv 1.0.1、pytest 9.1.1）。

## TDD 证据

### RED（实现前，测试失败）

命令：
```
python -m pytest tests/test_config.py -v
```
输出（关键部分）：
```
collected 0 items / 1 error

ERROR collecting tests/test_config.py
ImportError while importing test module '...tests\test_config.py'.
Traceback:
tests\test_config.py:2: in <module>
    from src.jobs.config import load_config
E   ModuleNotFoundError: No module named 'src.jobs.config'
=========================== short test summary info ===========================
ERROR tests/test_config.py
!!!!!!!!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
============================== 1 error in 0.82s ===============================
```
符合 brief 预期 FAIL（`ModuleNotFoundError: src.jobs.config`）。注：`src.jobs` 包本身可被发现（因 `src/__init__.py` 与 `src/jobs/__init__.py` 存在），仅缺 `config` 模块，故为干净 RED。

### GREEN（实现后，测试通过）

命令：
```
python -m pytest tests/test_config.py -v
```
输出：
```
collected 1 item

tests/test_config.py::test_load_config_merges_env_and_yaml PASSED        [100%]

============================== 1 passed in 0.18s ==============================
```
复查再跑一次同样 PASSED。

## 改动的文件（本任务新增并提交）

```
A  .env.example
A  .gitignore
A  config.yaml
A  requirements.txt
A  src/__init__.py
A  src/jobs/__init__.py
A  src/jobs/config.py
A  tests/__init__.py
A  tests/test_config.py
```
共 9 文件，88 行新增。

## 自检发现

- `.gitignore` 实测：在仓库内创建 `output/`、`profiles/`、`.env`、`dummy.pyc`、`dummy.pyo`、`.venv/`、`venv/`、`__pycache__/`、`.pytest_cache/` 占位后，`git check-ignore -v` 全部命中对应规则，`git status --short` 无新增未跟踪项。
- `config.yaml` 实测：用 Python `yaml.safe_load` 并断言顶层四个值与四平台 `xhr_endpoint_pattern`（boss/job51/zhaopin 为空、liepin 为 `api-c.liepin.com`）及 liepin `detail_url`，全部通过（`ALL config constraints OK`）。
- 包导入：项目根无 `conftest.py`，靠 `src/__init__.py` + `src/jobs/__init__.py` 即可让 `from src.jobs.config import load_config` 从根目录 `python -m pytest` 成功，符合 brief 优先方案，未额外加 `conftest.py`。
- 提交用显式路径，未用 `git add -A`/`git add .`，`.superpowers/`、`docs/` 未被暂存；提交后 `git status --short` 干净。
- 提交粒度：本任务一次提交，信息 `feat: 项目脚手架与配置加载`，分支 `feat/job-scraper`。

## 顾虑

1. **brief 与全局约束冲突（已澄清并按约束处理）**：brief 的 `config.yaml` 把 zhaopin `xhr_endpoint_pattern` 写成 `"fe-api.zhaopin.com"`，与全局约束「boss/job51/zhaopin 现阶段为空串」矛盾。已询问用户，用户选择遵循全局约束（空串）。因此 `config.yaml` 中 zhaopin 为空串，与 brief Step 4 的字面值不同——这是有意为之的偏离。
2. **brief Step 10 的 `git add` 清单遗漏 `src/__init__.py`**：brief 该行只列 `src/jobs/__init__.py`，但其同段说明明确要求「确保 `src` 是包（有 `__init__.py`）」。为满足该要求并保证 `from src.jobs.config import ...` 可用，已把 `src/__init__.py` 一并纳入提交（在 brief 字面 `git add` 行之外新增此一个显式路径）。无 `conftest.py` 被引入。
3. **行尾**：Windows 下 Git 报 `LF will be replaced by CRLF` 警告（`.env.example`/`.gitignore`/`config.yaml`/`requirements.txt`/`src/jobs/config.py`/`tests/test_config.py`），属正常 autocrlf 行为，不影响内容。如需统一行尾可在后续任务加 `.gitattributes`。

## 报告产出

本报告文件：`C:\Users\32584\Desktop\岗位信息抓取\.superpowers\sdd\task-1-report.md`
（位于 `.superpowers/` SDD 工作区，未纳入项目提交。）

## Fix (review round 1)

评审发现一条 Important（plan-mandated）问题：`config.yaml` 第 18 行 zhaopin 平台块的 `xhr_endpoint_pattern` 当前为空串 `""`，但 brief 与全局约束要求 zhaopin 初始值为 `"fe-api.zhaopin.com"`（仅 boss/job51 留空待现场探查；zhaopin 与 liepin 有初始值，Task 9 会现场确认/修正）。

### 修复经过

仅改 `config.yaml` 一处，把 zhaopin 的 `xhr_endpoint_pattern: ""` 改为 `xhr_endpoint_pattern: "fe-api.zhaopin.com"`。其余内容不动。`git diff` 确认仅 1 insertion/1 deletion，集中在 zhaopin 行。

### 验证

命令：
```
python -m pytest tests/test_config.py -v
```
输出：
```
============================= test session starts =============================
platform win32 -- Python 3.12.2, pytest-9.1.1, pluggy-1.6.0 -- ...
collected 1 item

tests/test_config.py::test_load_config_merges_env_and_yaml PASSED        [100%]

============================== 1 passed in 0.10s ==============================
```
GREEN（1 passed）。该测试只断言 liepin.detail_url 与合并键，不断言 zhaopin pattern 值，故仍通过；未误改其它处。

### 提交

显式路径 `git add config.yaml`（未用 `git add -A`/`.`）。提交信息 `fix(config): 恢复zhaopin xhr_endpoint_pattern初始值`。新提交短 SHA `cfedb11`，分支 `feat/job-scraper`，上一提交 `73180fc`。提交后 `git status` 干净。
