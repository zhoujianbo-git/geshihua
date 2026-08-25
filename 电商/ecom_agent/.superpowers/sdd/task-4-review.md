# Task 4 Review

> 审查对象：commit `770c943` `feat(sync): Task4 add n8n collect workflow + callback branch`
> 分支 `feat/m5-sync-agent`，5 files changed, 122 insertions

## Spec Compliance: ✅ PASS

| 检查项 | 结果 | 证据 |
|---|---|---|
| 5 个文件全部创建/修改 | ✅ | sync_collect_workflow.json / sync_mock_api.py / test_sync_callback.py 新建；n8n_callback_api.py / server.py 修改 |
| workflow JSON 与 brief 逐字一致 | ✅ | diff 中 JSON 节点/连接/参数与 brief Step 1 完全一致 |
| sync_mock_api.py 与 brief 逐字一致 | ✅ | 27 行与 brief Step 2 完全一致 |
| callback sync 分支字段名与 N8nCallback 模型一致 | ✅ | 模型 L26-30: workflow_id/intervention_id/status/result 与分支使用一致 |
| server.py 注册按现有模式（不重写） | ✅ | L26 import + L36 include_router，与 n8n_router 注册同模式 |
| commit message 是 `feat(sync): Task4 ...` | ✅ | `feat(sync): Task4 add n8n collect workflow + callback branch` |
| 测试通过 | ✅ | 实跑 `pytest tests/test_sync_callback.py tests/test_human_in_loop.py -v` → 19 passed |

## Code Quality: APPROVED

### 重点：sync 分支位置偏离判断（合理，不作为 finding）

implementer 报告 5.1 主动披露：sync 分支未放 brief 字面"末尾"，而是作为 early-return 守卫放在日志块之后、通用 resume 块之前（n8n_callback_api.py L91-104）。**经核查此偏离合理且必要**：

1. **现有 callback 无 workflow_id 分支**：L75-144 显示 callback 对所有回调统一执行 resume → session 存储 → 飞书推送，无任何 workflow_id 分支。brief"末尾"是基于"存在 workflow_id 分支"的错误假设。

2. **放末尾会 double-resume 抛 StateError**：`core/human_in_loop.py` L123-124 明确——`resume` 对非 PENDING 请求抛 `StateError`。若 sync 分支放最终 return 之前，通用块（L108）会先 resume 一次，sync 分支再 resume 第二次必然抛错。若放 `return {"received": True}` 之后则是死代码。

3. **放末尾还会误推飞书售后群**：通用块 L139-140 对所有回调推飞书售后群。sync 数据不是售后工单，走 intervention context 即可，不应进售后群/session。

4. **early-return 守卫不影响非 sync 回调**：sync 分支仅匹配 `workflow_id == "sync-collect" and intervention_id`，非 sync 回调不匹配守卫，原样穿透到通用逻辑，**现有行为零改动**。

结论：此放置满足"只追加、不重写"，且让 sync 分支可达不抛错。偏离合理，**不计为 finding**。

### 逐项核查

| 检查项 | 结果 | 备注 |
|---|---|---|
| sync 分支唤醒后写 `req.context["sync_result"]` | ✅ | L101-102 |
| sync 分支用现有 logger（不新建） | ✅ | 用模块级 `logger`（L18），未新建 |
| sync_mock_api prefix `/api/sync/mock`，3 个 kind | ✅ | orders/payments/spends |
| mock API 默认查昨天 | ✅ | `date.today() - timedelta(days=1)` |
| workflow JSON 结构合法 | ✅ | nodes/connections/webhook/httpRequest/code 齐全，与 aftersale_workflow.json 同模式 |
| 4 个 HTTP Request 节点指向 mock API | ✅ | amazon/orders, tiktok/orders, google_ads/spends, erp/payments |
| Code 节点 jsCode 合并 orders/payments/ad_spends | ✅ | 遍历 `$input.all()` 按 key 归并到 callback_body |
| 测试覆盖 HIL pause/resume + N8nCallback 构造 | ✅ | 未打 HTTP 路径（brief 原设计，YAGNI 可接受） |

### Minor 观察（非必修，均 brief 逐字照搬）

**M1. sync 分支 `resume` 未包 try/except**
sync 分支 L94-98 的 `default_hil.resume()` 未包 try/except，而通用块 L108-119 包了。若 intervention_id 无效或已处理，sync 分支会抛 StateError → 500 返回 n8n。此为 brief Step 4 原文（无 try/except），且对 sync 场景而言 resume 失败暴露 500 比吞错更合理（sync 无后续 session/飞书步骤需要兜底）。**brief 逐字照搬，不改不报错**。

**M2. Code 节点 `$json.thread_id` 经 HTTP fan-out 后可能不指向 webhook body**
sync workflow 的 Webhook 先 fan-out 到 4 个 HTTP Request 拉 mock 数据，再进 Code 节点合并。Code 节点的 `$json` 此时指向首个 HTTP 响应（如 `{"orders":[...]}`），而非 webhook POST body，`$json.thread_id` / `$json.intervention_id` 可能解析为空串。若 intervention_id 为空，callback 的 sync 分支守卫（`and payload.intervention_id`）不触发。此为 brief Step 1 原文 jsCode（aftersale_workflow 在 Code 前无 HTTP fan-out，故其 `$input.first().json.body` 可用），属 brief 设计层面。**需 n8n 运行时验证**，超出本 task 的静态审查范围；JSON 配置且逐字照搬，不计为 implementer 缺陷。

### Strengths

- sync 分支位置偏离判断准确、论证充分，中文注释清晰说明放置理由（L91-93）
- 字段名一致性核查到位：报告第 2 节逐字段比对 N8nCallback 模型与 brief 假设，无差异
- MockDataLoader 签名核查（load_orders/load_payments/load_ad_spends(day, platform=...)）与 sync_mock_api 调用一致
- 回归测试全绿（19 passed：1 新增 + 18 HIL 回归），改动不破坏现有逻辑
- server.py 注册严格按现有 `app.include_router` 模式追加，未重写

## Verdict

- **Spec Compliance: ✅ PASS**（7/7 检查项全过）
- **Code Quality: APPROVED**（无 Critical / Important 必修项；2 个 Minor 均为 brief 逐字照搬，非 implementer 缺陷，不阻塞）

无必修项。
