# Task 1 报告：数据层骨架（SQLite + ORM + mock 数据生成）

> **分支**: `feat/m5-sync-agent` (BASE = f820fbd)
> **执行日期**: 2026-08-06
> **状态**: DONE_WITH_CONCERNS

## 1. 实际创建/修改的文件列表

**新建（5 个数据层文件）：**
- `core/sync_data/__init__.py`
- `core/sync_data/models.py`（SyncOrder / SyncPayment / SyncAdSpend / ReconcileDiffRecord ORM）
- `core/sync_data/db.py`（`init_db` / `get_db_session` 单例工厂）
- `core/sync_data/loader.py`（`MockDataLoader`）
- `core/sync_data/gen_mock_data.py`（`_gen_one_day` / `main`）

**新建（测试）：**
- `tests/test_sync_data.py`（3 个测试）

**修改：**
- `config/settings.py`（Settings 类末尾追加 6 个 SYNC_* 字段）
- `.env.dev`（末尾追加 SYNC_DB_PATH / SYNC_MOCK_DIR）

> 全部代码逐字照搬 `task-1-brief.md`，未做"优化"或额外文件创建。

## 2. 测试命令 + 输出

命令（工作目录 `ecom_agent`）：

```
python -m pytest tests/test_sync_data.py -v
```

输出摘要：

```
============================= test session starts =============================
platform win32 -- Python 3.12.2, pytest-9.1.1, pluggy-1.6.0
collected 3 items

tests/test_sync_data.py::test_orm_crud PASSED                            [ 33%]
tests/test_sync_data.py::test_mock_loader PASSED                         [ 66%]
tests/test_sync_data.py::test_unique_index_blocks_dup PASSED             [100%]

============================== warnings summary ===============================
  C:\...\sqlalchemy\sql\schema.py:3623: DeprecationWarning:
    datetime.datetime.utcnow() is deprecated ... Use timezone-aware objects ...
======================== 3 passed, 3 warnings in 3.26s ========================
```

**结果：3 passed, 3 warnings（全部通过）。**

> 注：仅运行 Task 1 的 3 个 sync_data 测试（brief 验证清单要求范围）。未运行全量
> tests/ 套件，因其中存在与 Task 1 无关的预存问题（见第 4 节）。

## 3. commit hash

```
a41b809 feat(sync): Task1 add data layer skeleton (SQLite ORM + mock loader)
```

- 8 files changed, 313 insertions(+)
- `git add` 使用 brief 指定的具体文件名（`core/sync_data/ config/settings.py .env.dev tests/test_sync_data.py`），未使用 `git add .`。
- commit message 为中文（`feat(sync): Task1 ...`）。
- 报告文件 `.superpowers/sdd/task-1-report.md` 未纳入此 commit（brief 的 commit 文件清单未包含它，`.superpowers/` 维持 untracked）。

## 4. 自我审查发现

### Concern 1（主要）：SQLAlchemy 未声明在 requirements.txt
- brief 的 ORM / db.py 全量依赖 SQLAlchemy，但 `requirements.txt` 未列出该依赖，且 brief 的"修改/创建文件清单"未包含 `requirements.txt`，commit 文件清单也未包含它。
- 本机通过 `pip install sqlalchemy`（实际装 2.0.51）作为运行时前置才让测试跑通。
- **风险**：全新环境 / CI clone 后 `pip install -r requirements.txt` 不会装 SQLAlchemy，Task 2/3（SyncAgent 主流程）必然 import 失败。
- **建议**：后续任务追加 `SQLAlchemy>=2.0` 到 `requirements.txt`（本任务遵循"不创建/修改 brief 未列出的文件"约束，未擅自改动）。
- 这是将状态定为 DONE_WITH_CONCERNS 的主要原因。

### Concern 2（次要）：`datetime.utcnow()` 弃用警告
- `models.py` 中 `synced_at`/`created_at` 用 `default=datetime.utcnow`（brief 逐字代码）。
- SQLAlchemy 2.0 触发 `DeprecationWarning: datetime.datetime.utcnow() is deprecated`。
- 按约束逐字照搬，未改为 `datetime.now(timezone.utc)`；后续清理时再统一替换即可，不影响功能。

### 观察（非本任务引入，仅供参考）
- `tests/test_config.py::test_settings_loads_llm_config` 断言 `settings.LLM_MODEL == "deepseekv4-flash"`（无连字符），而 `.env.dev` 实际值为 `deepseek-v4-flash`（有连字符）——预存不一致，非 Task 1 引入，超出本任务范围。
- Windows 下 git 提示 `LF will be replaced by CRLF`，属正常跨平台行为，无害。

### 设计复核
- `init_db` / `get_db_session` 使用模块级全局 `_engine` / `_SessionLocal`，测试间通过各自 `tmp_path` 重新 init 切换 engine，3 个测试无共享状态污染，全部通过。
- 复合唯一索引（`ux_order_platform_id` 等）在 `test_unique_index_blocks_dup` 中被正确触发 `IntegrityError`（被 `pytest.raises(Exception)` 捕获），防重复入库契约成立。

## 5. 验证清单自检

- [x] 5 个文件已创建（`__init__` / `models` / `db` / `loader` / `gen_mock_data`）
- [x] `settings.py` 和 `.env.dev` 已追加 SYNC_* 配置
- [x] `test_sync_data.py` 已创建
- [x] `pytest tests/test_sync_data.py -v` 3 个测试全过
- [x] `git add` 用具体文件名
- [x] commit message 为中文 `feat(sync): Task1 ...`

## 6. 状态

**DONE_WITH_CONCERNS** — Task 1 交付物全部完成、3 个测试全过、commit 已落地；唯一关注点是 SQLAlchemy 未在 `requirements.txt` 声明（brief 未授权本任务修改该文件），建议后续任务补声明以保证可重现构建。
