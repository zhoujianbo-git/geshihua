# LangGraph 架构与 State 设计

> 电商多智能体系统（ecom_agent）的编排核心说明。
> 更新日期：2026-08-15（含 8 月中旬客服 Agent 替换导购、运营 Agent 待接入的最新状态）

---

## 一、LangGraph 在项目中的定位

LangGraph 是本项目的**多智能体编排引擎**：把 6 个业务 Agent 组织成一张可执行图，任何入口的用户消息都流经这张图完成"理解 → 路由 → 处理 → 回复"。

它解决的核心问题：

| 问题 | LangGraph 的解法 |
|------|-----------------|
| 多 Agent 如何协作 | 状态共享（黑板模式）：节点读写同一个 `EcomState`，互不直接传参 |
| 意图如何分发 | 条件边：`router` 写 `state.intent`，`route_by_intent()` 自动跳转到对应 Agent |
| 多轮对话如何连续 | `messages` 用 `add_messages` reducer 自动追加 + checkpoint 持久化 |
| 入口如何统一 | 飞书 / HTTP / CLI 都只调 `graph.ainvoke(state)`，行为完全一致 |
| 资源如何管理 | `build_graph()` 建图时启动 MCP 调度中心，`shutdown()` 统一关闭 |

---

## 二、图结构设计

### 2.1 节点与边

```
START → [router 路由Agent] ──条件边（state.intent）──→ 6 个业务节点 → END
```

| 节点 | 职责 | 工具/外部依赖 |
|------|------|--------------|
| `router` | LLM 结构化意图识别 + 上下文继承（承接语沿用上一轮领域） | intent_detector |
| `service` 客服 | 知识库问答 / 闲聊（RAG + LLM） | rag MCP |
| `order_query` 订单 | 订单/物流查询 | order MCP |
| `aftersale` 售后 | 退款工单 + 飞书审批闭环 | order MCP + 审批 API |
| `risk_control` 风控 | 大额订单拦截 + 人工审批 | order MCP + 审批 API |
| `sync` 同步 | 对账触发/查询/解释（n8n 采集 → 落库 → 台账 → 推送） | n8n MCP + SQLite |
| `end` 结束 | 输出告别语 | — |

- **当前是"直通"结构**：单轮 = 一次路由 + 一个业务节点，节点完成后直接 `END`（没有多步链）。
- **加新 Agent 的成本**：新建 Agent 类 → `graph_registry.py` 注册节点 + 加意图标签和条件边映射即可，调用方零改动。

### 2.2 条件路由

```python
def route_by_intent(state: EcomState) -> str:
    intent = state.get("intent") or "service"
    valid = {"service", "order_query", "aftersale", "risk_control", "sync", "end"}
    return intent if intent in valid else "service"   # 非法意图兜底到客服
```

### 2.3 GraphFactory 封装

`core/graph_factory.py` 把 LangGraph 的 StateGraph 包了一层，提供：

- `register_node(name, fn)` / `unregister_node(name)` — 节点注册（校验保留字 START/END）
- `add_edge` / `add_conditional_edge(from, router_fn, mapping)` — 边连接
- `set_entry(name)` / `build()` — 入口设置与编译
- `list_nodes()` / `list_edges()` — 图自省（用于测试/调试）

---

## 三、State 设计（EcomState）

### 3.1 定义

```python
class EcomState(TypedDict, total=False):
    # 会话标识
    user_id: str
    session_id: str

    # 消息历史（reducer：追加而非覆盖）
    messages: Annotated[list, add_messages]

    # 意图识别与路由
    intent: Optional[str]
    routed_agent: Optional[str]

    # 业务数据
    order_info: Optional[dict]
    cart: list[dict]
    aftersale_ticket: Optional[dict]

    # 风控与人工介入
    risk_flag: bool
    handoff_to_human: bool
    handoff_reason: Optional[str]

    # n8n 工作流联动
    n8n_workflow_id: Optional[str]
    n8n_callback_token: Optional[str]

    # 扩展字段（运行时写入：dialog_channel / intent_extract /
    # last_routed_agent / sync_real_result / approval_result 等）
    metadata: dict
```

### 3.2 字段分组与语义

| 分组 | 字段 | 语义 |
|------|------|------|
| 会话标识 | `user_id` / `session_id` | 区分对话者与持久化会话 |
| 消息历史 | `messages` | **唯一带 reducer**（`add_messages`）：每次节点返回自动【追加】 |
| 意图路由 | `intent` / `routed_agent` | router 写入，条件边据此分发 |
| 业务数据 | `order_info` / `cart` / `aftersale_ticket` | 查询结果快照，供回复与后续节点读取 |
| 风控介入 | `risk_flag` / `handoff_to_human` / `handoff_reason` | 大额订单挂起人工审批的标志 |
| n8n 联动 | `n8n_workflow_id` / `n8n_callback_token` | 触发的工作流与回调查询令牌 |
| 扩展 | `metadata` | 运行时约定字段（见下），避免改 schema |

### 3.3 关键设计：reducer 的"追加 vs 覆盖"

这是整个状态设计里**最容易踩坑**的一点：

- **`messages` 有 reducer（`add_messages`）**：节点返回 `{"messages": [{"role": "assistant", ...}]}` 时，LangGraph 自动**追加**到历史，不会覆盖。多轮对话因此天然连续。
- **其他字段没有 reducer**：节点返回 dict 时若携带这些字段，就是**整体覆盖**。约定：
  - 节点不关心某字段 → **不要返回它**（保留原值）
  - 节点要修改 `metadata` → **先读全量再写回**（`meta = state.get("metadata") or {}; meta["x"]=...; return {"metadata": meta}`），否则会丢掉其他节点写入的字段（如 `dialog_channel`）

### 3.4 metadata 约定字段（运行时写入）

| 字段 | 谁写 | 用途 |
|------|------|------|
| `last_routed_agent` | router | 上下文继承：下一轮承接语沿用领域 |
| `intent_extract` | router | LLM 提取的 `intent/sku/order_id/target_day/sync_action/is_followup` |
| `dialog_channel` | dialog.py | 飞书/HTTP 通道信息，sync 结果按此推送 |
| `sync_real_result` | n8n 回调 | HTTP 用户异步回查对账结果（一次性） |
| `approval_result` | n8n 回调 | 审批结果，用户回查返回（一次性） |

---

## 四、Checkpoint 与会话管理（双持久化）

系统有两层会话状态，职责不同：

| 层 | 组件 | 存储 | 生命周期 |
|----|------|------|---------|
| 网关层 | `gateway/session_mgr.py` | 内存 dict（按 session_id） | **进程级**：重启丢失 |
| 图快照 | `core/checkpoint_adapter.py` | `MemoryCheckpointBackend`（按 thread_id 分组、深拷贝、带时间戳） | **进程级**：重启丢失 |

- `CheckpointAdapter` 定义了 `save/load/list/delete` 协议 + `use_backend()`，**后期换 Redis 只需实现 `CheckpointBackend` 接口**（`core/checkpoint_adapter.py` 顶部有 Protocol）。
- `/api/chat` 的实际路径：`session_mgr.get_session(sid)` 取出 state → 追加用户消息 → `graph.ainvoke(state)` → 返回的 `new_state` 整体 `update_session` 回写。
- ⚠️ 已知边界：`HumanInLoop` 的挂起队列也是内存态，**服务重启后待审批/待同步的 intervention 会丢失**（回调找不到对应项），生产化时需要把 hil 挂起信息也持久化。

---

## 五、运行时数据流（以 HTTP "跑一下昨天对账" 为例）

```
1. POST /api/chat {message, user_id}
2. session_mgr 取/建会话 → state
3. state.messages 追加用户消息
4. graph.ainvoke(state):
     START → router
       ├─ intent_detector：LLM 输出 {intent:"sync", target_day, sync_action:"trigger"}
       ├─ state 写入 intent / metadata.intent_extract / last_routed_agent
       └─ 条件边 → sync 节点
       SyncAgent：读 intent_extract → hil.pause 挂起 → n8n.trigger_workflow
                  → 返回 {messages:[安抚语], metadata:{dialog_channel,...}}
       messages 由 reducer 追加 → END
5. 返回 new_state → session_mgr.update_session(sid, new_state)
6. 提取最后一条 assistant 消息 → 响应给用户
7. 异步：n8n 回调 /api/n8n/callback → 落库/对账/台账/推卡片 → 写回会话
```

---

## 六、节点开发约定（给后续加 Agent 的 checklist）

1. 继承 `BaseAgent`（`agents/base_agent.py`），实现 `async def run(state) -> dict`
2. 用 `_last_user_message(state)` 取用户输入；`_chat(state, extra_context)` 调 LLM；`_assistant_msg(content)` 构造返回
3. 返回 dict **只包含要更新的字段**；`messages` 返回 `[{"role":"assistant","content":...}]`（reducer 自动追加）
4. 需要 `metadata` 时先读全量再写回，避免覆盖
5. 工具调用走 `self._call_tool("order.get_order", {...})`（经 MCP 调度中心，ACL 在 `mcp_core/mcp_config.yaml`）
6. 注册：`core/graph_registry.py` 的 `build_graph()` 里实例化 + `register_node` + 在 `route_by_intent`/`INTENTS` 中加意图标签

---

## 七、关键文件索引

| 文件 | 内容 |
|------|------|
| `core/state_schema.py` | EcomState 定义 + `default_state()` |
| `core/graph_registry.py` | 图注册表：节点实例化、条件边、生命周期 |
| `core/graph_factory.py` | GraphFactory：StateGraph 封装（节点/边/编译） |
| `core/checkpoint_adapter.py` | CheckpointAdapter + 内存后端（可切 Redis） |
| `agents/base_agent.py` | Agent 基类：状态读写约定、LLM 调用、工具调用 |
| `gateway/api_router.py` | /api/chat：session 组装 → 图调用 → 持久化 |
| `gateway/session_mgr.py` | 网关层会话存储 |
| `agents/路由Agent/intent_router.py` | router 节点：LLM 意图 + 上下文继承 |

---

## 附：当前已知待办（架构相关）

- **运营 Agent**（`agents/运营Agent/` 下「数据分析」「文案」两个子 Agent）已建目录但**未注册进图**，启用需在 graph_registry 加节点 + 意图标签。
- checkpoint / hil 挂起均为内存态，重启即失——如需生产化，建议做 Redis 持久化 + hil 持久化。
