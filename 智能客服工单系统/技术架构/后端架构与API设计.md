# 后端架构与 API 设计

> 配套：
> - [`../需求分析/项目一_智能客服工单系统_需求与实现路线.md`](../需求分析/项目一_智能客服工单系统_需求与实现路线.md) — 需求
> - [`技术选型决策记录.md`](技术选型决策记录.md) — 选型理由
> - [`开发流程路线图.md`](开发流程路线图.md) — 何时做什么

本文档回答两个问题：**后端要提供什么功能？后端框架长什么样？**

---

## 1. 后端要提供什么（API 域划分）

按**业务域**划分 7 个 router + 1 个 WebSocket：

| 域 | 前缀 | 主要职责 | 对应需求 |
|----|------|---------|---------|
| 认证 | `/api/auth` | 注册/登录/刷新/me | NFR-3 |
| 聊天 | `/api/chat` | 用户提问、AI 回答 | FR-2.1~2.7 |
| 工单 | `/api/tickets` | 工单 CRUD、状态流转、采纳/驳回 | FR-3.1~3.7 |
| 知识库 | `/api/knowledge` | 文档上传/解析/入库/分类 | FR-1.1~1.8 |
| 知识盲区 | `/api/knowledge/gaps` | 高频转人工聚类 | FR-1.8 |
| 指标看板 | `/api/metrics` | 5 个核心指标 | FR-4.4 |
| 管理员 | `/api/admin` | 用户/角色/分派规则 | NFR-3 |
| WebSocket | `/ws/chat/{session_id}` | 流式推送 AI 回答 | UX |

**Endpoint 总数：约 50 个 HTTP + 1 个 WebSocket。**

---

## 2. 完整 API 清单

### 2.1 认证域 `/api/auth`

| Method | Path | 说明 | 角色 |
|--------|------|------|------|
| POST | `/register` | 注册（默认 customer 角色） | 公开 |
| POST | `/login` | 登录返回 JWT | 公开 |
| POST | `/refresh` | 刷新 access token | 已登录 |
| POST | `/logout` | 注销（可选 token 黑名单） | 已登录 |
| GET | `/me` | 当前用户信息 | 已登录 |
| PATCH | `/me` | 修改个人信息 | 已登录 |

### 2.2 聊天域 `/api/chat`

| Method | Path | 说明 | 角色 |
|--------|------|------|------|
| POST | `/sessions` | 创建会话 | customer+ |
| GET | `/sessions` | 我的会话列表 | customer+ |
| GET | `/sessions/{id}` | 会话详情（含历史） | customer+ |
| DELETE | `/sessions/{id}` | 删除会话 | customer+ |
| POST | `/sessions/{id}/messages` | **核心入口**：发消息，返回 AI 答/工单 | customer+ |
| WS | `/ws/chat/{session_id}` | 流式推送（打字机效果） | customer+ |

**`POST /sessions/{id}/messages` 返回结构**：
```json
{
  "code": 0,
  "data": {
    "user_message_id": 123,
    "ai_response": {
      "content": "很抱歉给您带来不便...",
      "citations": [
        {"doc_title": "售后政策.md", "section": "§3.2", "page": 4, "chunk_id": "..."}
      ],
      "confidence": 0.82
    },
    "action": "auto_replied",       // auto_replied | ticket_created
    "ticket_id": null               // action=ticket_created 时有值
  }
}
```

### 2.3 工单域 `/api/tickets`

| Method | Path | 说明 | 角色 |
|--------|------|------|------|
| GET | `/` | 工单列表（分页/筛选/搜索） | agent+ |
| GET | `/{id}` | 工单详情（含对话快照 + AI 草稿） | agent+ |
| POST | `/` | 手动建工单（备用） | agent+ |
| PATCH | `/{id}/assign` | 分派 | supervisor+ |
| PATCH | `/{id}/status` | 状态流转（合法性校验） | agent+ |
| POST | `/{id}/reply` | 客服回复（采纳/修改/驳回） | agent+ |
| POST | `/{id}/ai-draft/regenerate` | 重新生成 AI 草稿 | agent+ |
| POST | `/{id}/close` | 关闭工单 | agent+ |
| GET | `/{id}/messages` | 消息流 | agent+ |
| POST | `/{id}/feedback` | NPS 满意度回访 | system |

**`POST /tickets/{id}/reply` 请求体**：
```json
{
  "action": "accept",            // accept | modify | reject
  "content": "编辑后的回复内容",  // modify 时必填
  "send_to_customer": true       // 是否立即发送给客户
}
```

### 2.4 知识库域 `/api/knowledge`

| Method | Path | 说明 | 角色 |
|--------|------|------|------|
| GET | `/docs` | 文档列表（分类/状态筛选） | agent+ |
| POST | `/docs/upload` | 上传文件（multipart） | supervisor+ |
| POST | `/docs/url` | 从 URL 导入 | supervisor+ |
| GET | `/docs/{id}` | 文档详情 | agent+ |
| DELETE | `/docs/{id}` | 软删除（下架） | supervisor+ |
| POST | `/docs/{id}/reindex` | 重新索引 | supervisor+ |
| GET | `/categories` | 分类树 | agent+ |
| POST | `/categories` | 新建分类 | supervisor+ |
| PATCH | `/categories/{id}` | 修改 | supervisor+ |
| DELETE | `/categories/{id}` | 删除 | supervisor+ |
| GET | `/docs/{id}/chunks` | 查看某文档所有块（调试用） | supervisor+ |
| GET | `/chunks/{id}` | 单块内容 | supervisor+ |

### 2.5 知识盲区 `/api/knowledge/gaps`

| Method | Path | 说明 | 角色 |
|--------|------|------|------|
| GET | `/` | Top N 高频转人工问题 | supervisor+ |
| GET | `/clusters` | 聚类后盲区清单 | supervisor+ |
| GET | `/export` | 导出为 Excel/JSON | supervisor+ |

### 2.6 指标看板 `/api/metrics`

| Method | Path | 说明 | 角色 |
|--------|------|------|------|
| GET | `/dashboard` | 一站式：5 指标 + 趋势 | supervisor+ |
| GET | `/auto-resolution-rate` | 自动解决率 | supervisor+ |
| GET | `/take-rate` | 采纳率 | supervisor+ |
| GET | `/handoff-rate` | 转人工率 | supervisor+ |
| GET | `/response-time` | P50/P95 响应时长 | supervisor+ |
| GET | `/satisfaction` | NPS 满意度 | supervisor+ |
| GET | `/timeseries` | 时序数据 | supervisor+ |

### 2.7 管理员 `/api/admin`

| Method | Path | 说明 | 角色 |
|--------|------|------|------|
| GET | `/users` | 用户列表 | admin |
| POST | `/users` | 新建用户 | admin |
| PATCH | `/users/{id}` | 修改用户 | admin |
| DELETE | `/users/{id}` | 删除 | admin |
| GET | `/roles` | 角色列表 | admin |
| POST | `/users/{id}/roles` | 分配角色 | admin |
| GET | `/groups` | 客服组列表 | admin |
| POST | `/groups` | 新建客服组 | admin |
| PATCH | `/groups/{id}` | 修改 | admin |
| GET | `/assignment-rules` | 分派规则 | admin |
| POST | `/assignment-rules` | 新建规则 | admin |

---

## 3. 框架层次（4 层架构）

```
┌──────────────────────────────────────────────────────────────┐
│  ① API Layer (FastAPI Router)                                │
│     /api/auth, /api/chat, /api/tickets, /api/knowledge ...   │
│     职责：参数解析、权限校验、调 Service、序列化响应           │
└────────────────────────┬─────────────────────────────────────┘
                         │ 注入
┌────────────────────────▼─────────────────────────────────────┐
│  ② Service Layer (业务服务)                                   │
│     ChatService / TicketService / KnowledgeService           │
│     职责：业务规则、状态机、事务边界、跨域编排                 │
└────────────────────────┬─────────────────────────────────────┘
                         │ 调用
┌────────────────────────▼─────────────────────────────────────┐
│  ③ Core Layer (核心能力)                                      │
│     LLM Factory / RAG / Agent (LangGraph) / Writeback       │
│     职责：AI 推理、检索、工作流编排、纯技术能力                 │
└────────────────────────┬─────────────────────────────────────┘
                         │ 使用
┌────────────────────────▼─────────────────────────────────────┐
│  ④ Infrastructure Layer (基础设施)                             │
│     DB (SQLAlchemy) / Vector (Chroma) / Cache (Redis)        │
│     职责：数据持久化、外部服务、文件存储                       │
└──────────────────────────────────────────────────────────────┘
```

**依赖纪律（铁律）**：只能向下依赖，不能反向。

- ❌ `api/chat.py` 不能直接调 `chroma_client`
- ❌ `core/rag/retriever.py` 不能直接读 `request` 对象
- ❌ `core/agent/graph.py` 不感知"工单"概念

---

## 4. 模块依赖图

```
api/
  ├─ chat.py      ──► services/chat.py
  ├─ tickets.py   ──► services/ticket.py  ──► services/knowledge.py（写回）
  ├─ knowledge.py ──► services/knowledge.py
  └─ admin.py     ──► services/admin.py

services/
  ├─ chat.py      ──► core/agent/graph.py  ──► core/rag/retriever.py
  │                └─► core/llm/factory.py
  ├─ ticket.py    ──► core/llm/factory.py（意图分类）
  └─ knowledge.py ──► core/rag/{parser, chunker, embedder, vector_store}

core/
  ├─ llm/factory.py     ← 统一 LLM 入口，带 fallback/retry
  ├─ rag/               ← 检索能力（5 个独立小模块）
  │   ├─ parser.py
  │   ├─ chunker.py
  │   ├─ embedder.py
  │   ├─ vector_store.py
  │   ├─ bm25.py
  │   ├─ reranker.py
  │   └─ retriever.py
  ├─ agent/             ← LangGraph 状态图
  │   ├─ state.py
  │   ├─ nodes/{retrieve, classify, generate, confidence, writeback}.py
  │   └─ graph.py
  └─ knowledge/writeback.py

infrastructure/
  ├─ db/                (SQLAlchemy async session)
  ├─ vector/            (Chroma PersistentClient)
  ├─ cache/             (Redis async client)
  └─ storage/           (本地文件系统 → MinIO）
```

---

## 5. 关键库与版本

| 层次 | 库 | 版本 | 用途 |
|------|----|----|------|
| Web | FastAPI | 0.115+ | HTTP + WebSocket |
| ASGI | Uvicorn | 0.30+ | 生产服务器 |
| ORM | SQLAlchemy | 2.0+ (async) | 数据库 |
| 迁移 | Alembic | 1.13+ | schema 迁移 |
| 校验 | Pydantic | 2.x | 请求/响应 schema |
| 配置 | pydantic-settings | 2.x | .env 读取 |
| 认证 | fastapi-users | 12+ | JWT + 角色 |
| 密码 | passlib[bcrypt] | - | 密码哈希 |
| 限流 | slowapi | 0.1+ | 滑动窗口限流 |
| LLM | langchain-openai | 0.1+ | 统一 LLM 接口 |
| Agent | langgraph | 0.2+ | 状态图 |
| 向量库 | chromadb | 0.5+ | PersistentClient |
| 全文检索 | **MySQL FULLTEXT (ngram)** | - | BM25 替代 |
| 缓存 | redis-py | 5+ | async client |
| 解析 | unstructured | 0.15+ | PDF/Word/MD |
| 分块 | langchain-text-splitters | 0.2+ | Markdown 切块 |
| 日志 | loguru | 0.7+ | 结构化日志 |
| 测试 | pytest + pytest-asyncio + httpx | - | 异步测试 |
| 调度 | apscheduler | 3.x | 定时任务 |
| 依赖 | uv | - | 包管理（比 pip 快 10x） |

---

## 6. 认证 & 权限模型

### 6.1 四类角色

| 角色 | 权限 |
|------|------|
| **customer** | 自己的会话、自己的工单；不能看知识库 |
| **agent** | 看/处理分配给自己的工单；知识库只读 |
| **supervisor** | 所有工单、看板、知识库增删改 |
| **admin** | 用户/角色/分派规则 |

### 6.2 实现

- `fastapi-users` 处理 JWT 签发/校验
- 自定义装饰器：`@requires_role("agent", "supervisor")`
- 资源级权限：工单详情检查 `ticket.assignee_id == current_user.id or is_supervisor`

### 6.3 多租户（M5 可选）

需求文档 NFR-5 提到，本期先单租户跑通；后期扩展点：所有表加 `tenant_id`，中间件注入到查询。

---

## 7. 错误处理 & 响应约定

### 7.1 统一响应格式

```json
{
  "code": 0,
  "message": "ok",
  "data": { ... }
}
```

### 7.2 错误码体系

| 区间 | 含义 | HTTP |
|------|------|------|
| 0 | 成功 | 200 |
| 1xxx | 参数错误 | 400 |
| 2xxx | 认证/权限 | 401/403 |
| 3xxx | 资源不存在 | 404 |
| 4xxx | 业务规则违反 | 409 |
| 5xxx | 第三方服务 | 502/503 |
| 9xxx | 未预期错误 | 500 |

### 7.3 全局异常处理

```python
# app/core/errors.py
class BusinessError(Exception):
    def __init__(self, code: int, message: str, http_status: int = 400):
        self.code = code
        self.message = message
        self.http_status = http_status

# app/main.py
@app.exception_handler(BusinessError)
async def business_error_handler(request, exc: BusinessError):
    return JSONResponse(
        status_code=exc.http_status,
        content={"code": exc.code, "message": exc.message, "data": None}
    )
```

---

## 8. 中间件链（请求生命周期）

```
请求进入
  ↓
① CORS 允许前端跨域
  ↓
② 请求日志（method, path, user_id, latency）
  ↓
③ 限流（slowapi，按 IP/user_id）
  ↓
④ 认证（Depends(get_current_user)）
  ↓
⑤ 权限校验（Depends(requires_role(...))）
  ↓
⑥ 业务 endpoint（Pydantic 校验 → Service → 响应）
  ↓
⑦ 异常处理（统一包装）
  ↓
结束（无论成败都打日志）
```

### MySQL vs PostgreSQL 差异备忘

本项目从 PostgreSQL 切换到 MySQL 8.0（用户决定 2026-08-04），关键差异：

| 维度 | PostgreSQL | MySQL 8 |
|------|------------|---------|
| 异步驱动 | asyncpg | **aiomysql** |
| 全文检索 | tsvector + GIN | **FULLTEXT + ngram** |
| JSONB | JSONB（强） | JSON（够用，函数稍弱） |
| 字符集 | UTF-8 默认 | **必须显式 utf8mb4**（支持 emoji） |
| 布尔 | BOOLEAN | TINYINT(1) |
| 自增 | SERIAL/BIGSERIAL | **BIGINT AUTO_INCREMENT** |
| 枚举 | ENUM 类型 | VARCHAR + CHECK 或 ENUM |
| 迁移工具 | Alembic | **Alembic**（同） |

**注意**：MySQL 字符集必须 `utf8mb4_unicode_ci` 否则 emoji 和部分中文乱码。

---

## 9. 异步任务（APScheduler + Outbox）

### 9.1 定时任务

```python
# app/workers/scheduler.py
@scheduler.scheduled_job("cron", hour=2)
async def reindex_knowledge(): ...

@scheduler.scheduled_job("interval", minutes=5)
async def process_outbox(): ...
```

### 9.2 Outbox 事件表

```sql
CREATE TABLE outbox (
    id BIGSERIAL PRIMARY KEY,
    event_type VARCHAR(50),          -- ticket.created, ticket.closed ...
    payload JSONB,
    status VARCHAR(20) DEFAULT 'pending',
    attempts INT DEFAULT 0,
    created_at TIMESTAMP,
    processed_at TIMESTAMP
);
```

### 9.3 事件生产

```python
async def create_ticket(self, ...):
    ticket = await self.db.execute(insert(Ticket).values(...))
    # 同事务写 outbox
    await self.db.execute(insert(Outbox).values(
        event_type="ticket.created",
        payload={"ticket_id": ticket.id, "question": question}
    ))
    await self.db.commit()
    # worker 消费 → 触发 AI 分类 / 草稿生成
```

---

## 10. WebSocket 流式推送（M3+ 体验升级）

### 10.1 协议

```
客户端 → 服务端: WS /ws/chat/{session_id} + JWT
服务端 → 客户端:
  {"type": "start"}
  {"type": "token", "content": "很"}
  {"type": "token", "content": "抱歉"}
  ...
  {"type": "citation", "source": "...", "page": 3}
  {"type": "confidence", "value": 0.82}
  {"type": "ticket_created", "ticket_id": "..."}
  {"type": "done"}
```

### 10.2 实现

- FastAPI WebSocket + asyncio.Queue
- LangGraph 节点用 `astream` 逐 token 输出
- M2 先用 HTTP 一次性返回，M3 升级

### 10.3 工单状态实时推送（客服工作台）

**决策（2026-08-04）**：M3 阶段实现。工单状态变更时通过 outbox 事件触发 WebSocket 推送。

**工作流**：
```
工单状态变更（API 层）
  ↓
同事务写 outbox 表 {event_type: "ticket.status_changed", payload: {...}}
  ↓
worker 消费（5 秒轮询）
  ↓
查询该工单的订阅者（assignee + supervisor）
  ↓
通过 WebSocket 推送 {"type": "ticket_updated", "ticket_id": ..., "status": ...}
```

**为什么用 outbox + worker 而不是直接推送**：
- 状态变更可能在 API 事务里，WS 推送不能阻塞事务
- outbox 保证"事件不丢"（即使 worker 挂了，重启后会重发）
- 解耦 API 层和推送层，方便后续加多渠道（邮件/IM）

---

## 11. 配置管理

### 11.1 `.env` 结构

```bash
# 服务
APP_ENV=development
APP_PORT=8000
APP_SECRET_KEY=...        # JWT 签名

# 数据库
DATABASE_URL=mysql+aiomysql://user:pass@mysql:3306/cs

# Redis
REDIS_URL=redis://redis:6379/0

# LLM（OpenAI 兼容，分类用便宜模型 + 回答用强模型）
LLM_BASE_URL=https://bbgate.bytecp.com/v1
LLM_API_KEY=...                    # 用途：LLM 推理（意图分类/回答生成）
LLM_PRIMARY_MODEL=deepseek-chat
LLM_FALLBACK_MODELS=qwen-plus,gpt-4o-mini

# Embedding（独立供应商）
EMBEDDING_BASE_URL=...
EMBEDDING_API_KEY=...              # 用途：Embedding（bge-m3）
EMBEDDING_MODEL=bge-m3

# Rerank（独立供应商）
RERANK_BASE_URL=...
RERANK_API_KEY=...                 # 用途：Rerank（bge-reranker-v2-m3）
RERANK_MODEL=bge-reranker-v2-m3

# LangSmith（告警/调试用，不上用户行为跟踪）
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=...
LANGCHAIN_PROJECT=cs-system        # 项目名，用于 LangSmith 控制台分组

# 向量库
CHROMA_PERSIST_DIR=./data/chroma

# 业务阈值
CONFIDENCE_THRESHOLD=0.75
WRITEBACK_SIMILARITY_THRESHOLD=0.9
ESCALATION_TIMEOUT_MINUTES=30
```

### 11.2 加载

```python
# app/config.py
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_env: str = "development"
    database_url: str
    llm_api_key: str
    # ... 其他字段
```

---

## 12. 部署形态（M5 目标）

```
┌─────────────────────────────────────────┐
│  Caddy (HTTPS + 反代)                   │
└────────┬────────────────────────────────┘
         │
    ┌────┴────┐
    │         │
┌───▼──┐  ┌──▼────┐
│ API  │  │ 前端  │
│      │  │ (静态)│
└──┬───┘  └───────┘
   │
   ├──► PostgreSQL
   ├──► Redis
   └──► Chroma (PersistentClient，文件存储)
```

**Docker Compose 一键起**：
- `api` 服务（uvicorn）
- `frontend` 服务（nginx 静态文件）
- `caddy` 服务（反代 + HTTPS）
- `postgres` 服务
- `redis` 服务
- Chroma 作为 Python 库，不起独立服务

---

*后端架构 v1.0 | 2026-08-04*
