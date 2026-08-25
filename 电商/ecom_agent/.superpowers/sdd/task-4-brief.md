# Task 4 Brief: n8n 采集工作流 JSON + mock API + callback 分支

> **项目位置**: `c:\Users\32584\Desktop\电商\ecom_agent`
> **分支**: `feat/m5-sync-agent` (BASE = ba777d5，Task 1/2/3 已完成)
> **语言**: 中文注释、中文 commit message

## 全局约束

- 沿用主项目 n8n 集成模式：n8n webhook 触发 + HTTP Request 回调 `/api/n8n/callback`
- n8n 工作流 JSON 结构参考已有的 `deploy/docker/n8n_import/aftersale_workflow.json`
- callback API 收到 `workflow_id=sync-collect` 时唤醒 HumanInLoop intervention
- mock 数据 HTTP 路由供 n8n HTTP Request 节点拉取（不调真实平台 API）
- 中文注释、YAGNI

## 文件清单

- Create: `ecom_agent/deploy/docker/n8n_import/sync_collect_workflow.json`
- Create: `ecom_agent/gateway/sync_mock_api.py`
- Modify: `ecom_agent/gateway/n8n_callback_api.py`（追加 sync 回调分支）
- Modify: `ecom_agent/server.py`（注册 sync_mock_api 路由）
- Test: `ecom_agent/tests/test_sync_callback.py`

## 重要：先读现有文件

修改 `gateway/n8n_callback_api.py` 和 `server.py` 前，必须先读这两个文件理解现有结构：
- `gateway/n8n_callback_api.py`：看 N8nCallback 模型定义 + callback 函数结构 + 现有的 workflow_id 分支处理（aftersale 等）
- `server.py`：看现有 router 注册方式（`app.include_router(...)` 的模式）

按现有模式追加，不要重写。

## 接口契约

- Produces: n8n 工作流 webhook `sync-collect`，回调 `/api/n8n/callback` 带 `workflow_id=sync-collect`
- Produces: callback 收到 sync 工作流时唤醒 HumanInLoop intervention（`default_hil.resume`）+ 把 result 写入 intervention context
- Produces: `GET /api/sync/mock/{platform}/{kind}` 路由返回 mock 数据

## Step 1: n8n 工作流 JSON (`sync_collect_workflow.json`)

```json
{
  "id": "sync-collect-wf-001",
  "name": "跨境数据采集",
  "nodes": [
    {
      "parameters": {"httpMethod":"POST","path":"sync-collect","responseMode":"lastNode","options":{}},
      "id":"wh-sync-001","name":"Webhook","type":"n8n-nodes-base.webhook","typeVersion":1.1,
      "position":[250,300],"webhookId":"sync-collect-wh"
    },
    {
      "parameters": {"method":"GET","url":"http://host.docker.internal:8000/api/sync/mock/amazon/orders","options":{}},
      "id":"http-amazon-001","name":"Amazon订单","type":"n8n-nodes-base.httpRequest","typeVersion":4.1,
      "position":[450,200]
    },
    {
      "parameters": {"method":"GET","url":"http://host.docker.internal:8000/api/sync/mock/tiktok/orders","options":{}},
      "id":"http-tiktok-001","name":"TikTok订单","type":"n8n-nodes-base.httpRequest","typeVersion":4.1,
      "position":[450,300]
    },
    {
      "parameters": {"method":"GET","url":"http://host.docker.internal:8000/api/sync/mock/google_ads/spends","options":{}},
      "id":"http-ads-001","name":"GoogleAds","type":"n8n-nodes-base.httpRequest","typeVersion":4.1,
      "position":[450,400]
    },
    {
      "parameters": {"method":"GET","url":"http://host.docker.internal:8000/api/sync/mock/erp/payments","options":{}},
      "id":"http-erp-001","name":"ERP支付","type":"n8n-nodes-base.httpRequest","typeVersion":4.1,
      "position":[450,500]
    },
    {
      "parameters": {"jsCode":"const items = $input.all();\nconst orders = [];\nconst payments = [];\nconst ad_spends = [];\nitems.forEach(i => {\n  const json = i.json;\n  if (json.orders) orders.push(...json.orders);\n  if (json.payments) payments.push(...json.payments);\n  if (json.spends) ad_spends.push(...json.spends);\n});\nconst callback_body = {\n  workflow_id: 'sync-collect',\n  thread_id: $json.thread_id || '',\n  intervention_id: $json.intervention_id || '',\n  status: 'approved',\n  result: { orders, payments, ad_spends }\n};\nreturn [{json: callback_body}];"},
      "id":"code-merge-001","name":"合并清洗","type":"n8n-nodes-base.code","typeVersion":2,
      "position":[700,350]
    },
    {
      "parameters": {"method":"POST","url":"http://host.docker.internal:8000/api/n8n/callback","sendBody":true,"bodyType":"json","jsonBody":"={{$json}}","options":{}},
      "id":"http-callback-001","name":"回调Agent","type":"n8n-nodes-base.httpRequest","typeVersion":4.1,
      "position":[950,350]
    }
  ],
  "connections": {
    "Webhook": {"main": [[
      {"node":"Amazon订单","type":"main","index":0},
      {"node":"TikTok订单","type":"main","index":0},
      {"node":"GoogleAds","type":"main","index":0},
      {"node":"ERP支付","type":"main","index":0}
    ]]},
    "Amazon订单": {"main": [[{"node":"合并清洗","type":"main","index":0}]]},
    "TikTok订单": {"main": [[{"node":"合并清洗","type":"main","index":0}]]},
    "GoogleAds": {"main": [[{"node":"合并清洗","type":"main","index":0}]]},
    "ERP支付": {"main": [[{"node":"合并清洗","type":"main","index":0}]]},
    "合并清洗": {"main": [[{"node":"回调Agent","type":"main","index":0}]]}
  },
  "active": true,
  "settings": {}
}
```

## Step 2: mock 数据 HTTP 路由 (`gateway/sync_mock_api.py`)

```python
"""供 n8n HTTP Request 节点拉取 mock 数据的路由"""
from __future__ import annotations
from datetime import date, timedelta
from fastapi import APIRouter
from core.sync_data.loader import MockDataLoader

router = APIRouter(prefix="/api/sync/mock", tags=["sync-mock"])


@router.get("/{platform}/{kind}")
async def get_mock_data(platform: str, kind: str, day: str | None = None):
    """路径示例：
        /api/sync/mock/amazon/orders?day=2026-07-15
        /api/sync/mock/google_ads/spends
    """
    if day:
        d = date.fromisoformat(day)
    else:
        d = date.today() - timedelta(days=1)
    loader = MockDataLoader()
    if kind == "orders":
        return {"orders": loader.load_orders(d, platform=platform)}
    elif kind == "payments":
        return {"payments": loader.load_payments(d, platform=platform)}
    elif kind == "spends":
        return {"spends": loader.load_ad_spends(d, platform=platform)}
    return {"error": f"unknown kind: {kind}"}
```

## Step 3: 修改 server.py 注册路由

读 `server.py` 后，在现有 router 注册段追加（按现有 `app.include_router(...)` 模式）：

```python
from gateway.sync_mock_api import router as sync_mock_router
app.include_router(sync_mock_router)
```

注意：import 位置和 include_router 调用位置要跟现有 router 注册一致（如果现有的是在函数里注册，就在函数里加；如果是在模块级，就在模块级加）。

## Step 4: 修改 callback API 加 sync 分支

读 `gateway/n8n_callback_api.py` 后，在 callback 函数**末尾**（其他 workflow_id 分支处理后）追加：

```python
    # M5 sync 工作流回调：唤醒 intervention
    if payload.workflow_id == "sync-collect" and payload.intervention_id:
        from core.human_in_loop import default_hil
        default_hil.resume(
            payload.intervention_id,
            approved=payload.status == "approved",
            comment="sync_callback",
        )
        req = default_hil.get(payload.intervention_id)
        if req and payload.result:
            req.context["sync_result"] = payload.result
        logger.info(f"sync_callback intervention_id={payload.intervention_id} 唤醒")
        return {"status": "ok", "woken": payload.intervention_id}
```

关键：
- `payload.workflow_id` 字段名要跟现有 N8nCallback 模型一致（读文件确认）
- `payload.intervention_id` 同上
- `payload.status` 同上
- `payload.result` 同上（可能字段名是 `result` 或 `data` 或 `payload`，按现有模型）
- `default_hil.resume` 和 `default_hil.get` 调用方式要跟现有 human_in_loop 一致
- `logger` 用文件里已有的 logger（不要新建）
- 如果字段名跟 brief 不一致，按现有模型字段名调整，不要硬套 brief

## Step 5: 测试 + 跑通 + commit

`tests/test_sync_callback.py`:
```python
import pytest
from gateway.n8n_callback_api import N8nCallback
from core.human_in_loop import HumanInLoop


@pytest.mark.asyncio
async def test_sync_callback_wakes_intervention():
    hil = HumanInLoop()
    intervention = hil.pause("test_session", "sync 测试", context={"foo":"bar"})
    # 模拟 n8n 回调唤醒
    hil.resume(intervention.id, approved=True, comment="test")
    req = hil.get(intervention.id)
    assert req.status == "approved"
    # 模拟把 result 写入 context
    payload = N8nCallback(
        workflow_id="sync-collect",
        intervention_id=intervention.id,
        status="approved",
        result={"orders":[{"a":1}], "payments":[], "ad_spends":[]},
    )
    req.context["sync_result"] = payload.result
    assert req.context["sync_result"]["orders"][0]["a"] == 1
```

注意：测试里 `N8nCallback` 的字段名要跟实际模型一致。如果实际模型字段名跟 brief 不同（比如 `result` 实际叫 `data`），按实际模型调整测试。

Run: `pytest ecom_agent/tests/test_sync_callback.py -v`
Expected: 测试通过

Commit:
```bash
cd ecom_agent
git add deploy/docker/n8n_import/sync_collect_workflow.json gateway/ server.py tests/test_sync_callback.py
git commit -m "feat(sync): Task4 add n8n collect workflow + callback branch"
```

## 报告要求

完成后写报告到 `.superpowers/sdd/task-4-report.md`，包含：
1. 实际创建/修改的文件列表
2. 读现有文件发现的字段名差异（如有）
3. 测试命令 + 输出
4. commit hash
5. 自我审查发现（如有）
6. 状态（DONE / DONE_WITH_CONCERNS / NEEDS_CONTEXT / BLOCKED）

返回给我时只给：状态、commit hash、一行测试摘要、concerns（如有）。

## 验证清单

- [ ] sync_collect_workflow.json 创建
- [ ] gateway/sync_mock_api.py 创建
- [ ] n8n_callback_api.py 追加 sync 分支（字段名与现有模型一致）
- [ ] server.py 注册 sync_mock_router（按现有模式）
- [ ] test_sync_callback.py 创建且测试通过
- [ ] `git add` 用具体文件名
- [ ] commit message 是 `feat(sync): Task4 ...`

## 特别注意

- **先读现有文件再改**：`n8n_callback_api.py` 和 `server.py` 必须先 Read，理解现有结构后按现有模式追加
- **字段名一致性**：N8nCallback 模型的字段名可能跟 brief 不同，按实际模型调整
- **不要重写现有 callback 逻辑**：只追加 sync 分支，不动其他 workflow_id 处理
- **不要改 HumanInLoop 类**：用现有的 `default_hil.pause/resume/get`
