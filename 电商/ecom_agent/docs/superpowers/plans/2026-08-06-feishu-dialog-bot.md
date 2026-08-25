
# 飞书机器人对话承接实施计划（对话事件回调）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 ecom_agent 现有飞书长连接（审批事件监听）基础上，新增 `im.message.receive_v1` 对话事件回调，让用户直接在飞书里跟机器人对话：用户发消息 → 长连接收到事件 → 复用 `/api/chat` 图调用逻辑跑 Agent → 通过飞书 open API 回发文本消息。

**Architecture:**

- **事件通道**：沿用 `feishu_sdk/ws_client.py` 的 lark WebSocket 长连接（已有审批事件处理器），注册 `P2ImMessageReceiveV1` 处理器
- **跨事件循环方案**：lark ws 客户端跑在独立子线程事件循环，而 `get_default_graph()` 是模块级单例（内含 MCPDispatchCenter async 资源，绑定首次创建的 loop）。直接在新 loop 里调用图会触发 "attached to a different loop"。因此用 **主 loop 代理**：`server.py` startup 时 `set_main_loop(asyncio.get_running_loop())`，ws 回调通过 `asyncio.run_coroutine_threadsafe()` 把对话协程投递到主 loop 执行，与 `/api/chat` 共享同一个图实例，行为完全一致
- **Agent 调用复用**：直接复用 `gateway/api_router.chat(ChatRequest(...))`（纯 async 函数，无 HTTP 依赖），保证飞书路径与 HTTP 路径逻辑一致（含审批结果回查、会话持久化、路由）
- **回复通道**：httpx 直接调飞书开放 API（`tenant_access_token` 内部接口获取 + 缓存；`im/v1/messages` 发文本），不引入 lark Client（避免在子线程 import 的 loop 绑定问题，且便于 mock 测试）
- **会话模型**：`open_id → session_id` 内存映射，一个飞书用户一个连续会话（复用 `gateway/session_mgr`，`user_id=open_id`）

**Tech Stack:** Python 3.12 + lark-oapi 1.7.2（WebSocket 长连接）+ httpx + asyncio + FastAPI

---

## 已确认决策

| # | 项         | 决策                                                                 |
| - | ---------- | -------------------------------------------------------------------- |
| 1 | 事件类型   | `im.message.receive_v1`（长连接模式，无需公网回调地址）               |
| 2 | 消息类型   | 仅处理 `msg_type=text`；其他类型回复引导语                            |
| 3 | 群聊策略   | `chat_type=group` 必须被 @（mentions 非空）才响应，并剥离 @ 文本      |
| 4 | 自身过滤   | `sender_type=app`（机器人自己）不响应                                 |
| 5 | 跨 loop    | 主 loop 代理：`set_main_loop` + `run_coroutine_threadsafe`            |
| 6 | Agent 复用 | 复用 `gateway/api_router.chat`，飞书与 HTTP 行为一致                  |
| 7 | 发消息     | httpx 调开放 API：tenant_access_token 缓存（提前 300s 过期）+ im/v1/messages |
| 8 | 会话       | open_id → session_id 复用，进程内内存态（与 session_mgr 一致）        |
| 9 | 开关       | 未配置 APP_ID/APP_SECRET 时静默跳过（与现有 ws 行为一致）             |

---

## 文件结构

```
ecom_agent/
├─ feishu_sdk/
│  ├─ dialog.py                # 新增：对话承接核心（解析/过滤/投递/回复）
│  ├─ ws_client.py             # 修改：注册 im.message.receive_v1 处理器
│  └─ __init__.py              # 修改：导出 dialog 能力
├─ server.py                   # 修改：startup 里 set_main_loop
├─ tests/
│  └─ test_feishu_dialog.py    # 新增：单测（mock httpx）
├─ _verify_feishu_dialog_e2e.py # 新增：全链路验证（默认 dry-run）
└─ docs/
   ├─ 飞书机器人对话.md          # 新增：配置/运行说明
   └─ superpowers/plans/2026-08-06-feishu-dialog-bot.md  # 本计划
```

## Task 列表

- [ ] Task 1: 编写本 plan 文档
- [ ] Task 2: 实现 `feishu_sdk/dialog.py`
  - `set_main_loop(loop)` / `_submit(coro)` 主 loop 代理
  - `handle_message_event(data)` 同步回调（ws 线程调用）→ 校验过滤 → 提交主 loop
  - `_process_message(...)` 协程：复用 `api_router.chat` → 发飞书回复
  - `_get_tenant_token()` / `_send_text()`（httpx + 缓存）
  - `_parse_text_content()` / `_strip_mentions()` / 事件过滤
- [ ] Task 3: 注册事件 + 接入生命周期（ws_client / __init__ / server.py）
- [ ] Task 4: 单测 + E2E 验证脚本（dry-run）
- [ ] Task 5: 使用文档 + 全量测试通过

## 风险与规避

| 风险                         | 规避                                                     |
| ---------------------------- | -------------------------------------------------------- |
| graph 跨事件循环调用崩溃     | 全部对话协程投递到主 loop 执行，与 /api/chat 共享实例      |
| 机器人自收消息死循环         | 过滤 `sender_type=app`                                    |
| 长连接子线程阻塞影响其他事件 | 回调只做解析+投递，重活全部在主 loop 异步执行             |
| tenant_access_token 过期     | 内存缓存 + expire 提前 300s 刷新                          |
| LLM 回复超时                 | httpx timeout 30s；失败记日志，用户可见"处理失败"提示     |
