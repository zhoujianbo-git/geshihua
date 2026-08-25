# Task 4 Report: n8n 采集工作流 JSON + mock API + callback 分支

> 分支 `feat/m5-sync-agent`，BASE = ba777d5

## 1. 实际创建/修改的文件列表

**新建：**
- `deploy/docker/n8n_import/sync_collect_workflow.json` —— n8n 采集工作流（逐字照搬 brief）
- `gateway/sync_mock_api.py` —— mock 数据 HTTP 路由（逐字照搬 brief）
- `tests/test_sync_callback.py` —— sync callback 单测（逐字照搬 brief，字段名与实际模型一致）

**修改：**
- `server.py` —— 在现有 `app.include_router(...)` 段追加 `sync_mock_router` 注册（模块级，按现有模式）
- `gateway/n8n_callback_api.py` —— 追加 sync-collect 回调分支（early-return 守卫，详见第 2/5 节）

## 2. 读现有文件发现的字段名差异

**无差异。** N8nCallback 模型实际字段名与 brief 假设完全一致：

| 字段 | brief 假设 | 实际模型 (`n8n_callback_api.py` L26-30) |
|---|---|---|
| workflow_id | `workflow_id` | `workflow_id: str` ✓ |
| thread_id | `thread_id` | `thread_id: Optional[str]` ✓ |
| intervention_id | `intervention_id` | `intervention_id: Optional[str]` ✓ |
| status | `status` | `status: str` ✓ |
| result | `result` | `result: Optional[dict[str, Any]]` ✓ |

`HumanInLoop` 签名也与 brief 一致：`pause(thread_id, reason, *, context=None)`、`resume(intervention_id, *, approved, comment="")`、`get(intervention_id)`。`MockDataLoader.load_orders/load_payments/load_ad_spends(day, platform=...)` 签名与 brief 一致。因此 `sync_mock_api.py` 与测试均逐字照搬，无需调整字段名。

## 3. 测试命令 + 输出

```
python -m pytest tests/test_sync_callback.py -v
```
```
tests/test_sync_callback.py::test_sync_callback_wakes_intervention PASSED [100%]
============================== 1 passed in 1.70s ==============================
```

回归验证（确保改动不破坏现有逻辑）：
```
python -m py_compile server.py gateway/n8n_callback_api.py gateway/sync_mock_api.py tests/test_sync_callback.py
python -m pytest tests/test_human_in_loop.py tests/test_sync_callback.py -v
```
```
compile_exit=0
... 19 passed in 0.77s   # 18 个 HIL 回归 + 1 个新增 sync_callback，全绿
```

## 4. commit hash

`770c943` —— `feat(sync): Task4 add n8n collect workflow + callback branch`（5 files changed, 122 insertions）。分支 `feat/m5-sync-agent`。

注：`.superpowers/` 目录按仓库约定（Task 1/2/3 同样）保持未跟踪，报告作为本地 meta 不入库。

## 5. 自我审查发现

**5.1 sync 分支位置偏离 brief 字面"末尾"（必要偏离）**

brief Step 4 说"在 callback 函数末尾追加 sync 分支"，但实际 `n8n_callback_api.py` 的 callback 没有任何 `workflow_id` 分支——它对**所有**回调统一执行：① `default_hil.resume(intervention_id)` ② session 存储 ③ 飞书推送，最后 `return {"received": True}`。

`HumanInLoop.resume` 的实现（`core/human_in_loop.py` L123-124）在请求状态非 PENDING 时**抛 `StateError`**，即 double-resume 不安全。若把 sync 分支（自带 `resume` + `return`）放在 literal 末尾：
- 放在 `return {"received": True}` 之后 → 死代码（不可达）；
- 放在最终 return 之前 → sync 回调先被通用块 resume 一次，sync 分支再 resume 第二次会抛 `StateError`，且 sync 数据会被推到飞书售后群（sync 不是售后工单，不应走售后推送/ session 存储）。

**决策**：把 sync 分支作为 early-return 守卫，放在日志块之后、`# 1. 接通 HumanInLoop 唤醒` 通用块之前。这样：
- sync 回调：sync 分支对仍 PENDING 的请求 resume 一次 → 写 `sync_result` 到 intervention context → 提前返回，跳过通用 resume / session / 飞书推送；
- 非 sync 回调：sync 分支不匹配，原样穿透到通用逻辑，**现有行为零改动**。

此放置既满足"只追加、不重写现有逻辑"，又让 sync 分支可达且不抛错。brief 的"末尾"是基于"存在 workflow_id 分支"的错误假设；按 brief 自身指示"字段名/调用方式按现有模型调整"，分支位置同理按现有代码结构调整为可达位置。

**5.2 省略分支内冗余 `from core.human_in_loop import default_hil`**

brief sync 分支代码块内有局部 `from core.human_in_loop import default_hil`，但该模块顶部（L15）已 `from core.human_in_loop import default_hil`。为避免冗余/遮蔽，省略局部 import，直接用顶部已导入的 `default_hil`。行为完全一致。

**5.3 测试覆盖范围说明**

`test_sync_callback.py`（逐字照搬 brief）直接测 `HumanInLoop` + `N8nCallback` 字段构造，未通过 HTTP endpoint 调 callback 函数。因此该测试验证的是 HIL 行为 + payload 模型字段，未验证 sync 分支的路由集成。这是 brief 设计的测试范围，未扩展（YAGNI）。如需端到端验证 sync 分支位置正确性，需另写 `TestClient` 打 `POST /api/n8n/callback` 的测试，超出本 task 范围。

## 6. 状态

**DONE_WITH_CONCERNS** —— 全部验证清单完成、测试通过、已 commit。concern：sync 分支位置相对 brief 字面"末尾"有偏离（见 5.1，已论证为必要偏离）；测试未覆盖 callback HTTP 路径（见 5.3，brief 原设计如此）。
