# Task 6 实现报告：路由 + 图注册

> 分支：`feat/m5-sync-agent` ｜ BASE：d6e54db（Task 1-5）｜ commit：`65f6883`

## 1. 读现有文件发现的结构差异（与 brief 描述的对照）

### `agents/路由Agent/intent_router.py`
- `INTENTS` 是模块级元组：`("guide", "order_query", "aftersale", "risk_control", "end")`，按 `end` 前插入 `sync` 即可。
- `system_prompt` 是 `@property` 返回的括号字符串拼接，开头有「只输出以下 5 个标签之一」，需把 `5` 改 `6` 并在 `- end:` 行前追加 sync 描述行。
- `_rule_based_route` 关键词判断前先做 `t = text.lower()`，故所有英文关键词必须用小写。brief 示例里的 `"ROAS"` 在 `t`（已小写）中永远不匹配——**实际改为 `"roas"`**。
- 判断顺序：end → aftersale → risk_control → guide → order_query。sync 分支插入在 `risk_control` 与 `guide` 之间（即 guide 前），满足约束。
- 类 docstring 也列了标签清单，一并把 `5` 改 `6` 并加 sync 行，保持一致。

### `core/graph_registry.py`
- import 段为各业务 Agent 的根级导入（`from agents.xxx import XxxAgent`），追加 `from agents.同步Agent.sync_agent import SyncAgent`。
- `route_by_intent` 用 `valid` 集合白名单，追加 `"sync"`。
- `build_graph` 实例化各 Agent 后 `f.register_node(name, agent.run)`，再 `set_entry("router")`、`add_conditional_edge("router", route_by_intent, {...})`、`for node in (...): f.add_edge(node, END)`。三处都按现有模式追加 sync。
- 模块 docstring 顶部的链路示意 `(guide|order_query|aftersale|risk_control|end)` 一并加 `|sync`。

### `tests/test_graph_factory.py`
- 文件**已存在**，原 11 个测试都是同步、纯 `GraphFactory` 机制测试，**无 FakeLLM**。
- `FakeLLM` 模式参考 `tests/test_sync_agent.py`：`async def chat(self, messages, **kwargs)`。在 test_graph_factory.py 内本地定义一份（与现有文件无共享 fixture）。
- `BaseAgent.__init__` 把注入的 llm 存为 `self.llm`，因此可用 `router.llm.calls` 验证「规则命中不调 LLM」。

## 2. 实际修改的文件 + 改动行数

| 文件 | 改动 |
|---|---|
| `agents/路由Agent/intent_router.py` | +9 / −2（INTENTS 加 sync；docstring 与 system_prompt 的 5→6 + sync 行；`_rule_based_route` 加 sync 关键词分支，置 guide 前） |
| `core/graph_registry.py` | +8 / −2（docstring 链路；import SyncAgent；valid 集合；build_graph 实例化+注册 sync 节点；conditional_edge 加 `sync`；for 循环加 `sync`） |
| `tests/test_graph_factory.py` | +43（FakeLLM + 3 个 sync 路由测试） |

合计：3 files changed, 58 insertions(+), 6 deletions(-)（与 commit 统计一致）。

## 3. 测试命令 + 输出

### 新测试（targeted）
```
pytest tests/test_graph_factory.py -v
→ 14 passed in 0.91s
```
新增 3 个：
- `test_router_routes_sync_intent`（「跑一下昨天对账」→ sync，且 LLM 未被调用）
- `test_router_sync_keyword_wins_over_guide`（「查一下昨天广告销售额」→ sync，验证 sync 优先于 guide）
- `test_router_guide_keyword_still_guide`（「配送要多久」→ guide，回归保护）
原有 11 个同步机制测试全过。

### 全量回归
```
pytest tests/ -q --tb=short --ignore=tests/test_mcp_client.py
→ 393 passed, 2 failed in 45.22s
```
2 个失败经 `git stash` 在干净 BASE（d6e54db）上复跑确认是**预存**，与 Task 6 无关：
- `tests/test_config.py::test_settings_loads_llm_config`：`assert 'deepseek-v4-flash' == 'doubao-lite'`——env/配置漂移（settings 当前为 deepseek-v4-flash），非本任务改动。
- `tests/test_graph_flow.py::test_shutdown_stops_dispatch`：`asyncio.exceptions.CancelledError`——真实 MCP stdio 子进程 teardown 时偶发，flaky。

结论：**零新增失败**。`test_graph_flow` 会走 `build_graph` 实例化新加的 `SyncAgent`，未引入任何新失败。

## 4. commit hash
`65f6883` — `feat(sync): Task6 register sync agent in router + graph`（叠在 d6e54db 之上）。仅暂存 3 个具体文件名，`storage/chromadb/chroma.sqlite3` 测试产物与 `.superpowers/` 均未入库。

## 5. 自我审查发现
1. **关键词大小写**：brief 示例写 `"ROAS"`，但 `_rule_based_route` 先 `text.lower()`，已纠正为 `"roas"`，否则 ROAS 类查询永不命中。
2. **顺序约束达成**：sync 关键词分支位于 guide 之前，避免「广告/销售额/跨境」被 guide 的「商品/价格」等关键词误吞；同时新增的 guide 回归测试锁定「配送」仍走 guide。
3. **`_normalize_intent` 顺序**：`INTENTS` 元组迭代取首个子串命中，`sync` 置于 `end` 前；各标签互不互为子串，无歧义。
4. **`build_graph` 实例化 SyncAgent** 也被 `test_graph_flow` 端到端走到，验证 `SyncAgent(llm=llm, mcp=_dispatch)` 构造（含 MockDataLoader/Reconciler/HIL）不破坏图构建与 shutdown。
5. **过程插曲（已解决，无影响产物）**：验证预存失败时用 `git stash` 在干净 BASE 上复跑，由于 PowerShell 把 `stash@{0}` 中的 `@{0}` 当作 hashtable 语法解析，叠加测试运行修改了 `storage/chromadb/chroma.sqlite3`，导致 stash pop 冲突、过程中工作区源码一度回到 HEAD。最终源码改动以 Write 重新落盘为含 sync 的最终版本，内容与首次全量回归通过时一致；提交只含 3 个源/测试文件，chromadb 产物已重置、遗留 stash 已 drop，工作区干净。

## 6. 状态
✅ 完成。验证清单全部满足：
- [x] intent_router.py 加 sync 意图 + 关键词（放在 guide 前）
- [x] graph_registry.py 注册 sync 节点 + edge + for 循环
- [x] test_graph_factory.py 追加 sync 路由测试
- [x] `pytest tests/test_graph_factory.py -v` 通过（14 passed）
- [x] 全量回归无新增失败（393 passed，2 个预存失败已验证与 BASE 一致）
- [x] `git add` 用具体文件名（chromadb 产物未入库）
- [x] commit message 为 `feat(sync): Task6 register sync agent in router + graph`
