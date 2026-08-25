# Task 6 Review

> 审查对象：`feat(sync): Task6 register sync agent in router + graph`（commit `65f6883`，BASE `d6e54db`）
> 审查方法：读 brief / report / diff / 源码磁盘文件 + 跑 targeted 测试 + 跑全量回归 + 在 BASE 上复跑 2 个失败用例验证预存

## Spec Compliance: ✅ PASS

| 审查项 | 结果 | 证据 |
|---|---|---|
| 3 文件修改 | ✅ | intent_router.py / graph_registry.py / test_graph_factory.py，无额外文件 |
| INTENTS 加 sync（end 前） | ✅ | `INTENTS = ("guide", "order_query", "aftersale", "risk_control", "sync", "end")` |
| system_prompt 加 sync 描述 | ✅ | `- sync: 跨境数据同步、对账、采集、销售额查询、ROAS、广告花费`，置 `- end:` 前；5→6 |
| _rule_based_route 加 sync 关键词（guide 前） | ✅ | sync 分支（L81-82）在 guide 分支（L84-85）前 |
| graph_registry import SyncAgent | ✅ | `from agents.同步Agent.sync_agent import SyncAgent`（L22） |
| valid 集合加 sync | ✅ | `valid = {"guide", "order_query", "aftersale", "risk_control", "sync", "end"}`（L37） |
| build_graph 实例化+注册 sync 节点 | ✅ | `sync = SyncAgent(llm=llm, mcp=_dispatch)` + `f.register_node("sync", sync.run)` |
| conditional_edge 加 sync | ✅ | `"sync": "sync"`（L94） |
| for 循环加 sync | ✅ | `for node in ("guide", "order_query", "aftersale", "risk_control", "sync", "end")`（L98） |
| test_graph_factory.py 追加 sync 路由测试 | ✅ | 3 个新测试：sync 命中 / sync 优先于 guide / 配送仍归 guide |
| commit message | ✅ | `feat(sync): Task6 register sync agent in router + graph` |
| 新测试通过 | ✅ | `14 passed in 0.63s`（11 原有 + 3 新增） |
| 回归无新增失败 | ✅ | `2 failed, 393 passed`；2 个失败在 BASE d6e54db 上同样复现，确认为预存 |

### 预存失败验证（BASE d6e54db 复跑）

将 3 个源文件 checkout 到 BASE 版本后，单独跑 2 个失败用例：

```
FAILED tests/test_config.py::test_settings_loads_llm_config - assert 'deepseek-v4-flash' == 'doubao-lite'
FAILED tests/test_graph_flow.py::test_shutdown_stops_dispatch - asyncio.exceptions.CancelledError
2 failed in 21.05s
```

两个失败在 Task 6 改动前即存在，与 Task 6 无关：
- `test_config`：env/配置漂移（当前 settings 为 deepseek-v4-flash，测试期望 doubao-lite），Task 6 未触碰 config 文件。
- `test_graph_flow::test_shutdown_stops_dispatch`：MCP stdio 子进程 teardown 时偶发 CancelledError，flaky。该测试会走 `build_graph` 实例化新加的 SyncAgent，但在 BASE 上未加 SyncAgent 也同样失败，证明失败源于 MCP teardown 逻辑而非 sync 注册。

## Code Quality: APPROVED

### Strengths

1. **关键词大小写纠正**：brief 示例写 `"ROAS"`，但 `_rule_based_route` 先做 `t = text.lower()`，implementer 正确改为 `"roas"`，否则 ROAS 类查询永不命中。这是关键的正确性修复。
2. **顺序约束达成**：sync 关键词分支位于 guide 之前（L81-82 vs L84-85），避免「广告/销售额/跨境」被 guide 的「商品/价格」误吞；同时「配送」不在 sync 关键词中，仍正确走 guide。
3. **回归保护测试**：`test_router_guide_keyword_still_guide`（「配送要多久」→ guide）锁定了 sync 不误吞 guide 的边界。
4. **规则命中不调 LLM**：`test_router_routes_sync_intent` 断言 `router.llm.calls == []`，验证规则优先于 LLM 的成本优化路径。
5. **按现有模式追加**：graph_registry 的 import / 实例化 / register_node / conditional_edge / for 循环均严格按现有 4 个 Agent 的模式追加，无重写。
6. **docstring 一致性**：类 docstring、system_prompt、模块 docstring 链路示意均同步更新（5→6、加 sync 行/`|sync`）。
7. **chromadb 产物未入库**：commit 只含 3 个源/测试文件，`storage/chromadb/chroma.sqlite3` 测试产物与 `.superpowers/` 均未入库。
8. **FakeLLM 设计合理**：`async def chat(messages, **kwargs)` 接口匹配 BaseAgent 调用方式；`responses` 列表支持预设回复；`calls` 记录调用用于断言。

### Minor（非阻塞）

1. **import 位置**：`from agents.路由Agent.intent_router import RouterAgent` 位于文件中部（L141），而非顶部。但在 `# ===== sync 路由测试 =====` 分隔注释后，语义清晰，且避免影响上方 11 个纯 GraphFactory 机制测试的导入。可接受。
2. **`test_router_guide_keyword_still_guide` 的 FakeLLM 参数**：该测试传了 `FakeLLM(responses=["guide"])`，但「配送」命中 guide 规则后直接返回，LLM 实际不被调用，responses 不会被消费。作为安全网无害，但非必需。

## Verdict

- **Spec Compliance**: ✅ PASS — 全部验证项满足。
- **Code Quality**: APPROVED — 无 Critical / Important 问题，2 个 Minor 非阻塞。
- **必修项**: 无。
- **可选项**（implementer 自行决定，不影响通过）：
  - 可将 `from agents.路由Agent.intent_router import RouterAgent` 提到文件顶部 import 区，与 PEP 8 惯例一致。
  - `test_router_guide_keyword_still_guide` 的 `FakeLLM(responses=["guide"])` 可简化为 `FakeLLM()`，因规则命中不调 LLM。
