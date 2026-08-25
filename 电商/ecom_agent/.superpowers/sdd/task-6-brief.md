# Task 6 Brief: 路由 + 图注册

> **项目位置**: `c:\Users\32584\Desktop\电商\ecom_agent`
> **分支**: `feat/m5-sync-agent` (BASE = d6e54db，Task 1-5 已完成)
> **语言**: 中文注释、中文 commit message

## 全局约束

- RouterAgent 新增 `sync` 意图，关键词「对账/同步/采集/销售额/ROAS/广告/跨境」
- sync 关键词判断放在 guide 前（避免"配送"误命中）
- graph_registry 注册 sync 节点 + conditional_edge + for 循环
- 中文注释、YAGNI
- Task 1-5 已完成，SyncAgent 在 `agents/同步Agent/sync_agent.py`

## 文件清单

- Modify: `ecom_agent/agents/路由Agent/intent_router.py`（加 sync 意图 + 关键词）
- Modify: `ecom_agent/core/graph_registry.py`（注册 sync 节点）
- Test: `ecom_agent/tests/test_graph_factory.py`（追加 sync 路由测试，如文件不存在则创建）

## 重要：先读现有文件

修改前必须先读：
1. `c:\Users\32584\Desktop\电商\ecom_agent\agents\路由Agent\intent_router.py` —— 看：
   - `INTENTS` 元组定义位置
   - system_prompt 里意图描述段（在 end 前加 sync 描述）
   - `_rule_based_route` 函数结构（在哪加 sync 关键词，要放在 guide 前）
2. `c:\Users\32584\Desktop\电商\ecom_agent\core\graph_registry.py` —— 看：
   - import 段（在哪加 SyncAgent import）
   - `route_by_intent` 的 valid 集合
   - `build_graph` 函数：节点注册 / conditional_edge / for 循环结构
3. `c:\Users\32584\Desktop\电商\ecom_agent\tests\test_graph_factory.py` —— 看现有测试结构（如果文件存在）

## 接口契约

- Produces: RouterAgent 识别 `sync` 意图，路由到 `sync` 节点
- Produces: graph_registry 注册 `sync` 节点

## Step 1: 修改 intent_router.py

读现有文件后：

1. `INTENTS` 元组追加 `sync`（在 `end` 前）
2. system_prompt 在 end 行前追加 sync 描述：
   ```
   - sync: 数据同步、对账、采集、销售额查询、ROAS、广告花费
   ```
3. `_rule_based_route` 追加 sync 关键词分支（**放在 guide 前**）：
   ```python
   if any(k in t for k in ("对账", "同步", "采集", "ROAS", "广告", "销售额", "跨境")):
       return "sync"
   ```

注意：实际代码结构按现有模式调整（比如关键词列表的格式、return 顺序），不要硬套 brief。

## Step 2: 修改 graph_registry.py

读现有文件后：

1. import 段追加：
   ```python
   from agents.同步Agent.sync_agent import SyncAgent
   ```
2. `route_by_intent` 的 valid 集合追加 `sync`：
   ```python
   valid = {..., "sync", ...}  # 在 end 前
   ```
3. `build_graph` 函数追加：
   ```python
   sync = SyncAgent(llm=llm, mcp=_dispatch)
   f.register_node("sync", sync.run)
   ```
4. conditional_edge 追加：
   ```python
   "sync": "sync",
   ```
5. for 循环追加 `sync`：
   ```python
   for node in (..., "sync", "end"):
   ```

注意：实际代码结构按现有模式调整（变量名、注册方式、edge 字典格式），不要硬套 brief。

## Step 3: 测试 + 跑通 + commit

读 `tests/test_graph_factory.py`（如存在），追加 sync 路由测试：

```python
async def test_router_routes_sync_intent():
    """sync 关键词应路由到 sync 节点"""
    from agents.路由Agent.intent_router import RouterAgent
    router = RouterAgent(llm=FakeLLM())
    state = {"messages":[{"role":"user","content":"跑一下昨天对账"}]}
    result = await router.run(state)
    assert result["routed_agent"] == "sync"
```

注意：`FakeLLM` 用 test_graph_factory.py 里已有的（如果存在），或按现有 FakeLLM 模式定义。`routed_agent` 字段名按现有测试约定。

如果 test_graph_factory.py 不存在，创建它（参考现有测试模式）。

Run: `pytest ecom_agent/tests/test_graph_factory.py -v`
Expected: 所有测试通过（含新追加的 sync 路由测试）

跑全量回归：`pytest ecom_agent/tests/ -q --tb=short --ignore=tests/test_mcp_client.py`
Expected: 所有测试通过（除预先存在的 flaky 测试）

Commit:
```bash
cd ecom_agent
git add agents/路由Agent/ core/graph_registry.py tests/test_graph_factory.py
git commit -m "feat(sync): Task6 register sync agent in router + graph"
```

## 报告要求

完成后写报告到 `.superpowers/sdd/task-6-report.md`，特别要写明：
1. 读现有文件发现的结构差异（INTENTS 元组格式、_rule_based_route 顺序、graph_registry 注册模式）
2. 实际修改的文件 + 改动行数
3. 测试命令 + 输出（新测试 + 回归测试）
4. commit hash
5. 自我审查发现
6. 状态

返回给我时只给：状态、commit hash、一行测试摘要、concerns（如有）。

## 特别注意

- **先读现有文件**：intent_router.py 和 graph_registry.py 的实际结构可能与 brief 描述不同，按实际模式追加
- **sync 关键词放在 guide 前**：避免"配送"误命中
- **不重写现有路由逻辑**：只追加 sync 分支
- **测试要全过 + 回归无破坏**
- **commit message**：`feat(sync): Task6 register sync agent in router + graph`

## 验证清单

- [ ] intent_router.py 加 sync 意图 + 关键词（放在 guide 前）
- [ ] graph_registry.py 注册 sync 节点 + edge + for 循环
- [ ] test_graph_factory.py 追加 sync 路由测试
- [ ] `pytest tests/test_graph_factory.py -v` 通过
- [ ] 全量回归 `pytest tests/ -q --ignore=tests/test_mcp_client.py` 无新增失败
- [ ] `git add` 用具体文件名
- [ ] commit message 是 `feat(sync): Task6 ...`
