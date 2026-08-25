# Task 5 报告：SyncAgent 主体（触发/查询/解释 3 类能力）

## 1. 读 BaseAgent 发现的接口差异

**结论：plan 代码用到的所有方法/属性在 BaseAgent 中均存在且签名一致，无需适配，无 NEEDS_CONTEXT。**

逐一核对 plan 用到的 BaseAgent 接口：

| plan 用法 | BaseAgent 实际签名 | 是否一致 |
| --- | --- | --- |
| `__init__(self, llm=None, mcp=None)` | `def __init__(self, llm: Optional[LLMBase] = None, mcp=None)` | ✅ 一致（SyncAgent 额外加 `hil` 参数，调 `super().__init__(llm, mcp)`） |
| `system_prompt`（@property + @abstractmethod） | `@property @abstractmethod def system_prompt(self) -> str` | ✅ 一致 |
| `async def run(self, state)` | `@abstractmethod async def run(self, state: EcomState) -> dict[str, Any]` | ✅ 一致 |
| `self._last_user_message(state)` | `def _last_user_message(self, state) -> str` | ✅ 一致 |
| `self._chat(state, extra_context=context)` | `async def _chat(self, state, *, extra_context=None, max_tokens_limit=6000) -> str` | ✅ 一致（extra_context 为 keyword-only，plan 用关键字传参） |
| `self._assistant_msg(reply)` | `def _assistant_msg(self, content: str) -> dict[str, Any]` | ✅ 一致，返回 `{"messages": [{"role": "assistant", "content": content}]}` |
| `self._call_tool("n8n.trigger_workflow", {...})` | `async def _call_tool(self, full_name: str, params: dict) -> Any` | ✅ 一致 |
| `self.llm` / `self.mcp` / `self.name` | `self.llm` / `self.mcp` / `name: str` | ✅ 一致 |

**FakeLLM 接口适配**：BaseAgent._chat 调 `await self.llm.chat(messages)`（仅传 messages 位置参数，返回 str）。plan 的 FakeLLM `async def chat(self, messages, **kwargs)` 与此兼容，无需调整。参考现有 test_agents.py 的 FakeLLM（继承 LLMBase）也是同样 `chat(messages) -> str` 契约。

**异常类适配**：plan 在 `_handle_trigger` 中 `except (ToolError, MCPToolError)`，二者均存在于 `core.exceptions`。注意 BaseAgent._call_tool 在 `self.mcp is None` 时抛 `MCPError`（MCPToolError 的父类），但 plan 仅在 `if self.mcp is not None:` 块内调 _call_tool，故不会触发该路径。无需调整。

## 2. 实际创建的文件列表

1. `agents/同步Agent/__init__.py` —— 模块 docstring
2. `agents/同步Agent/sync_agent.py` —— SyncAgent 主体（3 类能力分发 + 对账/查询/解释）
3. `tests/test_sync_agent.py` —— 3 个测试（trigger/query/explain）

## 3. 测试命令 + 输出

命令：`python -m pytest tests/test_sync_agent.py -v`

输出：
```
tests/test_sync_agent.py::test_sync_agent_trigger_no_diff PASSED         [ 33%]
tests/test_sync_agent.py::test_sync_agent_query_no_data PASSED           [ 66%]
tests/test_sync_agent.py::test_sync_agent_explain_no_diff PASSED         [100%]
============================== 3 passed in 1.78s ==============================
```

3 个测试全过。

## 4. commit hash

`d6e54db` —— `feat(sync): Task5 add SyncAgent with trigger/query/explain`（分支 `feat/m5-sync-agent`，BASE 770c943）

## 5. 自我审查发现

1. **接口零适配**：plan 代码与 BaseAgent 实际接口完全匹配，sync_agent.py 按原样落地，仅 FakeLLM 做了 `list(responses)` 防御性拷贝（避免默认参数可变陷阱）。
2. **mock 数据目录不存在**：`storage/sync_mock` 目录当前不存在，MockDataLoader.load_* 返回空列表，触发对账测试走「无 diff → 全部匹配」路径，LLM 返回预设回复，断言通过。这与 mock 阶段设计一致（生产场景走 n8n.trigger_workflow，mock 阶段直接读本地数据；当前无数据则对账结果为空）。
3. **SQLite 比较日期**：`_handle_query` 用 `SyncOrder.order_time >= target_day`（date vs DateTime 列），SQLAlchemy 自动处理。测试库为空，无结果，走「暂无数据」早返回，不调 LLM。
4. **意图分发兜底**：未命中任何关键词时默认走 `_handle_query`，与 plan 一致。
5. **未改 graph_registry**：SyncAgent 未注册到图谱（Task 5 范围仅 agent 主体 + 测试，图谱集成属后续 task）。
6. **__init__.py 仅 docstring**：按 brief 原样，未额外导出 SyncAgent（测试直接从子模块 `agents.同步Agent.sync_agent` 导入，不依赖 __init__ 导出）。

## 6. 状态

✅ 完成。3 个测试全过，已 commit（d6e54db）。
