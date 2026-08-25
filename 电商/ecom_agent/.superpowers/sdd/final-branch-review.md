# Final Branch Review: feat/m5-sync-agent

> 审查范围：MERGE_BASE f820fbd → HEAD 8c39b6b（8 commits，31 files，+1176/-6）
> 审查重点：跨 task 接口契约对齐 + 整体 spec 覆盖 + merge 准备度
> 审查方法：plan 对照 + 全分支 diff 静态分析 + 接口签名验证（读既有源文件）+ 31 个 M5 测试实跑 + 全量回归

## Spec Coverage

- **Task 1 ✅** 数据层：`core/sync_data/`（models.py 4 个 ORM / db.py session 工厂 / loader.py MockDataLoader / gen_mock_data.py 生成脚本 / __init__.py）+ `config/settings.py` 加 SYNC_* 5 字段 + `.env.dev` 加 2 变量 + `requirements.txt` 补 SQLAlchemy + `tests/test_sync_data.py`（3 测试）
- **Task 2 ✅** 对账引擎：`core/reconcile/`（base.py ReconcileDiff+BaseReconciler / order_vs_payment.py A 规则 / ad_roas.py C 规则 / __init__.py）+ 2 测试文件（7 测试）
- **Task 3 ✅** 飞书告警+落库：`core/sync_alert/feishu_alert.py`（save_diffs + push_diff_alert）+ __init__.py + `tests/test_sync_alert.py`（3 测试）
- **Task 4 ✅** n8n 工作流+回调：`deploy/docker/n8n_import/sync_collect_workflow.json`（7 节点完整）+ `gateway/sync_mock_api.py`（mock HTTP 路由）+ `gateway/n8n_callback_api.py` sync 分支（提前返回避免 double-resume）+ `server.py` 注册路由 + `tests/test_sync_callback.py`（1 测试）
- **Task 5 ✅** SyncAgent 主体：`agents/同步Agent/sync_agent.py`（3 类能力：_handle_trigger / _handle_query / _handle_explain）+ __init__.py + `tests/test_sync_agent.py`（3 测试）
- **Task 6 ✅** 路由+图注册：`agents/路由Agent/intent_router.py`（INTENTS 加 sync / system_prompt 加 sync / _rule_based_route 加 sync 关键词且置于 guide 前）+ `core/graph_registry.py`（import SyncAgent / register_node / conditional_edge / for 循环均加 sync）+ `tests/test_graph_factory.py` 追加 3 个 sync 路由测试
- **Task 7 ✅** e2e+文档：`_verify_sync_e2e.py`（4 步验证脚本）+ `docs/M5-数据同步-Agent.md`（架构/规则/简历话术/面试要点）

**7/7 task deliverable 全部在分支中，无遗漏。**

## Cross-task Interface Consistency

### 1. Task 1 ORM 模型 ↔ Task 3 save_diffs ↔ Task 5 SyncAgent 查询 ✅
- `ReconcileDiffRecord` 字段（rule/platform/diff_key/diff_type/expected/actual/severity/detail/created_at）= save_diffs 写入字段 = _handle_explain 查询字段，完全对齐
- `SyncOrder`（order_time/amount/platform）= _handle_query 查询字段 ✅
- `SyncAdSpend`（spend_date/spend）= _handle_query 查询字段 ✅

### 2. Task 2 ReconcileDiff dataclass ↔ Task 3 save_diffs/push_diff_alert ↔ Task 5 _build_diff_context ✅
- ReconcileDiff 8 字段（rule/platform/diff_key/diff_type/expected/actual/severity/detail）被三方一致使用
- `d.detail.get('reason', '')` 在 push_diff_alert 和 _build_diff_context 中用法一致 ✅
- detail 在 save_diffs 做 `json.dumps` 落库，_handle_explain 直读 d.detail（字符串）展示，类型一致 ✅

### 3. Task 4 callback sync 分支 ↔ Task 5 _handle_trigger intervention ✅
- `SYNC_WORKFLOW_ID = "sync-collect"` ↔ callback 检查 `payload.workflow_id == "sync-collect"` ✅
- SyncAgent 用 `self.hil`（默认 = `default_hil` 单例）pause ↔ callback 用 `default_hil` resume ✅ 同一实例
- `intervention.id` 传入 n8n payload ↔ callback 用 `payload.intervention_id` resume ✅
- callback 写 `req.context["sync_result"]` ↔ HumanInLoop.get 返回 PendingIntervention（有 .context dict）✅ 签名对齐
- callback 分支置于通用 resume 之前 + 提前 return，避免 double-resume 抛 StateError ✅ 防御设计正确

### 4. Task 4 mock API ↔ Task 5 _handle_trigger MockDataLoader ✅
- sync_mock_api 路由 `/{platform}/{kind}` 返回 `{orders/payments/spends: [...]}` ↔ MockDataLoader.load_orders/load_payments/load_ad_spends 读同一 JSON 文件 ✅
- n8n 工作流 HTTP 节点 URL（`/api/sync/mock/amazon/orders` 等）↔ 路由前缀 `/api/sync/mock` + path params ✅

### 5. Task 5 SyncAgent ↔ Task 6 graph_registry ✅
- `from agents.同步Agent.sync_agent import SyncAgent` import 路径正确（中文目录名，与 aftersale/guide 等既有 Agent 同模式）✅
- `SyncAgent(llm=llm, mcp=_dispatch)` ↔ `__init__(self, llm=None, mcp=None, hil=None)` 签名兼容（hil 有默认值）✅
- `f.register_node("sync", sync.run)` ↔ SyncAgent.name = "sync" + async run(state) ✅
- conditional_edge `"sync": "sync"` + for 循环含 "sync" + route_by_intent valid 集合含 "sync" ✅ 全链路对齐
- RouterAgent `_rule_based_route` 返回 "sync" ↔ graph_registry route_by_intent 接受 "sync" ✅

### 6. BaseAgent 基类契约 ✅
- SyncAgent 继承 BaseAgent，实现 name/system_prompt/run ✅
- 调用 `_last_user_message` / `_chat(state, extra_context=...)` / `_assistant_msg` / `_call_tool` — 均与 BaseAgent 签名一致 ✅
- `_call_tool("n8n.trigger_workflow", {...})` ↔ BaseAgent._call_tool(full_name, params) → mcp.call_tool ✅
- 异常捕获 `except (ToolError, MCPToolError)` — 两者均存在于 core.exceptions（ToolError line 31, MCPToolError line 103）✅

## Code Quality

### Critical
无。

### Important
- **`.gitignore` 未覆盖 M5 生成物**：`.gitignore` 只忽略 `storage/checkpoints/*`、`storage/temp_cache/*`、`storage/upload/*`、`storage/embedding_model/`，未覆盖 `storage/sync_mock/` 和 `storage/sync_data.db`。运行 e2e 或测试后这两个路径会出现在工作区（已确认 `git status` 显示 `?? storage/sync_data.db` 和 `?? storage/sync_mock/`），存在被误 `git add` 提交的风险。建议补 `.gitignore`。
- **intervention pause/resume 在 mock 模式下是空转代码**：`_handle_trigger` 调 `hil.pause` 创建 intervention 并传给 n8n，但 agent 不阻塞等待回调，而是直接用 MockDataLoader 加载数据跑对账。callback 写入的 `req.context["sync_result"]` 从未被 agent 读取。这在 mock 阶段是可接受的设计（代码注释已说明"mock 阶段直接读 mock"），但 callback→agent 的数据流未真正端到端打通。非阻塞，属架构权衡。

### Minor
- **3 个文件顶部有遗留路径注释**：`core/sync_data/db.py` L1、`core/sync_data/loader.py` L1、`core/sync_data/gen_mock_data.py` L1 各有一行 `# ecom_agent/core/sync_data/xxx.py`，是 plan 代码块的文件名标记被原样复制进文件。Python 注释无害，但属 copy-paste artifact。
- **`datetime.utcnow()` 弃用警告**：ORM 模型 `default=datetime.utcnow` 触发 SQLAlchemy DeprecationWarning（7 条），这是 plan 指定写法，非本次引入的新问题。
- **e2e 告警副作用**：`_verify_sync_e2e.py` 跑 _handle_trigger 会调 `push_diff_alert`，若 `.env.dev` 配了真实 `FEISHU_WEBHOOK_URL` 会发真实飞书告警。默认值为空字符串时会跳过（`if not url: return`），但文档未显式提醒此副作用。

### Strengths
- 架构一致性强：全部沿用 ecom_agent 惯例（BaseAgent / get_logger / get_settings / EcomState / default_hil / 中文目录命名 Agent）
- 防御设计到位：callback sync 分支前置 + 提前 return 避免 double-resume；n8n 触发失败 try/except 降级读 mock
- YAGNI：无多余文件/函数，每个模块职责单一
- 测试覆盖完整：31 个 M5 测试覆盖数据层/对账/告警/回调/Agent/路由全链路，实跑全过
- 中文注释一致性良好

## Risks & Gaps

| 风险/遗漏 | 严重度 | 说明 |
|---------|--------|------|
| .gitignore 未覆盖 storage/sync_mock/ + sync_data.db | 中 | 生成物误提交风险，2 行修复 |
| intervention 空转（mock 模式不阻塞回调） | 低 | 代码注释已说明，属设计权衡，非 bug |
| 全量回归 2 个预先失败 | 低 | test_config（LLM_MODEL 环境值不符）+ test_graph_flow shutdown（async CancelledError 抖动），均非 M5 引入，M5 未改这两个文件 |
| e2e 飞书告警副作用未文档化 | 低 | 默认 webhook 空时跳过，但配了真实 URL 会发告警 |
| SQLAlchemy 依赖 | 已解决 | Task 1 补充 commit（96a146a）已加入 requirements.txt |

## Merge Readiness

- **分支提交状态**：HEAD=8c39b6b，8 个 commit 全部在分支，提交树干净
- **工作区状态**：有未跟踪的生成文件（`storage/sync_data.db`、`storage/sync_mock/`）和 `.superpowers/` 目录，均不会进入 merge（untracked）
- **预先修改**：`storage/chromadb/chroma.sqlite3` 有 modified（RAG 遗留，非 M5）
- **测试回归**：31 个 M5 测试全过；全量 393 passed / 2 failed（2 个均为预先存在，非 M5 引入）
- **merge 前清理项**：
  1.（建议）补 `.gitignore`：加 `storage/sync_mock/` 和 `storage/sync_data.db`，防止后续误提交
  2.（可选）删除 3 个文件的遗留路径注释行
  3. merge 后清理工作区的 `storage/sync_data.db` 和 `storage/sync_mock/`（本地生成物，不入库）

## Verdict

**APPROVED FOR MERGE**

分支实现完整覆盖 plan 7 个 task，跨 task 接口契约全部对齐（字段名/类名/import 路径/方法签名），31 个 M5 测试全过，无新增回归失败。2 个预先失败与 M5 无关。唯一的建议项是补 `.gitignore` 覆盖生成物（2 行改动，非阻塞）。

## 必修项列表

无阻塞性必修项。以下为建议项（可 merge 后处理）：

1. **[建议] `.gitignore` 补 2 行** — 文件：`.gitignore`，末尾追加：
   ```
   storage/sync_mock/
   storage/sync_data.db
   ```
   原因：e2e/测试会在 `storage/` 下生成这两个路径，当前未被忽略，存在误提交风险。

2. **[可选] 删除 3 个文件顶部的遗留路径注释** — 文件：
   - `core/sync_data/db.py` L1 `# ecom_agent/core/sync_data/db.py`
   - `core/sync_data/loader.py` L1 `# ecom_agent/core/sync_data/loader.py`
   - `core/sync_data/gen_mock_data.py` L1 `# ecom_agent/core/sync_data/gen_mock_data.py`
   原因：plan 文件名标记被原样复制进文件，属 copy-paste artifact，无害但不整洁。
