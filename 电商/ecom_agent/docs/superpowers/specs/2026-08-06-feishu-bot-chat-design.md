# 飞书机器人对话接入设计

- 日期：2026-08-06
- 范围：把电商 Agent 对话能力接入飞书机器人的 IM 私聊，复用现有 graph + 单例 MCP 调度中心
- 状态：设计中

## 1. 背景与目标

### 1.1 背景

项目已有完整的对话链路：
- [core/graph_registry.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/core/graph_registry.py) 注册 router → guide/order_query/aftersale/risk_control/sync → END 的 LangGraph 图
- [gateway/api_router.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/gateway/api_router.py) 暴露 HTTP `/api/chat` 单轮对话
- [feishu_sdk/ws_client.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/feishu_sdk/ws_client.py) 已建立飞书 WebSocket 长连接，目前只接收审批事件转发给 n8n

当前对话入口仅 HTTP API，飞书侧只用于审批告警单向推送。

### 1.2 目标

用户在飞书 App 内直接与机器人对话，复用同一套 Agent / MCP / LLM，与 HTTP API 用户共享 graph 单例但会话隔离。

### 1.3 非目标（本期显式不处理）

- 飞书 IM 内触发审批流（sync trigger 走 n8n 审批 → 飞书卡片审批）
- n8n 回调结果主动推送回触发用户（需 open_id ↔ intervention_id 映射）
- 富媒体消息（图片/语音/卡片）
- 群聊 @机器人 后才响应（本期所有 IM 消息都会被处理）
- 飞书用户与 HTTP API 用户身份打通
- 飞书开放平台后台配置（事件订阅、应用权限申请）—— 文档说明手动步骤，不在代码内自动化

## 2. 方案选型

三个候选方案已对比，最终选择**方案 A**：

| 方案 | 思路 | 评价 |
|---|---|---|
| A 复用 ws 长连接 | ws 线程内注册 `register_p1_im_message_receive_v4`，跨线程桥接到主 loop | ✅ 复用基础设施最大化、开发环境零配置、单例一致性 |
| B HTTP webhook | 新增 `POST /api/feishu/im-event` 端点 | ❌ 需公网 HTTPS URL + 飞书开放平台配置繁琐 |
| C ws 线程自包含 graph | ws 线程内独立构建 graph | ❌ graph/MCP 单例双构建，状态不一致，MCP 子进程冲突 |

**方案 A 详细理由**：
- ws 线程 + lark 连接已在 [feishu_sdk/ws_client.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/feishu_sdk/ws_client.py) 第 92-128 行稳定运行
- 主 loop 单例（graph + MCP dispatch）保证对话状态一致，不与 HTTP API 入口产生资源竞争
- `asyncio.run_coroutine_threadsafe(coro, main_loop)` 是 Python 标准跨线程协程调用方式，库直接支持

## 3. 架构概览

### 3.1 架构图

```
┌─────────────────────────────────────────────────────────────────┐
│ 飞书开放平台                                                     │
│   ↓ IM 消息事件 P1 im.message.receive_v4                        │
└─────────────────────────────────────────────────────────────────┘
                                ↓ WebSocket 长连接
┌─────────────────────────────────────────────────────────────────┐
│ feishu_sdk/ws_client.py 后台守护线程 + 独立事件循环              │
│   lark.ws.Client                                                 │
│     ├─ register_p2_approval_instance_status_changed_v4          │
│     │   → _handle_approval_event  (原有，转发 n8n)               │
│     └─ register_p1_im_message_receive_v4 ← 新增                 │
│         → im_bot.handle_im_event                                 │
└─────────────────────────────────────────────────────────────────┘
                                ↓ asyncio.run_coroutine_threadsafe
                                  跨线程桥接到主 loop
┌─────────────────────────────────────────────────────────────────┐
│ uvicorn 主事件循环（server.py 启动）                             │
│   ├─ get_default_graph 单例  (graph_registry)                    │
│   ├─ MCP 调度中心单例                                            │
│   └─ feishu_sdk/im_bot.py 处理协程                                │
│         1. 用 open_id 作 session_id 取/建会话                     │
│         2. 追加 user message 到 state                            │
│         3. graph.ainvoke state → reply                           │
│         4. 调 lark-oapi im.v1.message.create 推回                 │
└─────────────────────────────────────────────────────────────────┘
                                ↓ HTTP API
                          回到飞书群/私聊
```

### 3.2 关键组件

1. **复用** [feishu_sdk/ws_client.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/feishu_sdk/ws_client.py) 的线程模型 + lark 连接，仅追加一个 IM handler 注册
2. **新增** `feishu_sdk/im_bot.py` — IM 消息处理逻辑（独立模块，让 ws_client 保持单一职责"管连接"）
3. **新增** `feishu_sdk/feishu_api.py` — lark-oapi IM API 封装（发文本消息），独立于 ws 连接，HTTP 调用
4. **桥接** ws 线程 → 主 loop — 用 `asyncio.run_coroutine_threadsafe(coro, main_loop)` 标准 Python 模式
5. **主 loop 引用** — server.py startup 时把当前 loop 存到 feishu_sdk 模块级变量，供 ws 线程桥接用
6. **会话策略** — 直接复用 [gateway/session_mgr.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/gateway/session_mgr.py) 的 session_mgr 单例，session_id = `f"fs_{open_id}"`（前缀避免与 HTTP API 的 `sess_xxx` 冲突）

### 3.3 不引入新依赖
- `lark-oapi` 已在 [requirements.txt](file:///c:/Users/32584/Desktop/电商/ecom_agent/requirements.txt#L23) 第 23 行
- `asyncio.run_coroutine_threadsafe` 标准库

## 4. 模块拆分 + 改动清单

### 4.1 新增文件（3 个）

#### 4.1.1 `feishu_sdk/im_bot.py` — IM 消息处理核心
- `handle_im_event(data)` — ws handler 入口（同步函数，从 ws_client 调用）
  - 提取 `open_id / chat_id / message_type / text_content`
  - 仅处理 `text` 类型消息；非文本直接回提示
  - 过滤机器人自己发的消息（防自循环）
  - 通过 `asyncio.run_coroutine_threadsafe(_process_async(...), main_loop)` 桥接到主 loop
- `_process_async(open_id, chat_id, text)` — 协程，主 loop 执行
  - session_id = `f"fs_{open_id}"`
  - 从 session_mgr 取或建会话
  - 复用 [api_router.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/gateway/api_router.py) 的 chat_turn 模式：追加 user msg → `graph.ainvoke` → 取最后 assistant
  - 调 `feishu_api.send_text(chat_id, reply)` 推回
  - 异常兜底：回复"对话异常：{e}"

#### 4.1.2 `feishu_sdk/feishu_api.py` — IM API 封装
- `send_text(receive_id, text, *, receive_id_type="chat_id")` — 发文本消息
  - 用 lark-oapi `im.v1.message.create`（同步 client）
  - 懒加载 `lark.Client`（app_id/app_secret 从 settings）
  - 缓存 client 单例
- 内部封装 `_get_lark_client()`，给 ws_client 内的审批转发也留拓展余地（可选，本期不做）

#### 4.1.3 `tests/test_feishu_im_bot.py` — 单元测试
- 详见第 7 节测试策略

### 4.2 修改文件（3 个）

#### 4.2.1 [feishu_sdk/ws_client.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/feishu_sdk/ws_client.py) — 追加 IM handler 注册
- 在 `_run()` 子线程内 `event_handler` builder 链上追加 `.register_p1_im_message_receive_v4(im_bot.handle_im_event)`
- import `from feishu_sdk import im_bot`
- 不改线程模型、不改 lark 连接管理

#### 4.2.2 [feishu_sdk/__init__.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/feishu_sdk/__init__.py) — 导出主 loop setter/getter
- 新增 `set_main_loop(loop)` / `get_main_loop()` 模块级辅助
- 模块级变量 `_main_loop = None`
- 原有 `start_feishu_ws / stop_feishu_ws / push_sync_report / push_diff_alert / save_diffs` 导出保留

#### 4.2.3 [server.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/server.py) — startup 时存主 loop
- `_startup()` 内追加：
  ```python
  import asyncio
  from feishu_sdk import set_main_loop
  set_main_loop(asyncio.get_event_loop())
  ```
- 放在 `start_feishu_ws()` 调用之前
- 无其他改动

### 4.3 不动的文件

- `gateway/api_router.py` — HTTP /api/chat 保持独立，不与飞书 IM 共用入口
- `gateway/session_mgr.py` — 直接复用，无需改
- `core/graph_registry.py` — `get_default_graph()` 单例直接被飞书 handler 复用
- `feishu_sdk/alert.py` — 告警逻辑与 IM 完全独立
- 所有 agents/、business/、core/、mcp_core/ — 业务层不感知消息来自哪个渠道

### 4.4 模块依赖关系

```
server.py
  └─ feishu_sdk.set_main_loop  (startup 时)
  └─ feishu_sdk.start_feishu_ws  (启动 ws 线程)
        │
        └─ feishu_sdk.ws_client._run()  (ws 线程内)
              ├─ register_p2_approval...  (原有)
              └─ register_p1_im_message...  ← 新增
                    │
                    └─ feishu_sdk.im_bot.handle_im_event  (ws 线程同步入口)
                          │
                          └─ asyncio.run_coroutine_threadsafe
                                │
                                └─ feishu_sdk.im_bot._process_async  (主 loop 协程)
                                      ├─ gateway.session_mgr  (取/建会话)
                                      ├─ core.graph_registry.get_default_graph  (跑图)
                                      └─ feishu_sdk.feishu_api.send_text  (推回飞书)
```

每个模块单一职责：
- `ws_client` 只管 ws 连接生命周期
- `im_bot` 只管 IM 消息处理流程
- `feishu_api` 只管调 lark HTTP API
- 桥接通过 `asyncio.run_coroutine_threadsafe` 显式表达，无隐式共享状态

## 5. 数据流 + 会话生命周期

### 5.1 完整数据流（一条消息从进入到回复推送）

```
[1] 飞书用户在飞书 App 内发"昨天销售额多少"
        │
        ▼
[2] 飞书开放平台推 P1 im.message.receive_v4 事件
    （经 lark.ws.Client WebSocket 长连接推到 ws 线程）
        │
        ▼
[3] feishu_sdk/ws_client.py 子线程内
    event_handler.handle_im_event(data) 被调用
        │
        ▼
[4] feishu_sdk/im_bot.py::handle_im_event(data)  [同步函数，ws 线程内]
    a. 解析 data：
         - open_id = data.event.sender.sender_id.open_id
         - chat_id = data.event.message.chat_id
         - msg_type = data.event.message.message_type   (期望 "text")
         - text = json.loads(data.event.message.content)["text"]
    b. 自循环防护：
         - 若 sender_id.open_id == bot_self_open_id → 直接 return
    c. 类型检查：
         - msg_type != "text" → 调 send_text 回"暂仅支持文本消息" → return
    d. 桥接到主 loop：
         - main_loop = feishu_sdk.get_main_loop()
         - asyncio.run_coroutine_threadsafe(
               _process_async(open_id, chat_id, text), main_loop)
        │
        ▼
[5] feishu_sdk/im_bot.py::_process_async(open_id, chat_id, text)  [协程，主 loop]
    a. session_id = f"fs_{open_id}"
    b. state = session_mgr.get_session(session_id)
         - 不存在 → state = default_state(user_id=open_id, session_id=session_id)
                  → session_mgr.update_session(session_id, state)
                  （绕过 session_mgr.create_session，因其内部生成 uuid 键，无法接受自定义 session_id；
                    直接 update_session 用 fs_{open_id} 作为键存入 default_state）
         - 此处 session_mgr 复用方式与 HTTP /api/chat 路径不同（HTTP 走 create_session 生成 sess_xxx），
           但都共用同一个 session_mgr 单例与 _sessions dict，互不冲突（key 前缀区分）
    c. 追加用户消息：
         messages = list(state.get("messages") or [])
         messages.append({"role": "user", "content": text})
         state["messages"] = messages
    d. graph = await get_default_graph()
    e. new_state = await graph.ainvoke(state)
         （路由 → 分流到 guide/order_query/.../sync → END）
    f. 持久化：session_mgr.update_session(session_id, new_state)
    g. reply = _last_assistant(new_state)   (取最后一条 assistant 消息)
        │
        ▼
[6] feishu_sdk/feishu_api.py::send_text(chat_id, reply)
    a. client = _get_lark_client()   (懒加载 lark.Client)
    b. 调 client.im.v1.message.create(
         receive_id_type="chat_id",
         params={"receive_id": chat_id},
         body={"msg_type":"text","content": json.dumps({"text":reply})}
       )
    c. 失败 → logger.error；不向用户暴露异常
        │
        ▼
[7] 飞书用户在 App 内看到机器人回复
```

### 5.2 关键决策点

**自循环防护**：飞书机器人发消息也会触发 `im.message.receive_v4` 事件，必须过滤，否则无限自循环。bot 自己的 open_id 通过 `lark.Client` 启动时拿到（或在 ws_client 启动日志里已知 app_id）。**本期简化**：在 settings 里加可选配置 `FEISHU_BOT_OPEN_ID`，用户在飞书开放平台后台查到后填入；不填则跳过自循环检查（开发期可接受）。后续迭代做启动时自动获取。

**session_id 命名**：`fs_{open_id}` 前缀避免与 HTTP API 的 `sess_xxx` 混淆，便于日志区分渠道来源。

**会话复用**：同一用户连续发消息 → 复用同一 session_id → graph.ainvoke 自动累积上下文（LangGraph add_messages reducer）。第一次消息时直接通过 `session_mgr.update_session(fs_{open_id}, default_state(...))` 建立新会话条目（不走 create_session 方法，原因见 5.1 步骤 b）。

**会话过期**：当前 [session_mgr.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/gateway/session_mgr.py) 是纯内存 dict，**无 TTL 清理逻辑**（`SESSION_TTL_SECONDS` 配置项存在但未实现），session 进程生命周期内一直有效。本期飞书路径不引入新的过期机制，与 HTTP /api/chat 路径行为一致；进程重启后所有会话丢失（包括飞书和 HTTP）。后续如需过期清理应在 session_mgr 层统一实现，本期不做。

**同步等待**：`_process_async` 全程在主 loop，与 HTTP `/api/chat` 共享 graph 单例 + MCP 调度中心单例。MCP stdio 子进程不会被两个 loop 抢占（因为只有主 loop 调工具调用）。

### 5.3 与 sync agent 的兼容性

sync agent 的 `_handle_trigger` 流程会调 `n8n.trigger_workflow` + `self.hil.pause()`，但当前实现是 fire-and-forget + 立即读 mock 数据返回，所以飞书 IM 用户也能立即收到对账结果回复（mock 数据来源）。

n8n 回调到达时，[n8n_callback_api.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/gateway/n8n_callback_api.py) 的 sync 分支只更新 intervention context，不会主动推飞书 IM。**本期不处理"n8n 回调后向飞书用户推送真实结果"**，作为后续迭代项。

## 6. 错误处理策略

核心原则：**不让单条消息异常搞垮 ws 线程或主 loop**。每层都有兜底，最差情况是回复一条"对话异常"提示给用户。

### 6.1 ws 线程层（feishu_sdk/ws_client.py）
- IM handler 注册在 lark EventDispatcherHandler 内，SDK 本身对 handler 异常有 try/except 兜底（不会让 ws 循环崩）
- 额外保险：`im_bot.handle_im_event` 整体包 try/except，吞掉所有异常只记 logger.error，**绝不向上抛**
- 桥接调用 `asyncio.run_coroutine_threadsafe` 如果 main_loop 为 None（启动时序问题）→ logger.error + return，不阻塞 ws 线程

### 6.2 消息解析层（im_bot.handle_im_event）
- data 字段缺失：用 `getattr(data.event, "xxx", None)` 防御式取值，关键字段缺失 → logger.warning + return（不回消息，避免对错误事件回响）
- content JSON 解析失败：try/except json.JSONDecodeError → 回"消息格式异常，请重发"
- msg_type 检查：非 text → 回"暂仅支持文本消息"（明确告知用户能力边界）

### 6.3 主 loop 协程层（im_bot._process_async）
- session_mgr 调用异常：try/except → 回"会话异常：{e}"
- `get_default_graph()` 异常：通常发生在启动初期 MCP 子进程未就绪 → 回"系统启动中，请稍后重试"
- `graph.ainvoke(state)` 异常：最常见，LLM 调用失败 / MCP 工具失败 → 回"对话异常：{e}"，**会话状态不持久化**（避免把半截坏 state 存进去导致后续都坏）
- `session_mgr.update_session` 异常：logger.error，但 reply 已经发出，不影响用户看到回复

### 6.4 回复推送层（feishu_api.send_text）
- lark API 调用失败（网络 / 鉴权 / 限频）：try/except → logger.error，不抛
- **不重试**：MVP 不做指数退避，失败就失败，用户感知"机器人没回"会重发触发新一轮
- token 过期：lark-oapi SDK 自动刷新 tenant_access_token，无需手动处理

### 6.5 自循环防护
- 首次 IM 消息到达时，记录 bot 自己的 open_id（通过 settings.FEISHU_APP_ID 转 open_id，或在 lark 启动时调 `auth.v3.app_access_token` + `user.v3.userInfo` 拿 bot open_id）
- MVP 简化：**只在 settings 里加可选配置 `FEISHU_BOT_OPEN_ID`**，用户在飞书开放平台后台查到后填入；不填则跳过自循环检查（开发期可接受）
- 后续迭代做启动时自动获取

### 6.6 错误回退链（按严重度）

| 严重度 | 场景 | 用户看到 | 系统行为 |
|---|---|---|---|
| Info | 正常对话 | LLM 回复 | session 持久化 |
| Warn | 非文本消息 | "暂仅支持文本消息" | 不进 graph |
| Warn | 主 loop 未就绪 | （无回复） | logger.error + 丢弃，等用户重发 |
| Error | LLM/MCP 异常 | "对话异常：{e}" | session 不持久化 |
| Error | send_text 失败 | （无回复） | logger.error，等用户重发 |
| Fatal | ws 线程崩 | （机器人完全无响应） | 兜底由 SDK + lark.ws.Client 自动重连 |

## 7. 测试策略

### 7.1 单元测试 — `tests/test_feishu_im_bot.py`

不依赖真实飞书/真实 lark SDK，全用 mock：

```python
# 用例覆盖矩阵
test_handle_im_event_filters_bot_self
    - 构造 sender.open_id == "BOT_SELF"，monkeypatch settings.FEISHU_BOT_OPEN_ID="BOT_SELF"
    - 断言：run_coroutine_threadsafe 未被调用，send_text 未被调用

test_handle_im_event_unsupported_msg_type
    - 构造 msg_type="image"
    - 断言：send_text 被调用，文本="暂仅支持文本消息"
    - 断言：graph.ainvoke 未被调用

test_handle_im_event_text_routes_to_session
    - monkeypatch get_default_graph 返回 FakeGraph（ainvoke 写死返回 {"messages":[{"role":"assistant","content":"你好"}]})
    - monkeypatch send_text 记录调用
    - 构造 text 消息
    - 断言：session_mgr 出现 fs_{open_id} 键
    - 断言：send_text 收到 reply="你好"

test_handle_im_event_creates_new_session_on_first_msg
    - 首次消息：session_mgr.get_session 返回 None
    - 断言：session_mgr.update_session 被调用，key=f"fs_{open_id}"，value 为 default_state
    - 断言：session_mgr.create_session 未被调用（飞书路径绕过它）

test_handle_im_event_exception_returns_error
    - monkeypatch get_default_graph 抛 RuntimeError("llm down")
    - 断言：send_text 收到 "对话异常：llm down"
    - 断言：session_mgr.update_session 未被调用（坏 state 不持久化）

test_handle_im_event_content_json_parse_failure
    - 构造 message.content = "not a json"
    - 断言：send_text 收到 "消息格式异常，请重发"

test_process_async_missing_main_loop
    - monkeypatch feishu_sdk.get_main_loop 返回 None
    - 断言：handle_im_event 调用后 send_text 未被调用（早 return）

test_send_text_lark_api_failure_does_not_raise
    - monkeypatch lark_client.im.v1.message.create 抛 Exception
    - 断言：send_text 不抛
```

### 7.2 集成测试 — 不在 MVP 范围

- 真实飞书联调需手动在飞书开放平台配置事件订阅 + 私聊机器人验证
- 在 README 记录手动验证步骤，不在 pytest 自动化

### 7.3 现有测试不受影响

- 410 个已通过测试均不引用新模块，零回归风险
- 新增测试独立文件，不与现有测试耦合

### 7.4 覆盖率目标

- `feishu_sdk/im_bot.py` ≥ 90%（核心路径全覆盖）
- `feishu_sdk/feishu_api.py` ≥ 70%（lark client 初始化难测，靠 monkeypatch）
- `feishu_sdk/ws_client.py` 修改部分：仅追加一行 IM handler 注册，不专门测试（ws_client 原有测试覆盖空白，本次不补）

### 7.5 不引入新测试依赖

- 用 `pytest` + `pytest-asyncio` + `monkeypatch`（已在 [requirements.txt](file:///c:/Users/32584/Desktop/电商/ecom_agent/requirements.txt)）
- FakeGraph / FakeSession 用现有项目惯用 class 风格（参考 [tests/test_sync_agent.py:6](file:///c:/Users/32584/Desktop/电商/ecom_agent/tests/test_sync_agent.py#L6) 的 FakeLLM 模式）

## 8. 配置项变更

### 8.1 新增 .env.dev 配置

```env
# 飞书机器人自循环防护（可选；空值则跳过检查）
FEISHU_BOT_OPEN_ID=
```

### 8.2 settings.py 对应字段

在 [config/settings.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/config/settings.py) 飞书配置段追加：

```python
FEISHU_BOT_OPEN_ID: str = ""
```

## 9. 部署 / 启动流程

### 9.1 飞书开放平台后台手动配置（一次性）

1. 登录 [飞书开放平台](https://open.feishu.cn/app) 选自建应用
2. 「事件与回调」→ 选择「长连接模式」（不需要公网 URL）
3. 添加事件订阅：`im.message.receive_v4`
4. 「权限管理」申请并开通以下权限：
   - `im:message`（接收消息）
   - `im:message:send_as_bot`（发送消息）
5. 「版本管理与发布」→ 创建版本并提交审核（企业自建应用通常自动通过）
6. 在应用详情页拿到机器人 open_id 填入 .env.dev 的 `FEISHU_BOT_OPEN_ID`

### 9.2 启动顺序

```
1. uvicorn 加载 server.py
2. startup hook:
   a. set_main_loop(asyncio.get_event_loop())  ← 新增
   b. await get_default_graph()                ← 启动 MCP 子进程
   c. start_feishu_ws()                         ← 启动 ws 线程，注册 IM handler
3. ws 线程内 lark.ws.Client.start() 阻塞
4. 用户在飞书发消息 → 进 handle_im_event → 桥接 _process_async
5. shutdown：stop_feishu_ws + shutdown dispatch
```

### 9.3 本地开发

无需公网 URL，无需 ngrok。只要 `.env.dev` 的 `FEISHU_APP_ID / FEISHU_APP_SECRET` 正确，启动 `python server.py` 即可与飞书机器人对话。

## 10. 验收标准

### 10.1 功能验收

- [ ] 飞书私聊机器人发文本消息 → 机器人 ≤ 5s 内回复
- [ ] 连续对话上下文保持（同一用户第二轮能引用第一轮内容）
- [ ] 发图片/语音 → 回"暂仅支持文本消息"
- [ ] LLM 异常 → 回"对话异常：{错误信息}"
- [ ] 系统启动初期（graph 未就绪）发消息 → 用户可见提示
- [ ] 机器人自己发的消息不会触发自循环
- [ ] HTTP `/api/chat` 接口仍正常工作（无回归）

### 10.2 测试验收

- [ ] `tests/test_feishu_im_bot.py` 全部 8 个用例通过
- [ ] 整套 pytest 失败数不增加（基线 410 passed / 3 failed，本次只增不减）
- [ ] `feishu_sdk/im_bot.py` 覆盖率 ≥ 90%

### 10.3 代码质量

- [ ] 新增模块单一职责，无跨层调用
- [ ] 新增 import 不破坏现有模块边界
- [ ] 中文注释/docstring 全程中文，符合项目惯例
- [ ] 不引入新依赖

## 11. 后续迭代方向（不在本期）

1. **n8n 审批结果回推飞书用户**：在 [n8n_callback_api.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/gateway/n8n_callback_api.py) sync 分支记录 intervention_id → open_id 映射，回调到达时主动 `send_text` 通知用户
2. **群聊 @机器人 模式**：解析 `data.event.message.mentions` 判断是否 @bot，仅 @bot 时响应
3. **自循环防护自动化**：ws_client 启动时调 lark API 自动获取 bot open_id，无需手动配置
4. **富媒体消息**：图片走 OCR + 视觉模型，语音走 ASR
5. **飞书 IM 卡片审批**：sync trigger 在 IM 内发审批卡片，用户点击按钮代替 n8n 工作流界面
6. **多机器人负载**：单 ws 线程瓶颈时考虑多线程或多进程 fan-out

## 附录 A：相关文件引用

| 文件 | 角色 |
|---|---|
| [feishu_sdk/ws_client.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/feishu_sdk/ws_client.py) | ws 连接管理（复用，追加一行注册） |
| [feishu_sdk/alert.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/feishu_sdk/alert.py) | 告警推送（独立） |
| [gateway/api_router.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/gateway/api_router.py) | HTTP /api/chat 入口（独立） |
| [gateway/session_mgr.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/gateway/session_mgr.py) | 会话管理（复用） |
| [core/graph_registry.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/core/graph_registry.py) | graph 单例 + MCP dispatch（复用） |
| [server.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/server.py) | FastAPI 入口（追加 set_main_loop） |
| [config/settings.py](file:///c:/Users/32584/Desktop/电商/ecom_agent/config/settings.py) | 配置加载（追加 FEISHU_BOT_OPEN_ID） |
