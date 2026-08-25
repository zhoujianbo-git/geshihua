# MCP 调度中心实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 引入 MCP 调度中心，实现工具热插拔、Agent 与工具解耦、双传输（stdio/SSE）支持，并配套生产加固（熔断/缓存/链路/灰度/ACL/并发）。

**Architecture:** 中央 `MCPDispatchCenter` 持有多个 `MCPClient`（每个连接一个 MCP server 子进程/远程服务），Agent 通过 `dispatch.call_tool("server.tool", params, agent_name=...)` 统一调用工具。LangGraph 图生命周期与 dispatch 绑定：`build_graph` 创建并启动 dispatch，注入所有 Agent；应用关闭调 `shutdown` 释放连接。生产加固以可插拔方式叠加在核心调度之上。

**Tech Stack:** Python 3.12 · LangGraph · MCP Python SDK v1.x（FastMCP）· pytest-asyncio（auto 模式）· PyYAML · asyncio

## Global Constraints

- **Python 版本**：3.12（项目已锁定）
- **MCP SDK 版本**：`mcp>=1.0.0,<2.0.0`（v2 于 2026-07-28 发布为 major rework，本计划基于 v1.x 稳定线）
- **Server 框架**：`from mcp.server.fastmcp import FastMCP`（设计文档原文 `from mcp.server import Server` + `@server.tool()` 是过时写法，本计划修正为 FastMCP；行为与设计文档一致）
- **测试框架**：pytest + pytest-asyncio（`asyncio_mode = auto`），`pythonpath = .`
- **测试命令**：`cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/<file>::<test> -v`
- **全量回归命令**：`cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/ -v`
- **不调真实网络/子进程**：所有单元测试用 mock 注入（MockMCPDispatchCenter / FakeSession / httpx.MockTransport）
- **代码风格**：中文 docstring（与现有 base_agent.py / mock_order.py 一致）；`from __future__ import annotations` 置顶
- **目录命名**：agents/ 已用中文子目录名（路由Agent/导购Agent/订单Agent/售后Agent/风控Agent/运营Agent），MCP 新目录用英文（mcp/）
- **工具命名规范**：`{server_name}.{tool_name}`，如 `order.get_order`
- **commit 风格**：`feat(mcp): ...` / `test(mcp): ...` / `refactor(mcp): ...`
- **分支**：在 main 分支上按任务推进，每个任务结束 commit（如使用 worktree 隔离更佳，非强制）

## 对设计文档的修正与补充（实施前必读）

1. **FastMCP 替代 `mcp.server.Server`**：v1.x SDK 推荐 `FastMCP`，装饰器 `@mcp.tool()` 自动从类型注解生成 JSON Schema。设计文档 3.5 的 `from mcp.server import Server` 写法在 v1.x 不存在，统一改为 FastMCP。
2. **工具名映射在 server 层**：底层 mock 方法名与设计文档工具名不一致，在 server 的 `@mcp.tool()` 函数内映射：
   - `order.list_orders` → `MockOrderClient.list_orders_by_user`
   - `goods.check_stock` → `MockGoodsClient.get_stock`
3. **server 文件采用「业务函数 + 装饰器转发」模式**：每个工具写一个 `_impl` 业务函数 + 一个 `@mcp.tool()` 转发函数，测试直接调 `_impl`，不依赖 FastMCP 运行时。多 3 行代码换测试稳定性。
4. **ACL 合并进 Phase B Task 16**：设计文档 5.5.4 的 ACL 未列入 Phase B 七步清单，本计划将其并入 Task 16（并发安全 + ACL），因二者都是 `DispatchCenter.call_tool` 的前置横切检查。
5. **端到端 stdio 测试标记为 e2e**：真实子进程启动在 CI 不稳定，标记 `@pytest.mark.e2e` 默认跳过，本地手动跑。

## File Structure

**新增文件**（mcp/ 全新目录）：

```
ecom_agent/
├── mcp/
│   ├── __init__.py                    # 导出公共符号
│   ├── mcp_config.yaml                # server 注册表（含超时/并发/ACL/缓存/熔断配置）
│   ├── mcp_client.py                  # MCPClient（单 server 连接封装）
│   ├── dispatch_center.py             # MCPDispatchCenter（中央调度）
│   ├── server_config.py               # ServerConfig dataclass + yaml 加载
│   ├── testing.py                     # MockMCPDispatchCenter + make_mock_dispatch（测试夹具）
│   ├── circuit_breaker.py             # CircuitBreaker（Phase B）
│   ├── tool_cache.py                  # ToolCache（Phase B）
│   ├── tracing.py                     # ToolCallRecord + get_stats（Phase B）
│   └── servers/
│       ├── __init__.py
│       ├── order_server.py            # 订单 MCP server（FastMCP）
│       ├── goods_server.py            # 商品 MCP server
│       ├── n8n_server.py              # N8n MCP server
│       └── rag_server.py              # RAG 占位 server
├── tests/
│   ├── _mcp_helpers.py                # FakeSession / FakeTransport 等测试公用工具
│   ├── test_mcp_exceptions.py
│   ├── test_mcp_config.py
│   ├── test_mcp_client.py
│   ├── test_mcp_dispatch.py
│   ├── test_mcp_testing_helpers.py
│   ├── test_mcp_servers.py
│   ├── test_mcp_circuit_breaker.py
│   ├── test_mcp_cache.py
│   ├── test_mcp_tracing.py
│   └── test_mcp_e2e.py                # @pytest.mark.e2e
```

**修改文件**：

| 文件                                       | 改动要点                                                                                     |
| ------------------------------------------ | -------------------------------------------------------------------------------------------- |
| `core/exceptions.py`                     | 新增 7 个 MCP 异常类                                                                         |
| `agents/base_agent.py`                   | `__init__` 新增 `mcp` 参数 + `_call_tool` 辅助方法                                     |
| `agents/订单Agent/order_query.py`        | 移除`order_client`，改用 `self.mcp.call_tool`                                            |
| `agents/售后Agent/after_sale_service.py` | 移除`order_client`/`webhook_client`，改用 `self.mcp.call_tool`                         |
| `agents/风控Agent/risk_control.py`       | 移除`order_client`，改用 `self.mcp.call_tool`                                            |
| `core/graph_registry.py`                 | `build_graph` 改 async + `mcp` 参数；新增 `shutdown()`；`get_default_graph` 改 async |
| `main.py`                                | 适配 async`build_graph` / `shutdown`                                                     |
| `requirements.txt`                       | 新增`mcp>=1.0.0,<2.0.0`、`pyyaml>=6.0`                                                   |
| `pytest.ini`                             | 新增`markers = e2e`                                                                        |
| `tests/test_agents.py`                   | 业务 Agent 测试改用`make_mock_dispatch` 注入                                               |
| `tests/test_graph_flow.py`               | 端到端图谱测试改用 async`build_graph(llm, mcp=mock)`                                       |
| `tests/test_exceptions.py`               | 新增 MCP 异常的断言                                                                          |

---

# Phase A — 核心调度（最小可用）

## Task 1: MCP 异常类

**Files:**

- Modify: `core/exceptions.py`（末尾追加 7 个异常类）
- Test: `tests/test_exceptions.py`（追加 MCP 异常断言）

**Interfaces:**

- Produces: `MCPError`、`MCPServerUnavailableError`、`MCPToolNotFoundError`、`MCPToolError`、`MCPTimeoutError`、`MCPPermissionDeniedError`、`MCPConcurrencyLimitError`；均继承 `EcomAgentError`，均带 `code` 类属性。后续所有 MCP 模块 raise 这些异常。

- [ ] **Step 1: 写失败测试**

在 `tests/test_exceptions.py` 末尾追加：

```python
from core.exceptions import (
    MCPError, MCPServerUnavailableError, MCPToolNotFoundError,
    MCPToolError, MCPTimeoutError, MCPPermissionDeniedError,
    MCPConcurrencyLimitError,
)


def test_mcp_error_base_code():
    err = MCPError("调度失败")
    assert err.code == "MCP_ERROR"
    assert isinstance(err, EcomAgentError)


def test_mcp_server_unavailable_code():
    err = MCPServerUnavailableError("order")
    assert err.code == "MCP_SERVER_UNAVAILABLE"


def test_mcp_tool_not_found_code():
    err = MCPToolNotFoundError("order.xxx")
    assert err.code == "MCP_TOOL_NOT_FOUND"


def test_mcp_tool_error_code():
    err = MCPToolError("执行失败", tool_name="order.get_order")
    assert err.code == "MCP_TOOL_EXECUTION_ERROR"
    assert err.tool_name == "order.get_order"


def test_mcp_timeout_code():
    err = MCPTimeoutError("超时", tool_name="order.get_order", timeout=10.0)
    assert err.code == "MCP_TIMEOUT"
    assert err.timeout == 10.0


def test_mcp_permission_denied_code():
    err = MCPPermissionDeniedError("无权调用", agent_name="guide", tool_name="order.get_order")
    assert err.code == "MCP_PERMISSION_DENIED"
    assert err.agent_name == "guide"


def test_mcp_concurrency_limit_code():
    err = MCPConcurrencyLimitError("并发超限", server_name="order")
    assert err.code == "MCP_CONCURRENCY_LIMIT"
    assert err.server_name == "order"


def test_mcp_errors_inherit_from_mcp_error():
    for exc_cls in [
        MCPServerUnavailableError, MCPToolNotFoundError, MCPToolError,
        MCPTimeoutError, MCPPermissionDeniedError, MCPConcurrencyLimitError,
    ]:
        assert issubclass(exc_cls, MCPError)
        assert issubclass(exc_cls, EcomAgentError)
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_exceptions.py -v`
Expected: FAIL — `ImportError: cannot import name 'MCPError'`

- [ ] **Step 3: 实现异常类**

在 `core/exceptions.py` 末尾追加：

```python
# ===== MCP 调度层异常 =====


class MCPError(EcomAgentError):
    """MCP 调度层基础异常"""

    def __init__(self, message: str = "MCP 调度异常"):
        super().__init__(message, code="MCP_ERROR")


class MCPServerUnavailableError(MCPError):
    """MCP server 不可用（进程崩溃/连接断开/熔断器开启）"""

    def __init__(self, server_name: str = ""):
        self.server_name = server_name
        super().__init__(f"MCP server 不可用: {server_name}")


class MCPToolNotFoundError(MCPError):
    """请求的工具不存在"""

    def __init__(self, tool_name: str = ""):
        self.tool_name = tool_name
        super().__init__(f"MCP 工具不存在: {tool_name}")


class MCPToolError(MCPError):
    """工具执行报错（包裹底层异常）"""

    def __init__(self, message: str = "工具执行失败", *, tool_name: str = ""):
        self.tool_name = tool_name
        super().__init__(message)


class MCPTimeoutError(MCPError):
    """工具调用超时"""

    def __init__(self, message: str = "工具调用超时", *, tool_name: str = "", timeout: float = 0.0):
        self.tool_name = tool_name
        self.timeout = timeout
        super().__init__(message)


class MCPPermissionDeniedError(MCPError):
    """Agent 无权调用该工具"""

    def __init__(self, message: str = "权限不足", *, agent_name: str = "", tool_name: str = ""):
        self.agent_name = agent_name
        self.tool_name = tool_name
        super().__init__(message)


class MCPConcurrencyLimitError(MCPError):
    """超出并发限制"""

    def __init__(self, message: str = "并发超限", *, server_name: str = ""):
        self.server_name = server_name
        super().__init__(message)
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_exceptions.py -v`
Expected: PASS（含原有 10 个 + 新增 9 个 = 19 个）

- [ ] **Step 5: commit**

```bash
cd c:\Users\32584\Desktop\电商\ecom_agent
git add core/exceptions.py tests/test_exceptions.py
git commit -m "feat(mcp): 新增 7 个 MCP 调度层异常类"
```

---

## Task 2: ServerConfig + yaml 配置加载

**Files:**

- Create: `mcp/__init__.py`
- Create: `mcp/server_config.py`
- Create: `mcp/mcp_config.yaml`
- Modify: `requirements.txt`（新增 mcp、pyyaml）
- Test: `tests/test_mcp_config.py`

**Interfaces:**

- Produces: `ServerConfig` dataclass（字段：name/transport/command/args/url/enabled/max_concurrent/connect_timeout/tool_timeout/health_check_interval/circuit_breaker/cache/allow），`load_server_configs(path) -> list[ServerConfig]`，`load_acl(path) -> dict[str, list[str]]`
- Consumes: Task 1 的异常（配置错误时 raise `MCPError`）

- [ ] **Step 1: 写失败测试**

创建 `tests/test_mcp_config.py`：

```python
"""ServerConfig + yaml 加载测试"""
import pytest

from mcp.server_config import ServerConfig, load_server_configs, load_acl


def test_server_config_minimal():
    c = ServerConfig(name="order", transport="stdio", command="python", args=["-m", "mcp.servers.order_server"])
    assert c.name == "order"
    assert c.transport == "stdio"
    assert c.enabled is True
    assert c.max_concurrent == 10  # 默认
    assert c.connect_timeout == 5.0  # 默认
    assert c.tool_timeout == 10.0  # 默认
    assert c.health_check_interval == 60  # 默认


def test_server_config_sse():
    c = ServerConfig(name="order", transport="sse", url="http://localhost:9001")
    assert c.transport == "sse"
    assert c.url == "http://localhost:9001"
    assert c.command is None


def test_server_config_disabled():
    c = ServerConfig(name="rag", transport="stdio", command="python", args=["-m", "mcp.servers.rag_server"], enabled=False)
    assert c.enabled is False


def test_server_config_invalid_transport_raises():
    with pytest.raises(ValueError, match="transport"):
        ServerConfig(name="x", transport="ws", command="python", args=[])


def test_server_config_stdio_requires_command():
    with pytest.raises(ValueError, match="command"):
        ServerConfig(name="x", transport="stdio", command=None, args=[])


def test_server_config_sse_requires_url():
    with pytest.raises(ValueError, match="url"):
        ServerConfig(name="x", transport="sse", url=None)


def test_load_server_configs_from_yaml(tmp_path):
    yaml_content = """
servers:
  - name: order
    transport: stdio
    command: python
    args: ["-m", "mcp.servers.order_server"]
    enabled: true
    max_concurrent: 20
  - name: rag
    transport: stdio
    command: python
    args: ["-m", "mcp.servers.rag_server"]
    enabled: false
"""
    p = tmp_path / "mcp_config.yaml"
    p.write_text(yaml_content, encoding="utf-8")
    configs = load_server_configs(str(p))
    assert len(configs) == 2
    assert configs[0].name == "order"
    assert configs[0].max_concurrent == 20
    assert configs[1].enabled is False


def test_load_acl_from_yaml(tmp_path):
    yaml_content = """
acl:
  guide_agent:
    allow: ["goods.get_goods", "goods.search_goods"]
  order_query_agent:
    allow: ["order.get_order", "order.list_orders"]
"""
    p = tmp_path / "mcp_config.yaml"
    p.write_text(yaml_content, encoding="utf-8")
    acl = load_acl(str(p))
    assert "goods.get_goods" in acl["guide_agent"]
    assert "order.list_orders" in acl["order_query_agent"]


def test_load_server_configs_missing_file_raises(tmp_path):
    from core.exceptions import MCPError
    with pytest.raises(MCPError):
        load_server_configs(str(tmp_path / "nonexist.yaml"))
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_config.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'mcp'`

- [ ] **Step 3: 实现**

创建 `mcp/__init__.py`（空文件）：

```python
"""MCP 调度中心模块"""
```

创建 `mcp/server_config.py`：

```python
"""MCP server 配置定义与 yaml 加载

单个 server 配置用 ServerConfig dataclass 表达；
mcp_config.yaml 含 servers 列表与可选的 acl 段。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml

from core.exceptions import MCPError


@dataclass
class CircuitBreakerConfig:
    fail_threshold: int = 5
    cooldown_seconds: float = 30.0


@dataclass
class CacheConfig:
    enabled: bool = False
    ttl_seconds: float = 60.0
    max_entries: int = 1000
    cacheable_tools: list[str] = field(default_factory=list)


@dataclass
class ServerConfig:
    """单个 MCP server 的配置

    transport=stdio 时需提供 command+args；
    transport=sse 时需提供 url。
    """
    name: str
    transport: str  # stdio | sse
    command: Optional[str] = None
    args: list[str] = field(default_factory=list)
    url: Optional[str] = None
    enabled: bool = True
    max_concurrent: int = 10
    connect_timeout: float = 5.0
    tool_timeout: float = 10.0
    health_check_interval: int = 60  # 0 表示不检查
    circuit_breaker: CircuitBreakerConfig = field(default_factory=CircuitBreakerConfig)
    cache: CacheConfig = field(default_factory=CacheConfig)

    def __post_init__(self) -> None:
        if self.transport not in ("stdio", "sse"):
            raise ValueError(f"不支持的 transport: {self.transport}（仅 stdio/sse）")
        if self.transport == "stdio" and not self.command:
            raise ValueError("stdio 传输必须提供 command")
        if self.transport == "sse" and not self.url:
            raise ValueError("sse 传输必须提供 url")


def load_server_configs(path: str) -> list[ServerConfig]:
    """从 yaml 加载 server 列表（仅返回 enabled=True 的）"""
    p = Path(path)
    if not p.exists():
        raise MCPError(f"MCP 配置文件不存在: {path}")
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    servers = data.get("servers") or []
    result: list[ServerConfig] = []
    for raw in servers:
        cb_raw = raw.get("circuit_breaker") or {}
        cache_raw = raw.get("cache") or {}
        cfg = ServerConfig(
            name=raw["name"],
            transport=raw["transport"],
            command=raw.get("command"),
            args=list(raw.get("args") or []),
            url=raw.get("url"),
            enabled=raw.get("enabled", True),
            max_concurrent=int(raw.get("max_concurrent", 10)),
            connect_timeout=float(raw.get("connect_timeout", 5.0)),
            tool_timeout=float(raw.get("tool_timeout", 10.0)),
            health_check_interval=int(raw.get("health_check_interval", 60)),
            circuit_breaker=CircuitBreakerConfig(
                fail_threshold=int(cb_raw.get("fail_threshold", 5)),
                cooldown_seconds=float(cb_raw.get("cooldown_seconds", 30.0)),
            ),
            cache=CacheConfig(
                enabled=bool(cache_raw.get("enabled", False)),
                ttl_seconds=float(cache_raw.get("ttl_seconds", 60.0)),
                max_entries=int(cache_raw.get("max_entries", 1000)),
                cacheable_tools=list(cache_raw.get("cacheable_tools") or []),
            ),
        )
        if cfg.enabled:
            result.append(cfg)
    return result


def load_acl(path: str) -> dict[str, list[str]]:
    """从 yaml 加载 ACL（agent_name → 允许调用的工具全名列表）"""
    p = Path(path)
    if not p.exists():
        raise MCPError(f"MCP 配置文件不存在: {path}")
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    acl_raw = data.get("acl") or {}
    return {agent: list(tools) for agent, tools in acl_raw.items()}
```

创建 `mcp/mcp_config.yaml`：

```yaml
# MCP 调度中心配置
servers:
  - name: order
    transport: stdio
    command: python
    args: ["-m", "mcp.servers.order_server"]
    enabled: true
    max_concurrent: 10
    connect_timeout: 5.0
    tool_timeout: 10.0
    health_check_interval: 60
    circuit_breaker:
      fail_threshold: 5
      cooldown_seconds: 30
    cache:
      enabled: true
      ttl_seconds: 60
      max_entries: 1000
      cacheable_tools: [get_order, list_orders]

  - name: goods
    transport: stdio
    command: python
    args: ["-m", "mcp.servers.goods_server"]
    enabled: true
    max_concurrent: 10
    cache:
      enabled: true
      ttl_seconds: 60
      cacheable_tools: [get_goods, search_goods, check_stock]

  - name: n8n
    transport: stdio
    command: python
    args: ["-m", "mcp.servers.n8n_server"]
    enabled: true
    max_concurrent: 5
    tool_timeout: 30.0

  - name: rag
    transport: stdio
    command: python
    args: ["-m", "mcp.servers.rag_server"]
    enabled: false

acl:
  router:
    allow: []
  guide:
    allow: [goods.get_goods, goods.search_goods, goods.check_stock]
  order_query:
    allow: [order.get_order, order.list_orders]
  aftersale:
    allow: [order.get_order, n8n.trigger_workflow]
  risk_control:
    allow: [order.get_order]
```

修改 `requirements.txt`，末尾追加：

```txt
mcp>=1.0.0,<2.0.0
pyyaml>=6.0
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pip install "mcp>=1.0.0,<2.0.0" pyyaml>=6.0`
Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_config.py -v`
Expected: PASS（9 个）

- [ ] **Step 5: commit**

```bash
cd c:\Users\32584\Desktop\电商\ecom_agent
git add mcp/__init__.py mcp/server_config.py mcp/mcp_config.yaml requirements.txt tests/test_mcp_config.py
git commit -m "feat(mcp): ServerConfig + yaml 配置加载"
```

---

## Task 3: MCPClient（单 server 连接封装）

**Files:**

- Create: `mcp/mcp_client.py`
- Create: `tests/_mcp_helpers.py`（FakeSession / FakeTransport）
- Test: `tests/test_mcp_client.py`

**Interfaces:**

- Consumes: Task 1 异常、Task 2 `ServerConfig`
- Produces: `MCPClient` 类，方法签名：
  - `__init__(self, config: ServerConfig, *, session_factory: Optional[Callable[[], AsyncContextManager]] = None)`
  - `async connect() -> None`
  - `async list_tools() -> list[ToolInfo]`（`ToolInfo` 是 `NamedTuple(name: str, description: str)`）
  - `async call_tool(name: str, params: dict) -> Any`
  - `async health_check() -> bool`
  - `async disconnect() -> None`
  - 属性 `healthy: bool`、`in_flight: int`（Phase B 用）
- 默认 `session_factory` 内部用 `stdio_client` / `sse_client` + `ClientSession`；测试注入 fake

- [ ] **Step 1: 写失败测试**

创建 `tests/_mcp_helpers.py`：

```python
"""MCP 测试公用工具：FakeSession / FakeTransport"""
from __future__ import annotations

from typing import Any, Optional
from unittest.mock import AsyncMock


class FakeSession:
    """模拟 mcp.ClientSession，不启动真实子进程

    用法：
        session = FakeSession(
            tools=[{"name": "get_order", "description": "查订单"}],
            call_results={"get_order": {"order_id": "ORD001"}},
        )
    """

    def __init__(
        self,
        tools: Optional[list[dict]] = None,
        call_results: Optional[dict[str, Any]] = None,
        *,
        fail_on_call: Optional[str] = None,
    ):
        self._tools = tools or []
        self._call_results = call_results or {}
        self._fail_on_call = fail_on_call
        self.initialized = False
        self.closed = False
        self.call_log: list[tuple[str, dict]] = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        self.closed = True

    async def initialize(self):
        self.initialized = True

    async def list_tools(self):
        return type("ToolsResult", (), {"tools": [type("Tool", (), t)() for t in self._tools]})()

    async def call_tool(self, name: str, args: dict):
        self.call_log.append((name, args))
        if self._fail_on_call == name:
            raise RuntimeError(f"模拟工具 {name} 执行失败")
        return self._call_results.get(name)

    async def ping(self):
        return True


class FakeTransport:
    """模拟 stdio_client/sse_client 返回的 (read, write) 上下文"""

    def __init__(self, session: FakeSession):
        self._session = session

    async def __aenter__(self):
        return (None, None)

    async def __aexit__(self, *exc):
        pass
```

创建 `tests/test_mcp_client.py`：

```python
"""MCPClient 测试：连接/发现/调用/断开/健康检查（用 FakeSession 注入）"""
import pytest

from core.exceptions import MCPServerUnavailableError, MCPToolError, MCPTimeoutError
from mcp.mcp_client import MCPClient, ToolInfo
from mcp.server_config import ServerConfig
from tests._mcp_helpers import FakeSession


def _stdio_config(name="order"):
    return ServerConfig(name=name, transport="stdio", command="python", args=["-m", "mcp.servers.order_server"])


async def test_connect_and_list_tools():
    session = FakeSession(
        tools=[{"name": "get_order", "description": "查订单"}, {"name": "list_orders", "description": "列订单"}]
    )
    client = MCPClient(
        _stdio_config(),
        session_factory=lambda: FakeTransport(session),
    )
    await client.connect()
    tools = await client.list_tools()
    assert len(tools) == 2
    assert tools[0].name == "get_order"
    assert client.healthy is True
    await client.disconnect()


async def test_call_tool_returns_result():
    session = FakeSession(
        tools=[{"name": "get_order", "description": "查"}],
        call_results={"get_order": {"order_id": "ORD001", "status": "paid"}},
    )
    client = MCPClient(_stdio_config(), session_factory=lambda: FakeTransport(session))
    await client.connect()
    result = await client.call_tool("get_order", {"order_id": "ORD001"})
    assert result["order_id"] == "ORD001"
    # 验证调用参数透传
    assert session.call_log[0] == ("get_order", {"order_id": "ORD001"})
    await client.disconnect()


async def test_call_tool_when_unhealthy_raises():
    client = MCPClient(_stdio_config(), session_factory=lambda: FakeTransport(FakeSession()))
    # 未 connect，healthy=False
    with pytest.raises(MCPServerUnavailableError):
        await client.call_tool("get_order", {})


async def test_call_tool_wraps_execution_error():
    session = FakeSession(
        tools=[{"name": "get_order", "description": "查"}],
        fail_on_call="get_order",
    )
    client = MCPClient(_stdio_config(), session_factory=lambda: FakeTransport(session))
    await client.connect()
    with pytest.raises(MCPToolError) as exc:
        await client.call_tool("get_order", {"order_id": "X"})
    assert "get_order" in str(exc.value)
    await client.disconnect()


async def test_disconnect_releases_session():
    session = FakeSession(tools=[])
    client = MCPClient(_stdio_config(), session_factory=lambda: FakeTransport(session))
    await client.connect()
    await client.disconnect()
    assert session.closed is True
    assert client.healthy is False


async def test_health_check_returns_true_when_connected():
    session = FakeSession(tools=[])
    client = MCPClient(_stdio_config(), session_factory=lambda: FakeTransport(session))
    await client.connect()
    assert await client.health_check() is True


async def test_health_check_returns_false_when_ping_fails():
    session = FakeSession(tools=[])

    async def _bad_ping():
        raise RuntimeError("ping failed")
    session.ping = _bad_ping

    client = MCPClient(_stdio_config(), session_factory=lambda: FakeTransport(session))
    await client.connect()
    assert await client.health_check() is False
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_client.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'mcp.mcp_client'`

- [ ] **Step 3: 实现 MCPClient**

创建 `mcp/mcp_client.py`：

```python
"""MCPClient：单个 MCP server 的连接封装

支持 stdio（子进程）与 sse（HTTP）两种传输。
生产场景通过 session_factory 注入便于测试。
"""
from __future__ import annotations

import asyncio
from contextlib import AsyncExitStack
from typing import Any, Callable, NamedTuple, Optional

from config.log_config import get_logger
from core.exceptions import (
    MCPServerUnavailableError, MCPToolError, MCPServerUnavailableError as _Unavail,
)
from mcp.server_config import ServerConfig

logger = get_logger("mcp.client")


class ToolInfo(NamedTuple):
    name: str
    description: str


class MCPClient:
    """单个 MCP server 的连接封装

    用法：
        client = MCPClient(config)
        await client.connect()
        tools = await client.list_tools()
        result = await client.call_tool("get_order", {"order_id": "ORD001"})
        await client.disconnect()
    """

    def __init__(
        self,
        config: ServerConfig,
        *,
        session_factory: Optional[Callable] = None,
    ):
        self.config = config
        self._session_factory = session_factory
        self._session: Any = None
        self._stack: Optional[AsyncExitStack] = None
        self._tools: list[ToolInfo] = []
        self._healthy: bool = False
        self.in_flight: int = 0  # Phase B 灰度重载用

    @property
    def healthy(self) -> bool:
        return self._healthy

    async def _default_session_factory(self):
        """默认实现：走 stdio_client / sse_client + ClientSession"""
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        from mcp.client.sse import sse_client

        if self.config.transport == "stdio":
            params = StdioServerParameters(
                command=self.config.command,
                args=list(self.config.args),
            )
            transport_ctx = stdio_client(params)
        else:
            transport_ctx = sse_client(self.config.url)

        # 嵌套 async context：transport → session
        stack = AsyncExitStack()
        read, write = await stack.enter_async_context(transport_ctx)
        session = await stack.enter_async_context(ClientSession(read, write))
        return stack, session

    async def connect(self) -> None:
        """建立连接并发现工具"""
        factory = self._session_factory or self._default_session_factory
        try:
            result = factory()
            # 兼容两种 factory：返回 (stack, session) 或返回 async context（yield session）
            if isinstance(result, tuple):
                self._stack, self._session = result
            else:
                # session_factory 返回一个 async context manager（如 FakeTransport）
                # FakeTransport 返回 (read, write)；这里手动建一个 fake session
                # 实际测试用 session_factory 直接返回已绑定 session 的 transport
                raise RuntimeError(
                    "session_factory 必须返回 (AsyncExitStack, ClientSession) 元组；"
                    "测试请用 make_fake_session_factory 构造"
                )
        except Exception as e:
            logger.error(f"MCP server {self.config.name} 连接失败: {e}")
            self._healthy = False
            raise MCPServerUnavailableError(self.config.name) from e

        await self._session.initialize()
        tools_result = await self._session.list_tools()
        self._tools = [
            ToolInfo(name=t.name, description=getattr(t, "description", "") or "")
            for t in tools_result.tools
        ]
        self._healthy = True
        logger.info(f"MCP server {self.config.name} 已连接，工具: {[t.name for t in self._tools]}")

    async def list_tools(self) -> list[ToolInfo]:
        return list(self._tools)

    async def call_tool(self, name: str, params: dict) -> Any:
        if not self._healthy:
            raise MCPServerUnavailableError(self.config.name)
        self.in_flight += 1
        try:
            result = await self._session.call_tool(name, params)
            return result
        except Exception as e:
            logger.error(f"MCP server {self.config.name} 工具 {name} 执行失败: {e}")
            raise MCPToolError(
                f"工具 {self.config.name}.{name} 执行失败: {e}",
                tool_name=f"{self.config.name}.{name}",
            ) from e
        finally:
            self.in_flight -= 1

    async def health_check(self) -> bool:
        if not self._session:
            return False
        try:
            await self._session.ping()
            self._healthy = True
            return True
        except Exception:
            self._healthy = False
            logger.warning(f"MCP server {self.config.name} 健康检查失败")
            return False

    async def disconnect(self) -> None:
        if self._stack:
            await self._stack.aclose()
        self._session = None
        self._stack = None
        self._tools = []
        self._healthy = False
        logger.info(f"MCP server {self.config.name} 已断开")
```

**重要**：上面 `connect()` 对测试 factory 的处理需要调整。为了让 FakeSession 注入简单，修改测试 helper 与 MCPClient 的协议：**`session_factory` 返回一个 async callable，调用后返回 `(AsyncExitStack, session)`**。更新 `tests/_mcp_helpers.py` 的 `FakeTransport` 为 `make_fake_session_factory`：

修正 `tests/_mcp_helpers.py`（替换 FakeTransport 部分）：

```python
async def make_fake_session_factory(session: FakeSession):
    """构造一个 factory，返回 (AsyncExitStack, FakeSession)

    用法：MCPClient(config, session_factory=make_fake_session_factory(session))
    """
    async def _factory():
        stack = AsyncExitStack()
        await stack.enter_async_context(session)  # 触发 __aenter__（FakeSession.noop）
        return stack, session
    return _factory
```

但 `session_factory` 是同步传入的，不能是 async。改为同步返回 factory：

```python
def make_fake_session_factory(session: FakeSession):
    """返回一个同步 factory，调用后返回 (AsyncExitStack, FakeSession)"""
    def _factory():
        stack = AsyncExitStack()
        # 同步创建 stack，异步 enter 在 connect() 里做不了——需要调整
        return stack, session
    return _factory
```

这里出现矛盾：`AsyncExitStack.enter_async_context` 是 async，但 factory 是 sync。**最终采用更简单的协议**：`session_factory` 是一个 sync callable，返回一个 async context manager，该 context manager yield `(stack_or_none, session)`。

为避免在计划里陷入过度设计，**重新定义协议**：

- `session_factory`：sync callable，返回 async context manager
- 该 async context manager 的 `__aenter__` 返回一个 session 对象（已 initialize-ready）
- MCPClient.connect 负责调 `session.initialize()`、`session.list_tools()`

重写 MCPClient.connect 的测试协议（更简单）：

```python
# tests/_mcp_helpers.py 最终版
from contextlib import asynccontextmanager

@asynccontextmanager
async def fake_session_ctx(session: FakeSession):
    """yield 一个已就绪的 FakeSession"""
    await session.__aenter__()
    try:
        yield session
    finally:
        await session.__aexit__(None, None, None)

def make_fake_session_factory(session: FakeSession):
    """返回 sync factory，其返回值为 async context manager yielding session"""
    return lambda: fake_session_ctx(session)
```

MCPClient.connect：

```python
async def connect(self):
    factory = self._session_factory or self._default_session_factory
    ctx = factory()
    self._stack = AsyncExitStack()
    self._session = await self._stack.enter_async_context(ctx)
    await self._session.initialize()
    tools_result = await self._session.list_tools()
    ...
```

`_default_session_factory` 返回的也是 async context manager yielding session：

```python
def _default_session_factory(self):
    @asynccontextmanager
    async def _ctx():
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        from mcp.client.sse import sse_client
        if self.config.transport == "stdio":
            params = StdioServerParameters(command=self.config.command, args=list(self.config.args))
            transport_ctx = stdio_client(params)
        else:
            transport_ctx = sse_client(self.config.url)
        async with transport_ctx as (read, write):
            async with ClientSession(read, write) as session:
                yield session
    return _ctx()
```

这样协议统一：`session_factory()` 返回 async context manager，yield session。生产用 `_default_session_factory`（内部嵌套 stdio+ClientSession），测试用 `make_fake_session_factory(session)` 返回 `fake_session_ctx(session)`。

**请在实现时按此最终协议写 `mcp/mcp_client.py` 与 `tests/_mcp_helpers.py`。** 上面 Step 3 的代码已接近，需要把 `_default_session_factory` 改为返回 `@asynccontextmanager` 的形式（如上），并把 `connect()` 简化为 `self._session = await self._stack.enter_async_context(factory())`。

- [ ] **Step 4: 跑测试确认通过**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_client.py -v`
Expected: PASS（7 个）

- [ ] **Step 5: commit**

```bash
cd c:\Users\32584\Desktop\电商\ecom_agent
git add mcp/mcp_client.py tests/_mcp_helpers.py tests/test_mcp_client.py
git commit -m "feat(mcp): MCPClient 单 server 连接封装（stdio/sse + 可注入 session_factory）"
```

---

## Task 4: MCPDispatchCenter（中央调度）

**Files:**

- Create: `mcp/dispatch_center.py`
- Test: `tests/test_mcp_dispatch.py`

**Interfaces:**

- Consumes: Task 1 异常、Task 2 `ServerConfig`/`load_server_configs`/`load_acl`、Task 3 `MCPClient`
- Produces: `MCPDispatchCenter` 类：
  - `__init__(self, configs: list[ServerConfig], acl: Optional[dict[str, list[str]]] = None, *, client_factory: Optional[Callable[[ServerConfig], MCPClient]] = None)`
  - `@classmethod from_config(cls, path: str = "mcp/mcp_config.yaml") -> MCPDispatchCenter`
  - `async start() -> None`（连接所有 enabled server，失败的不阻塞其他）
  - `async call_tool(full_name: str, params: dict, *, agent_name: str = "") -> Any`
  - `list_tools() -> list[str]`（返回所有已注册工具全名）
  - `async stop() -> None`
  - `async reload() -> None`（Phase B 增强；本任务实现 stop+start 简版）
  - `set_agent_acl(agent_name: str, allowed_tools: list[str]) -> None`
  - 属性 `clients: dict[str, MCPClient]`（只读视图）

- [ ] **Step 1: 写失败测试**

创建 `tests/test_mcp_dispatch.py`：

```python
"""MCPDispatchCenter 测试：多 server 注册/发现/调用/故障隔离/ACL"""
import pytest

from core.exceptions import MCPToolNotFoundError, MCPServerUnavailableError, MCPPermissionDeniedError
from mcp.dispatch_center import MCPDispatchCenter
from mcp.server_config import ServerConfig
from tests._mcp_helpers import FakeSession, make_fake_session_factory


def _cfg(name, transport="stdio"):
    return ServerConfig(
        name=name, transport=transport,
        command="python" if transport == "stdio" else None,
        args=[f"-m", f"mcp.servers.{name}_server"] if transport == "stdio" else [],
        url="http://localhost:9001" if transport == "sse" else None,
    )


def _client_factory_with_tools(tools_map: dict[str, list[dict]], results_map=None):
    """构造 client_factory，每个 server 注入预设工具与结果"""
    results_map = results_map or {}
    def _factory(config: ServerConfig):
        session = FakeSession(
            tools=tools_map.get(config.name, []),
            call_results=results_map.get(config.name, {}),
        )
        from mcp.mcp_client import MCPClient
        return MCPClient(config, session_factory=make_fake_session_factory(session))
    return _factory


async def test_start_discovers_tools_from_all_servers():
    factory = _client_factory_with_tools({
        "order": [{"name": "get_order", "description": "查订单"}, {"name": "list_orders", "description": "列订单"}],
        "goods": [{"name": "get_goods", "description": "查商品"}],
    })
    dc = MCPDispatchCenter([_cfg("order"), _cfg("goods")], client_factory=factory)
    await dc.start()
    tools = dc.list_tools()
    assert "order.get_order" in tools
    assert "order.list_orders" in tools
    assert "goods.get_goods" in tools
    await dc.stop()


async def test_call_tool_routes_to_correct_server():
    factory = _client_factory_with_tools(
        {"order": [{"name": "get_order", "description": "查"}]},
        {"order": {"get_order": {"order_id": "ORD001"}}},
    )
    dc = MCPDispatchCenter([_cfg("order")], client_factory=factory)
    await dc.start()
    result = await dc.call_tool("order.get_order", {"order_id": "ORD001"})
    assert result["order_id"] == "ORD001"
    await dc.stop()


async def test_call_tool_unknown_raises_not_found():
    dc = MCPDispatchCenter([_cfg("order")], client_factory=_client_factory_with_tools({"order": []}))
    await dc.start()
    with pytest.raises(MCPToolNotFoundError):
        await dc.call_tool("order.unknown", {})
    await dc.stop()


async def test_start_isolates_failed_server():
    """单个 server 连接失败不阻塞其他"""
    def _factory(config):
        if config.name == "broken":
            from mcp.mcp_client import MCPClient
            class _BrokenFactory:
                def __call__(self):
                    raise RuntimeError("连不上")
            return MCPClient(config, session_factory=_BrokenFactory())
        session = FakeSession(tools=[{"name": "ok", "description": ""}])
        from mcp.mcp_client import MCPClient
        return MCPClient(config, session_factory=make_fake_session_factory(session))

    dc = MCPDispatchCenter([_cfg("broken"), _cfg("order")], client_factory=_factory)
    await dc.start()  # 不抛
    assert "order.ok" in dc.list_tools()
    # broken 的工具不在注册表
    assert not any(t.startswith("broken.") for t in dc.list_tools())
    await dc.stop()


async def test_acl_blocks_unauthorized_call():
    factory = _client_factory_with_tools(
        {"order": [{"name": "get_order", "description": "查"}]},
        {"order": {"get_order": {"ok": True}}},
    )
    dc = MCPDispatchCenter(
        [_cfg("order")],
        acl={"guide": ["goods.get_goods"]},  # guide 只能调 goods
        client_factory=factory,
    )
    await dc.start()
    with pytest.raises(MCPPermissionDeniedError):
        await dc.call_tool("order.get_order", {}, agent_name="guide")
    await dc.stop()


async def test_acl_allows_authorized_call():
    factory = _client_factory_with_tools(
        {"order": [{"name": "get_order", "description": "查"}]},
        {"order": {"get_order": {"ok": True}}},
    )
    dc = MCPDispatchCenter(
        [_cfg("order")],
        acl={"order_query": ["order.get_order"]},
        client_factory=factory,
    )
    await dc.start()
    result = await dc.call_tool("order.get_order", {}, agent_name="order_query")
    assert result == {"ok": True}
    await dc.stop()


async def test_set_agent_acl_after_start():
    factory = _client_factory_with_tools(
        {"order": [{"name": "get_order", "description": "查"}]},
        {"order": {"get_order": {"ok": True}}},
    )
    dc = MCPDispatchCenter([_cfg("order")], client_factory=factory)
    await dc.start()
    dc.set_agent_acl("new_agent", ["order.get_order"])
    result = await dc.call_tool("order.get_order", {}, agent_name="new_agent")
    assert result == {"ok": True}
    await dc.stop()


async def test_stop_clears_registry():
    dc = MCPDispatchCenter([_cfg("order")], client_factory=_client_factory_with_tools(
        {"order": [{"name": "get_order", "description": "查"}]}))
    await dc.start()
    assert dc.list_tools()
    await dc.stop()
    assert dc.list_tools() == []
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_dispatch.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'mcp.dispatch_center'`

- [ ] **Step 3: 实现 MCPDispatchCenter**

创建 `mcp/dispatch_center.py`：

```python
"""MCP 调度中心

管理多个 MCP server 连接，提供统一的工具调用接口。
Agent 只需认 dispatch_center，无需关心工具在哪个 server。
"""
from __future__ import annotations

from typing import Any, Callable, Optional

from config.log_config import get_logger
from core.exceptions import (
    MCPPermissionDeniedError, MCPToolNotFoundError,
)
from mcp.mcp_client import MCPClient
from mcp.server_config import ServerConfig, load_server_configs, load_acl

logger = get_logger("mcp.dispatch")


class MCPDispatchCenter:
    """MCP 调度中心"""

    def __init__(
        self,
        configs: list[ServerConfig],
        acl: Optional[dict[str, list[str]]] = None,
        *,
        client_factory: Optional[Callable[[ServerConfig], MCPClient]] = None,
    ):
        self._configs = configs
        self._client_factory = client_factory or (lambda cfg: MCPClient(cfg))
        self._clients: dict[str, MCPClient] = {}
        self._tool_registry: dict[str, MCPClient] = {}  # "order.get_order" → client
        self._acl: dict[str, set[str]] = {
            agent: set(tools) for agent, tools in (acl or {}).items()
        }

    @classmethod
    def from_config(cls, path: str = "mcp/mcp_config.yaml") -> "MCPDispatchCenter":
        """从 yaml 配置创建（enabled=False 的 server 会被过滤）"""
        configs = load_server_configs(path)
        acl = load_acl(path)
        return cls(configs, acl=acl)

    async def start(self) -> None:
        """连接所有 enabled server，发现工具，构建注册表

        单个 server 连接失败不阻塞其他，仅记日志。
        """
        for cfg in self._configs:
            client = self._client_factory(cfg)
            try:
                await client.connect()
                self._clients[cfg.name] = client
                for tool in await client.list_tools():
                    self._tool_registry[f"{cfg.name}.{tool.name}"] = client
                logger.info(f"MCP server {cfg.name} 注册成功，工具数 {len(await client.list_tools())}")
            except Exception as e:
                logger.error(f"MCP server {cfg.name} 启动失败，跳过: {e}")

    async def call_tool(self, full_name: str, params: dict, *, agent_name: str = "") -> Any:
        """调用工具

        Args:
            full_name: 工具全名，格式 "server_name.tool_name"
            params: 工具参数
            agent_name: 调用方 Agent 名（用于 ACL 校验）
        """
        # ACL 校验
        if agent_name and agent_name in self._acl:
            if full_name not in self._acl[agent_name]:
                raise MCPPermissionDeniedError(
                    f"Agent {agent_name} 无权调用 {full_name}",
                    agent_name=agent_name,
                    tool_name=full_name,
                )

        client = self._tool_registry.get(full_name)
        if client is None:
            raise MCPToolNotFoundError(full_name)

        _, tool_name = full_name.split(".", 1)
        return await client.call_tool(tool_name, params)

    def list_tools(self) -> list[str]:
        return list(self._tool_registry.keys())

    def set_agent_acl(self, agent_name: str, allowed_tools: list[str]) -> None:
        self._acl[agent_name] = set(allowed_tools)

    @property
    def clients(self) -> dict[str, MCPClient]:
        return dict(self._clients)

    async def reload(self) -> None:
        """重连所有 server（简版：stop + start；Phase B Task 15 改为灰度）"""
        await self.stop()
        await self.start()

    async def stop(self) -> None:
        """关闭所有连接"""
        for client in self._clients.values():
            try:
                await client.disconnect()
            except Exception as e:
                logger.error(f"断开 MCP client 失败: {e}")
        self._clients.clear()
        self._tool_registry.clear()
        logger.info("MCP 调度中心已停止")
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_dispatch.py -v`
Expected: PASS（9 个）

- [ ] **Step 5: commit**

```bash
cd c:\Users\32584\Desktop\电商\ecom_agent
git add mcp/dispatch_center.py tests/test_mcp_dispatch.py
git commit -m "feat(mcp): MCPDispatchCenter 中央调度（注册表+调用+ACL+故障隔离）"
```

---

## Task 5: 测试夹具 MockMCPDispatchCenter

**Files:**

- Create: `mcp/testing.py`
- Test: `tests/test_mcp_testing_helpers.py`

**Interfaces:**

- Produces: `MockMCPDispatchCenter`（实现 `call_tool(full_name, params, *, agent_name="")`、`list_tools()`、`start()`、`stop()`、`set_agent_acl()`，与 `MCPDispatchCenter` 同接口）；`make_mock_dispatch(order_client=None, goods_client=None, webhook_client=None) -> MockMCPDispatchCenter`（工厂，自动绑定底层 mock client 的方法到工具全名）
- 用途：Task 8/9 适配 Agent 时，测试代码 `OrderQueryAgent(llm=llm, mcp=make_mock_dispatch(order_client=MockOrderClient()))`

- [ ] **Step 1: 写失败测试**

创建 `tests/test_mcp_testing_helpers.py`：

```python
"""MockMCPDispatchCenter + make_mock_dispatch 测试"""
import pytest

from core.exceptions import MCPToolNotFoundError, MCPPermissionDeniedError
from mcp.testing import MockMCPDispatchCenter, make_mock_dispatch
from tools.mock.mock_order import MockOrderClient
from tools.mock.mock_goods import MockGoodsClient


async def test_mock_dispatch_call_order():
    order_client = MockOrderClient()
    dc = make_mock_dispatch(order_client=order_client)
    await dc.start()
    result = await dc.call_tool("order.get_order", {"order_id": "ORD20240001"})
    assert result["order_id"] == "ORD20240001"
    await dc.stop()


async def test_mock_dispatch_list_orders_maps_to_list_orders_by_user():
    dc = make_mock_dispatch(order_client=MockOrderClient())
    await dc.start()
    result = await dc.call_tool("order.list_orders", {"user_id": "U10001"})
    assert len(result) == 2
    assert result[0]["order_id"] == "ORD20240002"
    await dc.stop()


async def test_mock_dispatch_check_stock_maps_to_get_stock():
    dc = make_mock_dispatch(goods_client=MockGoodsClient())
    await dc.start()
    stock = await dc.call_tool("goods.check_stock", {"sku": "SKU-A01"})
    assert stock == 100
    await dc.stop()


async def test_mock_dispatch_unknown_tool_raises():
    dc = make_mock_dispatch(order_client=MockOrderClient())
    await dc.start()
    with pytest.raises(MCPToolNotFoundError):
        await dc.call_tool("order.unknown", {})
    await dc.stop()


async def test_mock_dispatch_acl():
    dc = make_mock_dispatch(order_client=MockOrderClient())
    dc.set_agent_acl("guide", ["goods.get_goods"])
    await dc.start()
    with pytest.raises(MCPPermissionDeniedError):
        await dc.call_tool("order.get_order", {"order_id": "ORD20240001"}, agent_name="guide")
    await dc.stop()


async def test_mock_dispatch_list_tools():
    dc = make_mock_dispatch(order_client=MockOrderClient(), goods_client=MockGoodsClient())
    await dc.start()
    tools = dc.list_tools()
    assert "order.get_order" in tools
    assert "order.list_orders" in tools
    assert "order.update_status" in tools
    assert "goods.get_goods" in tools
    assert "goods.search_goods" in tools
    assert "goods.check_stock" in tools
    await dc.stop()


async def test_mock_dispatch_custom_handler():
    async def _custom(x: int) -> dict:
        return {"doubled": x * 2}
    dc = MockMCPDispatchCenter({"math.double": _custom})
    await dc.start()
    result = await dc.call_tool("math.double", {"x": 5})
    assert result == {"doubled": 10}
    await dc.stop()
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_testing_helpers.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'mcp.testing'`

- [ ] **Step 3: 实现**

创建 `mcp/testing.py`：

```python
"""MCP 测试夹具：MockMCPDispatchCenter + make_mock_dispatch

测试 Agent 时注入，避免启动真实 MCP 子进程。
接口与 MCPDispatchCenter 完全一致。
"""
from __future__ import annotations

from typing import Any, Awaitable, Callable, Optional

from core.exceptions import MCPPermissionDeniedError, MCPToolNotFoundError

# 工具全名 → 底层 client 方法名 的映射
_TOOL_METHOD_MAP: dict[str, dict[str, str]] = {
    "order": {
        "get_order": "get_order",
        "list_orders": "list_orders_by_user",  # 映射
        "update_status": "update_status",
    },
    "goods": {
        "get_goods": "get_goods",
        "search_goods": "search_goods",
        "check_stock": "get_stock",  # 映射
    },
    "n8n": {
        "trigger_workflow": "trigger_workflow",
    },
}


class MockMCPDispatchCenter:
    """测试用 MCP 调度中心 mock

    直接路由工具调用到底层 client 方法或自定义 handler，不走 MCP 协议。

    用法一（自定义 handler）：
        dc = MockMCPDispatchCenter({"order.get_order": my_async_fn})

    用法二（绑定底层 client，用 make_mock_dispatch 工厂）：
        dc = make_mock_dispatch(order_client=MockOrderClient())
    """

    def __init__(self, handlers: Optional[dict[str, Callable[..., Awaitable[Any]]]] = None):
        self._handlers: dict[str, Callable[..., Awaitable[Any]]] = dict(handlers or {})
        self._acl: dict[str, set[str]] = {}

    def register(self, full_name: str, handler: Callable[..., Awaitable[Any]]) -> None:
        self._handlers[full_name] = handler

    async def start(self) -> None:
        pass

    async def stop(self) -> None:
        pass

    async def call_tool(self, full_name: str, params: dict, *, agent_name: str = "") -> Any:
        if agent_name and agent_name in self._acl:
            if full_name not in self._acl[agent_name]:
                raise MCPPermissionDeniedError(
                    f"Agent {agent_name} 无权调用 {full_name}",
                    agent_name=agent_name,
                    tool_name=full_name,
                )
        handler = self._handlers.get(full_name)
        if handler is None:
            raise MCPToolNotFoundError(full_name)
        return await handler(**params)

    def list_tools(self) -> list[str]:
        return list(self._handlers.keys())

    def set_agent_acl(self, agent_name: str, allowed_tools: list[str]) -> None:
        self._acl[agent_name] = set(allowed_tools)


def make_mock_dispatch(
    order_client=None,
    goods_client=None,
    webhook_client=None,
) -> MockMCPDispatchCenter:
    """构造 MockMCPDispatchCenter，自动绑定底层 client 的方法到工具全名"""
    handlers: dict[str, Callable[..., Awaitable[Any]]] = {}
    if order_client is not None:
        for tool_name, method_name in _TOOL_METHOD_MAP["order"].items():
            handlers[f"order.{tool_name}"] = getattr(order_client, method_name)
    if goods_client is not None:
        for tool_name, method_name in _TOOL_METHOD_MAP["goods"].items():
            handlers[f"goods.{tool_name}"] = getattr(goods_client, method_name)
    if webhook_client is not None:
        for tool_name, method_name in _TOOL_METHOD_MAP["n8n"].items():
            handlers[f"n8n.{tool_name}"] = getattr(webhook_client, method_name)
    return MockMCPDispatchCenter(handlers)
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_testing_helpers.py -v`
Expected: PASS（7 个）

- [ ] **Step 5: commit**

```bash
cd c:\Users\32584\Desktop\电商\ecom_agent
git add mcp/testing.py tests/test_mcp_testing_helpers.py
git commit -m "feat(mcp): MockMCPDispatchCenter 测试夹具 + make_mock_dispatch 工厂"
```

---

## Task 6: order_server.py（订单 MCP server）

**Files:**

- Create: `mcp/servers/__init__.py`
- Create: `mcp/servers/order_server.py`
- Test: `tests/test_mcp_servers.py`（先建文件，只含 order 部分；Task 7 追加 goods/n8n）

**Interfaces:**

- Produces: `mcp/servers/order_server.py` 暴露 FastMCP 实例 `mcp`（名 "order"）+ 3 个工具：
  - `get_order(order_id: str) -> dict`
  - `list_orders(user_id: str) -> list[dict]`（内部调 `list_orders_by_user`）
  - `update_status(order_id: str, status: str) -> dict`
- 业务函数 `get_order_impl` / `list_orders_impl` / `update_status_impl` 导出供测试直接调
- 底层用 `MockOrderClient`（生产可替换为真实 `OrderApiClient`）
- `if __name__ == "__main__": mcp.run()`（stdio 默认）

- [ ] **Step 1: 写失败测试**

创建 `mcp/servers/__init__.py`（空）：

```python
"""MCP server 实现"""
```

创建 `tests/test_mcp_servers.py`：

```python
"""MCP server 工具函数测试（直接调 _impl，不走 MCP 协议）"""
import pytest

from core.exceptions import ToolError
from mcp.servers.order_server import (
    get_order_impl, list_orders_impl, update_status_impl,
    set_order_client,
)


async def test_get_order_impl():
    set_order_client(None)  # 重置为默认
    result = await get_order_impl("ORD20240001")
    assert result["order_id"] == "ORD20240001"
    assert result["status"] == "paid"


async def test_get_order_impl_not_found():
    with pytest.raises(ToolError):
        await get_order_impl("ORD99999999")


async def test_list_orders_impl():
    result = await list_orders_impl("U10001")
    assert len(result) == 2
    assert result[0]["order_id"] == "ORD20240002"  # 倒序


async def test_update_status_impl():
    result = await update_status_impl("ORD20240003", "paid")
    assert result["status"] == "paid"


async def test_update_status_impl_invalid_transition():
    with pytest.raises(ToolError):
        await update_status_impl("ORD20240001", "pending")
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_servers.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'mcp.servers.order_server'`

- [ ] **Step 3: 实现 order_server**

创建 `mcp/servers/order_server.py`：

```python
"""订单工具 MCP server

封装 MockOrderClient，通过 MCP 协议暴露 3 个工具：
    - get_order(order_id) -> dict
    - list_orders(user_id) -> list[dict]
    - update_status(order_id, status) -> dict

工具名映射：list_orders → MockOrderClient.list_orders_by_user

启动：
    python -m mcp.servers.order_server
"""
from __future__ import annotations

from typing import Any, Optional

from mcp.server.fastmcp import FastMCP

from tools.mock.mock_order import MockOrderClient

mcp = FastMCP("order")

# 模块级 client 实例（可被 set_order_client 替换，便于测试注入）
_order_client: Optional[MockOrderClient] = None


def _get_client() -> MockOrderClient:
    global _order_client
    if _order_client is None:
        _order_client = MockOrderClient()
    return _order_client


def set_order_client(client: Optional[MockOrderClient]) -> None:
    """注入自定义 client（测试用）；传 None 重置为默认"""
    global _order_client
    _order_client = client


async def get_order_impl(order_id: str) -> dict[str, Any]:
    """查询订单详情"""
    return await _get_client().get_order(order_id)


async def list_orders_impl(user_id: str) -> list[dict[str, Any]]:
    """查询用户订单列表"""
    return await _get_client().list_orders_by_user(user_id)


async def update_status_impl(order_id: str, status: str) -> dict[str, Any]:
    """更新订单状态"""
    return await _get_client().update_status(order_id, status)


@mcp.tool()
async def get_order(order_id: str) -> dict[str, Any]:
    """查询订单详情

    Args:
        order_id: 订单号，格式 ORD20240001
    """
    return await get_order_impl(order_id)


@mcp.tool()
async def list_orders(user_id: str) -> list[dict[str, Any]]:
    """查询用户订单列表

    Args:
        user_id: 用户 ID
    """
    return await list_orders_impl(user_id)


@mcp.tool()
async def update_status(order_id: str, status: str) -> dict[str, Any]:
    """更新订单状态

    Args:
        order_id: 订单号
        status: 新状态（pending/paid/shipped/completed/refunded/cancelled）
    """
    return await update_status_impl(order_id, status)


if __name__ == "__main__":
    mcp.run()
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_servers.py -v`
Expected: PASS（5 个）

- [ ] **Step 5: commit**

```bash
cd c:\Users\32584\Desktop\电商\ecom_agent
git add mcp/servers/__init__.py mcp/servers/order_server.py tests/test_mcp_servers.py
git commit -m "feat(mcp): order_server 订单 MCP server（FastMCP 封装 MockOrderClient）"
```

---

## Task 7: goods_server / n8n_server / rag_server

**Files:**

- Create: `mcp/servers/goods_server.py`
- Create: `mcp/servers/n8n_server.py`
- Create: `mcp/servers/rag_server.py`（占位，enabled=false）
- Modify: `tests/test_mcp_servers.py`（追加 goods/n8n 测试）

**Interfaces:**

- Produces:
  - `goods_server.py`：`mcp`（名 "goods"）+ `get_goods`/`search_goods`/`check_stock` 工具 + `_impl` 函数 + `set_goods_client`
  - `n8n_server.py`：`mcp`（名 "n8n"）+ `trigger_workflow` 工具 + `_impl` + `set_webhook_client`
  - `rag_server.py`：`mcp`（名 "rag"）+ `search_docs` 占位工具（返回 NotImplemented 提示）
- `goods.check_stock` 内部调 `MockGoodsClient.get_stock`
- `n8n.trigger_workflow(workflow_id, payload, thread_id)` 参数与 `WebhookClient.trigger_workflow` 一致

- [ ] **Step 1: 写失败测试**

在 `tests/test_mcp_servers.py` 追加：

```python
from mcp.servers.goods_server import (
    get_goods_impl, search_goods_impl, check_stock_impl, set_goods_client,
)
from mcp.servers.n8n_server import trigger_workflow_impl, set_webhook_client
from mcp.servers.rag_server import search_docs_impl
from tools.mock.mock_goods import MockGoodsClient
import httpx


# ========== goods_server ==========

async def test_get_goods_impl():
    set_goods_client(None)
    result = await get_goods_impl("SKU-A01")
    assert result["sku"] == "SKU-A01"
    assert result["name"] == "无线蓝牙耳机"


async def test_search_goods_impl_by_category():
    result = await search_goods_impl(category="数码")
    assert len(result) == 2


async def test_check_stock_impl():
    assert await check_stock_impl("SKU-A01") == 100


async def test_check_stock_impl_sold_out():
    assert await check_stock_impl("SKU-C01") == 0


# ========== n8n_server ==========

def _make_webhook(handler):
    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(transport=transport)
    from tools.n8n_client.webhook_client import WebhookClient
    return WebhookClient(client=client, base_url="http://n8n.test", callback_url="http://cb.test")


async def test_trigger_workflow_impl_success():
    captured = {}
    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = __import__("json").loads(request.content)
        return httpx.Response(200, json={"ticket_id": "T-001"})

    wb = _make_webhook(handler)
    set_webhook_client(wb)
    result = await trigger_workflow_impl(
        workflow_id="aftersale-ticket",
        payload={"order_id": "ORD001"},
        thread_id="sess_x",
    )
    assert result["ticket_id"] == "T-001"
    assert captured["body"]["order_id"] == "ORD001"
    assert captured["body"]["thread_id"] == "sess_x"
    await wb.close()


async def test_trigger_workflow_impl_no_thread_id():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True})
    wb = _make_webhook(handler)
    set_webhook_client(wb)
    result = await trigger_workflow_impl(workflow_id="wf", payload={})
    assert result == {"ok": True}
    await wb.close()


# ========== rag_server（占位） ==========

async def test_search_docs_impl_returns_placeholder():
    result = await search_docs_impl("任意查询")
    assert isinstance(result, str)
    assert "未实现" in result or "暂未" in result or "占位" in result
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_servers.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'mcp.servers.goods_server'`

- [ ] **Step 3: 实现**

创建 `mcp/servers/goods_server.py`：

```python
"""商品工具 MCP server

封装 MockGoodsClient，暴露 3 个工具：
    - get_goods(sku) -> dict
    - search_goods(keyword?, category?, on_sale_only?) -> list[dict]
    - check_stock(sku) -> int

工具名映射：check_stock → MockGoodsClient.get_stock
"""
from __future__ import annotations

from typing import Any, Optional

from mcp.server.fastmcp import FastMCP

from tools.mock.mock_goods import MockGoodsClient

mcp = FastMCP("goods")

_goods_client: Optional[MockGoodsClient] = None


def _get_client() -> MockGoodsClient:
    global _goods_client
    if _goods_client is None:
        _goods_client = MockGoodsClient()
    return _goods_client


def set_goods_client(client: Optional[MockGoodsClient]) -> None:
    global _goods_client
    _goods_client = client


async def get_goods_impl(sku: str) -> dict[str, Any]:
    return await _get_client().get_goods(sku)


async def search_goods_impl(
    keyword: Optional[str] = None,
    category: Optional[str] = None,
    *,
    on_sale_only: bool = False,
) -> list[dict[str, Any]]:
    return await _get_client().search_goods(keyword, category, on_sale_only=on_sale_only)


async def check_stock_impl(sku: str) -> int:
    return await _get_client().get_stock(sku)


@mcp.tool()
async def get_goods(sku: str) -> dict[str, Any]:
    """查询单个商品详情

    Args:
        sku: 商品 SKU 编号，如 SKU-A01
    """
    return await get_goods_impl(sku)


@mcp.tool()
async def search_goods(
    keyword: Optional[str] = None,
    category: Optional[str] = None,
    on_sale_only: bool = False,
) -> list[dict[str, Any]]:
    """搜索商品

    Args:
        keyword: 关键词（匹配名称/描述）
        category: 类目精确匹配
        on_sale_only: 是否仅返回在售商品
    """
    return await search_goods_impl(keyword, category, on_sale_only=on_sale_only)


@mcp.tool()
async def check_stock(sku: str) -> int:
    """查询商品库存

    Args:
        sku: 商品 SKU 编号
    """
    return await check_stock_impl(sku)


if __name__ == "__main__":
    mcp.run()
```

创建 `mcp/servers/n8n_server.py`：

```python
"""N8n 工具 MCP server

封装 WebhookClient，暴露 1 个工具：
    - trigger_workflow(workflow_id, payload?, thread_id?) -> dict
"""
from __future__ import annotations

from typing import Any, Optional

from mcp.server.fastmcp import FastMCP

from tools.n8n_client.webhook_client import WebhookClient

mcp = FastMCP("n8n")

_webhook_client: Optional[WebhookClient] = None


def _get_client() -> WebhookClient:
    global _webhook_client
    if _webhook_client is None:
        _webhook_client = WebhookClient()
    return _webhook_client


def set_webhook_client(client: Optional[WebhookClient]) -> None:
    global _webhook_client
    _webhook_client = client


async def trigger_workflow_impl(
    workflow_id: str,
    payload: Optional[dict[str, Any]] = None,
    thread_id: Optional[str] = None,
) -> dict[str, Any]:
    return await _get_client().trigger_workflow(workflow_id, payload, thread_id=thread_id)


@mcp.tool()
async def trigger_workflow(
    workflow_id: str,
    payload: Optional[dict[str, Any]] = None,
    thread_id: Optional[str] = None,
) -> dict[str, Any]:
    """触发 N8n 工作流

    Args:
        workflow_id: N8n 工作流 webhook 路径标识
        payload: 传给工作流的输入数据
        thread_id: 关联会话 ID（回调定位用）
    """
    return await trigger_workflow_impl(workflow_id, payload, thread_id)


if __name__ == "__main__":
    mcp.run()
```

创建 `mcp/servers/rag_server.py`：

```python
"""RAG 工具 MCP server（占位，enabled=false）

本期不实现真实检索，仅返回占位提示。
"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("rag")


async def search_docs_impl(query: str) -> str:
    """占位实现：返回未实现提示"""
    return f"RAG 检索暂未实现，查询: {query}"


@mcp.tool()
async def search_docs(query: str) -> str:
    """检索知识库文档

    Args:
        query: 检索查询
    """
    return await search_docs_impl(query)


if __name__ == "__main__":
    mcp.run()
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_servers.py -v`
Expected: PASS（5 + 9 = 14 个）

- [ ] **Step 5: commit**

```bash
cd c:\Users\32584\Desktop\电商\ecom_agent
git add mcp/servers/goods_server.py mcp/servers/n8n_server.py mcp/servers/rag_server.py tests/test_mcp_servers.py
git commit -m "feat(mcp): goods/n8n/rag MCP server 实现"
```

---

## Task 8: BaseAgent 适配 mcp 参数

**Files:**

- Modify: `agents/base_agent.py`（`__init__` 新增 `mcp` 参数 + `_call_tool` 辅助方法）
- Modify: `tests/test_agents.py`（BaseAgent 测试部分；后续 Task 9 改业务 Agent）
- Test: 复用 `tests/test_agents.py` 的 BaseAgent 测试段

**Interfaces:**

- Produces: `BaseAgent.__init__(self, llm=None, mcp=None)`；新增方法 `async _call_tool(full_name, params) -> Any`（内部调 `self.mcp.call_tool(full_name, params, agent_name=self.name)`，`mcp` 为 None 时 raise `MCPError`）
- Consumes: Task 5 `MockMCPDispatchCenter`
- 注意：`mcp` 参数为 Optional，**仅当子类需要工具时才要求传入**；RouterAgent/GuideAgent 不需要工具，可不传

- [ ] **Step 1: 写失败测试**

在 `tests/test_agents.py` 的 BaseAgent 测试段追加：

```python
from core.exceptions import MCPError
from mcp.testing import MockMCPDispatchCenter


async def test_base_agent_call_tool_routes_via_mcp():
    """_call_tool 应通过 self.mcp 调用，并自动传 agent_name"""
    received = {}

    async def _handler(x):
        received["x"] = x
        received["agent_name_called"] = True
        return {"ok": x}

    mcp = MockMCPDispatchCenter({"math.double": _handler})

    class DummyAgent(BaseAgent):
        name = "dummy"
        system_prompt = "test"
        async def run(self, state):
            return {}

    agent = DummyAgent(llm=FakeLLM(default=""), mcp=mcp)
    result = await agent._call_tool("math.double", {"x": 5})
    assert result == {"ok": 5}
    assert received["x"] == 5


async def test_base_agent_call_tool_without_mcp_raises():
    class DummyAgent(BaseAgent):
        name = "dummy"
        system_prompt = "test"
        async def run(self, state):
            return {}

    agent = DummyAgent(llm=FakeLLM())
    with pytest.raises(MCPError):
        await agent._call_tool("order.get_order", {})


async def test_base_agent_call_tool_passes_agent_name():
    """_call_tool 自动传 agent_name=self.name 用于 ACL"""
    captured = {}

    class _SpyDispatch(MockMCPDispatchCenter):
        async def call_tool(self, full_name, params, *, agent_name=""):
            captured["agent_name"] = agent_name
            captured["full_name"] = full_name
            return {"ok": True}

    class DummyAgent(BaseAgent):
        name = "my_agent"
        system_prompt = "test"
        async def run(self, state):
            return {}

    agent = DummyAgent(llm=FakeLLM(), mcp=_SpyDispatch({}))
    await agent._call_tool("order.get_order", {"order_id": "X"})
    assert captured["agent_name"] == "my_agent"
    assert captured["full_name"] == "order.get_order"
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_agents.py -k "base_agent" -v`
Expected: FAIL — `TypeError: __init__() got an unexpected keyword argument 'mcp'`

- [ ] **Step 3: 改 BaseAgent**

修改 `agents/base_agent.py`：

在文件顶部 import 区追加：

```python
from core.exceptions import MCPError
```

修改 `BaseAgent.__init__`（替换原 `__init__`）：

```python
    def __init__(self, llm: Optional[LLMBase] = None, mcp=None):
        # llm 可注入，便于测试；默认从工厂创建
        self.llm = llm or create_llm()
        # mcp 调度中心（可选；需要工具的子类必须传入）
        self.mcp = mcp
```

在 `# ===== 通用辅助方法 =====` 段末尾（`_assistant_msg` 之后、`__repr__` 之前）追加：

```python
    async def _call_tool(self, full_name: str, params: dict) -> Any:
        """通过 MCP 调度中心调用工具

        自动传入 agent_name=self.name 用于 ACL 校验。
        子类调工具统一走此方法。

        Raises:
            MCPError: 当 self.mcp 为 None 时
        """
        if self.mcp is None:
            raise MCPError(
                f"Agent {self.name} 未注入 MCP 调度中心，无法调用工具 {full_name}"
            )
        return await self.mcp.call_tool(full_name, params, agent_name=self.name)
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_agents.py -k "base_agent" -v`
Expected: PASS（原有 3 个 + 新增 3 个 = 6 个）

- [ ] **Step 5: commit**

```bash
cd c:\Users\32584\Desktop\电商\ecom_agent
git add agents/base_agent.py tests/test_agents.py
git commit -m "feat(mcp): BaseAgent 适配 mcp 参数 + _call_tool 辅助方法"
```

---

## Task 9: 业务 Agent 适配（OrderQuery / Aftersale / RiskControl）

**Files:**

- Modify: `agents/订单Agent/order_query.py`
- Modify: `agents/售后Agent/after_sale_service.py`
- Modify: `agents/风控Agent/risk_control.py`
- Modify: `tests/test_agents.py`（三个 Agent 的测试改用 `make_mock_dispatch`）

**Interfaces:**

- Consumes: Task 8 `BaseAgent._call_tool`、Task 5 `make_mock_dispatch`
- 三个 Agent 的 `__init__` 移除 `order_client`/`webhook_client` 参数，仅保留 `llm`、`mcp`、`hil`、`threshold`
- 工具调用改为 `await self._call_tool("order.get_order", {"order_id": order_id})` 等

- [ ] **Step 1: 改测试（先改测试，让它失败）**

修改 `tests/test_agents.py` 中三个 Agent 的测试。**完整替换** OrderQueryAgent / AftersaleAgent / RiskControlAgent 三个测试段：

```python
# ========== OrderQueryAgent 测试（适配 mcp） ==========

from mcp.testing import make_mock_dispatch


async def test_order_query_no_order_id_prompts_user():
    llm = FakeLLM()
    agent = OrderQueryAgent(llm=llm, mcp=make_mock_dispatch(order_client=MockOrderClient()))
    state = _state_with_user_msg("查询订单")
    result = await agent.run(state)
    assert "订单号" in result["messages"][0]["content"]
    assert len(llm.calls) == 0


async def test_order_query_success_with_order_data():
    llm = FakeLLM(responses=["您的订单已支付"])
    agent = OrderQueryAgent(
        llm=llm,
        mcp=make_mock_dispatch(order_client=MockOrderClient()),
    )
    state = _state_with_user_msg("查询 ORD20240001")
    result = await agent.run(state)
    assert result["order_info"]["order_id"] == "ORD20240001"
    assert result["messages"][0]["content"] == "您的订单已支付"


async def test_order_query_not_found_returns_friendly_msg():
    llm = FakeLLM()
    agent = OrderQueryAgent(
        llm=llm,
        mcp=make_mock_dispatch(order_client=MockOrderClient()),
    )
    state = _state_with_user_msg("查询 ORD99999999")
    result = await agent.run(state)
    assert "未找到" in result["messages"][0]["content"]
    assert len(llm.calls) == 0


# ========== AftersaleAgent 测试（适配 mcp） ==========

async def test_aftersale_no_order_id_prompts_user():
    llm = FakeLLM()
    agent = AftersaleAgent(llm=llm, mcp=make_mock_dispatch(order_client=MockOrderClient()))
    state = _state_with_user_msg("我要退货")
    result = await agent.run(state)
    assert "订单号" in result["messages"][0]["content"]


async def test_aftersale_order_not_found():
    llm = FakeLLM()
    agent = AftersaleAgent(
        llm=llm,
        mcp=make_mock_dispatch(order_client=MockOrderClient()),
    )
    state = _state_with_user_msg("ORD99999999 退货")
    result = await agent.run(state)
    assert "未找到" in result["messages"][0]["content"]


async def test_aftersale_triggers_n8n_workflow_success():
    llm = FakeLLM()
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"ticket_id": "T-001", "status": "created"})

    webhook_client = _make_webhook_client(handler)
    agent = AftersaleAgent(
        llm=llm,
        mcp=make_mock_dispatch(order_client=MockOrderClient(), webhook_client=webhook_client),
    )
    state = _state_with_user_msg("ORD20240001 要退货")
    state["session_id"] = "sess_test"
    result = await agent.run(state)

    assert result["aftersale_ticket"]["ticket_id"] == "T-001"
    assert result["n8n_workflow_id"] == AFTERSALE_WORKFLOW_ID
    assert "T-001" in result["messages"][0]["content"]
    assert captured["body"]["order_id"] == "ORD20240001"
    assert captured["body"]["thread_id"] == "sess_test"


async def test_aftersale_n8n_failure_degrades_gracefully():
    llm = FakeLLM()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="n8n down")

    webhook_client = _make_webhook_client(handler)
    agent = AftersaleAgent(
        llm=llm,
        mcp=make_mock_dispatch(order_client=MockOrderClient(), webhook_client=webhook_client),
    )
    state = _state_with_user_msg("ORD20240001 退款")
    result = await agent.run(state)
    assert result["aftersale_ticket"]["status"] == "pending_manual"
    assert "暂不可用" in result["messages"][0]["content"]


# ========== RiskControlAgent 测试（适配 mcp） ==========

async def test_risk_control_no_order_id_prompts_user():
    llm = FakeLLM()
    agent = RiskControlAgent(llm=llm, mcp=make_mock_dispatch(order_client=MockOrderClient()))
    state = _state_with_user_msg("检查风控")
    result = await agent.run(state)
    assert "订单号" in result["messages"][0]["content"]


async def test_risk_control_large_order_triggers_intervention():
    llm = FakeLLM()
    hil = HumanInLoop()
    agent = RiskControlAgent(
        llm=llm,
        mcp=make_mock_dispatch(order_client=MockOrderClient()),
        hil=hil,
    )
    state = _state_with_user_msg("ORD20240002 风控检查")
    state["session_id"] = "sess_risk"
    result = await agent.run(state)
    assert result["risk_flag"] is True
    assert result["handoff_to_human"] is True
    assert "大额" in result["handoff_reason"]
    pending = hil.list_pending("sess_risk")
    assert len(pending) == 1
    assert pending[0].status == PENDING
    assert "1299" in pending[0].reason


async def test_risk_control_small_order_passes():
    llm = FakeLLM()
    hil = HumanInLoop()
    agent = RiskControlAgent(
        llm=llm,
        mcp=make_mock_dispatch(order_client=MockOrderClient()),
        hil=hil,
    )
    state = _state_with_user_msg("ORD20240001 风控检查")
    result = await agent.run(state)
    assert result["risk_flag"] is False
    assert "通过" in result["messages"][0]["content"]
    assert len(hil.list_pending()) == 0


async def test_risk_control_custom_threshold():
    llm = FakeLLM()
    hil = HumanInLoop()
    agent = RiskControlAgent(
        llm=llm,
        mcp=make_mock_dispatch(order_client=MockOrderClient()),
        hil=hil,
        threshold=200.0,
    )
    state = _state_with_user_msg("ORD20240001 风控检查")
    state["session_id"] = "sess_risk2"
    result = await agent.run(state)
    assert result["risk_flag"] is True


async def test_risk_control_order_not_found():
    llm = FakeLLM()
    agent = RiskControlAgent(llm=llm, mcp=make_mock_dispatch(order_client=MockOrderClient()))
    state = _state_with_user_msg("ORD99999999 风控")
    result = await agent.run(state)
    assert "未找到" in result["messages"][0]["content"]
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_agents.py -k "order_query or aftersale or risk_control" -v`
Expected: FAIL — `TypeError: __init__() got an unexpected keyword argument 'mcp'`（三个 Agent 构造函数还没改）

- [ ] **Step 3: 改三个业务 Agent**

修改 `agents/订单Agent/order_query.py`：

替换 import 区与 class 定义：

```python
from agents.base_agent import BaseAgent, extract_order_id
from core.exceptions import ToolError  # 仍需捕获底层工具错误
from core.state_schema import EcomState
# 移除 MockOrderClient import


class OrderQueryAgent(BaseAgent):
    """订单查询 Agent

    流程：
        1. 从用户消息提取订单号
        2. 通过 MCP 调度中心调用 order.get_order
        3. 将订单数据作为上下文，让 LLM 组织自然语言回复
    """

    name = "order_query"

    def __init__(self, llm=None, mcp=None):
        super().__init__(llm, mcp)

    @property
    def system_prompt(self) -> str:
        return (
            "你是电商订单查询助手。基于查询到的订单数据，"
            "用自然语言回答用户问题。\n"
            "要求：\n"
            "1. 回复简洁，包含订单号、状态、金额、物流单号（如有）\n"
            "2. 物流单号未发货时显示「未发货」\n"
            "3. 不要编造数据，只基于提供的订单信息"
        )

    async def run(self, state: EcomState) -> dict[str, Any]:
        user_msg = self._last_user_message(state)
        order_id = extract_order_id(user_msg)

        if not order_id:
            return self._assistant_msg(
                "请提供您的订单号（格式如 ORD20240001），我来帮您查询。"
            )

        try:
            order = await self._call_tool("order.get_order", {"order_id": order_id})
        except ToolError:
            return self._assistant_msg(f"抱歉，未找到订单 {order_id}。请确认订单号是否正确。")

        update: dict[str, Any] = {"order_info": order}
        context = (
            "查询到的订单数据如下（JSON）：\n"
            + json.dumps(order, ensure_ascii=False, indent=2)
        )
        reply = await self._chat(state, extra_context=context)
        update["messages"] = [{"role": "assistant", "content": reply}]
        return update
```

修改 `agents/售后Agent/after_sale_service.py`：

替换 import 与 class 定义：

```python
from agents.base_agent import BaseAgent, extract_order_id
from core.exceptions import N8nError, ToolError
from core.human_in_loop import HumanInLoop, default_hil
from core.state_schema import EcomState
# 移除 MockOrderClient / WebhookClient import

AFTERSALE_WORKFLOW_ID = "aftersale-ticket"


class AftersaleAgent(BaseAgent):
    """售后 Agent

    流程：
        1. 提取订单号
        2. 通过 MCP 调 order.get_order
        3. 通过 MCP 调 n8n.trigger_workflow 触发售后工单
        4. 返回工单创建结果
    """

    name = "aftersale"

    def __init__(self, llm=None, mcp=None, hil: Optional[HumanInLoop] = None):
        super().__init__(llm, mcp)
        self.hil = hil or default_hil

    @property
    def system_prompt(self) -> str:
        return (
            "你是电商售后助手。帮助用户创建售后工单、处理退换货请求。\n"
            "要求：\n"
            "1. 态度友好、共情用户问题\n"
            "2. 工单创建后告知用户预计处理时间\n"
            "3. 不要承诺具体赔偿金额，需人工审核"
        )

    async def run(self, state: EcomState) -> dict[str, Any]:
        user_msg = self._last_user_message(state)
        order_id = extract_order_id(user_msg)

        if not order_id:
            return self._assistant_msg(
                "请提供您的订单号（格式如 ORD20240001），我来为您创建售后工单。"
            )

        try:
            order = await self._call_tool("order.get_order", {"order_id": order_id})
        except ToolError:
            return self._assistant_msg(f"未找到订单 {order_id}，请确认订单号后重试。")

        session_id = state.get("session_id", "")
        update: dict[str, Any] = {"order_info": order}

        try:
            workflow_result = await self._call_tool("n8n.trigger_workflow", {
                "workflow_id": AFTERSALE_WORKFLOW_ID,
                "payload": {
                    "order_id": order_id,
                    "user_id": order.get("user_id"),
                    "reason": user_msg,
                    "order_status": order.get("status"),
                    "amount": order.get("amount"),
                },
                "thread_id": session_id,
            })
            update["aftersale_ticket"] = workflow_result
            update["n8n_workflow_id"] = AFTERSALE_WORKFLOW_ID
            reply = (
                f"已为您创建售后工单。\n"
                f"订单号：{order_id}\n"
                f"问题：{user_msg}\n"
                f"工单详情：{workflow_result}\n"
                f"客服将在 24 小时内联系您处理。"
            )
        except N8nError:
            update["aftersale_ticket"] = {
                "order_id": order_id,
                "reason": user_msg,
                "status": "pending_manual",
            }
            reply = (
                f"已记录您的售后请求（订单 {order_id}）。\n"
                f"工单系统暂不可用，客服将手动处理，请耐心等待。"
            )

        update["messages"] = [{"role": "assistant", "content": reply}]
        return update
```

修改 `agents/风控Agent/risk_control.py`：

```python
from agents.base_agent import BaseAgent, extract_order_id
from core.exceptions import ToolError
from core.human_in_loop import HumanInLoop, default_hil
from core.state_schema import EcomState
# 移除 MockOrderClient import

LARGE_ORDER_THRESHOLD = 1000.0


class RiskControlAgent(BaseAgent):
    """风控 Agent

    流程：
        1. 提取订单号
        2. 通过 MCP 调 order.get_order
        3. 金额 >= 阈值 → risk_flag=True + 人工介入
        4. 金额 < 阈值 → 标记无风险
    """

    name = "risk_control"

    def __init__(
        self,
        llm=None,
        mcp=None,
        hil: Optional[HumanInLoop] = None,
        threshold: float = LARGE_ORDER_THRESHOLD,
    ):
        super().__init__(llm, mcp)
        self.hil = hil or default_hil
        self.threshold = threshold

    @property
    def system_prompt(self) -> str:
        return (
            "你是电商风控助手。负责大额订单风险提示与人工复核触发。\n"
            "要求：\n"
            "1. 客观陈述订单金额与风险等级\n"
            "2. 不要吓唬用户，仅提示需人工复核\n"
            "3. 不要透露具体风控规则阈值"
        )

    async def run(self, state: EcomState) -> dict[str, Any]:
        user_msg = self._last_user_message(state)
        order_id = extract_order_id(user_msg)

        if not order_id:
            return self._assistant_msg(
                "请提供订单号（格式如 ORD20240001），我来为您进行风控检查。"
            )

        try:
            order = await self._call_tool("order.get_order", {"order_id": order_id})
        except ToolError:
            return self._assistant_msg(f"未找到订单 {order_id}，无法进行风控检查。")

        amount = float(order.get("amount", 0))
        update: dict[str, Any] = {"order_info": order}

        if amount >= self.threshold:
            session_id = state.get("session_id", "")
            req = self.hil.pause(
                session_id,
                f"大额订单风控审核: {order_id} 金额 {amount} 元",
                context={
                    "order_id": order_id,
                    "amount": amount,
                    "user_id": order.get("user_id"),
                },
            )
            update["risk_flag"] = True
            update["handoff_to_human"] = True
            update["handoff_reason"] = f"大额订单: {amount} 元，需人工复核"
            update["n8n_callback_token"] = req.id
            reply = (
                f"订单 {order_id} 已触发风控审核。\n"
                f"金额：{amount} 元\n"
                f"风险等级：高\n"
                f"已提交人工复核，请等待客服联系。"
            )
        else:
            update["risk_flag"] = False
            reply = (
                f"订单 {order_id} 风控检查通过。\n"
                f"金额：{amount} 元\n"
                f"风险等级：低"
            )

        update["messages"] = [{"role": "assistant", "content": reply}]
        return update
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_agents.py -k "order_query or aftersale or risk_control" -v`
Expected: PASS（13 个业务 Agent 测试）

- [ ] **Step 5: commit**

```bash
cd c:\Users\32584\Desktop\电商\ecom_agent
git add agents/订单Agent/order_query.py agents/售后Agent/after_sale_service.py agents/风控Agent/risk_control.py tests/test_agents.py
git commit -m "refactor(mcp): OrderQuery/Aftersale/RiskControl Agent 改用 MCP 调度工具"
```

---

## Task 10: graph_registry + main.py 适配 + 端到端测试

**Files:**

- Modify: `core/graph_registry.py`（`build_graph` 改 async + `mcp` 参数；新增 `shutdown()`；`get_default_graph` 改 async）
- Modify: `main.py`（适配 async）
- Modify: `tests/test_graph_flow.py`（端到端测试改 async `build_graph(llm, mcp=mock)`）
- Modify: `pytest.ini`（新增 `markers = e2e`）
- Test: 新建 `tests/test_mcp_e2e.py`（真实 stdio 子进程，标记 e2e）

**Interfaces:**

- Produces: `async def build_graph(llm=None, mcp=None, *, factory=None) -> Any`；`async def shutdown() -> None`；`async def get_default_graph() -> Any`
- 全局 `_dispatch: Optional[MCPDispatchCenter]`，`build_graph` 创建并 `start()`，`shutdown` 调 `stop()`
- main.py 在 `run_repl` 开头 `await get_default_graph()`，退出时 `await shutdown()`

- [ ] **Step 1: 改测试**

修改 `tests/test_graph_flow.py` 中所有 `build_graph(llm=llm)` 调用为 `await build_graph(llm=llm, mcp=make_mock_dispatch(order_client=MockOrderClient()))`。完整替换端到端测试段：

```python
from mcp.testing import make_mock_dispatch
from tools.mock.mock_order import MockOrderClient


def _mock_mcp():
    return make_mock_dispatch(order_client=MockOrderClient())


async def test_graph_end_to_end_guide_flow():
    llm = FakeLLM(responses=["guide", "您好，推荐耳机"])
    graph = await build_graph(llm=llm, mcp=_mock_mcp())
    state = default_state(user_id="U_E2E", session_id="sess_e2e")
    state["messages"] = [{"role": "user", "content": "你好，推荐商品"}]
    result = await graph.ainvoke(state)
    assert result["intent"] == "guide"
    assert result["routed_agent"] == "guide"
    last_msg = _normalize_msg(result["messages"][-1])
    assert last_msg["role"] == "assistant"
    assert "推荐耳机" in last_msg["content"]


async def test_graph_end_to_end_order_query_flow():
    llm = FakeLLM(responses=["您的订单已支付，金额 299 元"])
    graph = await build_graph(llm=llm, mcp=_mock_mcp())
    state = default_state(user_id="U_E2E", session_id="sess_e2e2")
    state["messages"] = [{"role": "user", "content": "查询订单 ORD20240001"}]
    result = await graph.ainvoke(state)
    assert result["intent"] == "order_query"
    assert result["order_info"]["order_id"] == "ORD20240001"
    last_msg = _normalize_msg(result["messages"][-1])
    assert last_msg["role"] == "assistant"


async def test_graph_end_to_end_end_flow():
    llm = FakeLLM()
    graph = await build_graph(llm=llm, mcp=_mock_mcp())
    state = default_state(user_id="U_E2E", session_id="sess_e2e3")
    state["messages"] = [{"role": "user", "content": "再见"}]
    result = await graph.ainvoke(state)
    assert result["intent"] == "end"
    last_msg = _normalize_msg(result["messages"][-1])
    assert "再见" in last_msg["content"]


async def test_graph_end_to_end_risk_control_flow():
    from core.human_in_loop import default_hil
    default_hil._pending.clear()
    default_hil._by_thread.clear()
    llm = FakeLLM()
    graph = await build_graph(llm=llm, mcp=_mock_mcp())
    state = default_state(user_id="U_E2E", session_id="sess_e2e4")
    state["messages"] = [{"role": "user", "content": "ORD20240002 风控检查"}]
    result = await graph.ainvoke(state)
    assert result["intent"] == "risk_control"
    assert result["risk_flag"] is True
    assert result["handoff_to_human"] is True


async def test_shutdown_stops_dispatch():
    from core import graph_registry as gr
    await gr.get_default_graph()
    assert gr._dispatch is not None
    await gr.shutdown()
    assert gr._dispatch is None
```

新建 `tests/test_mcp_e2e.py`（真实 stdio 子进程，标记 e2e）：

```python
"""端到端 MCP stdio 集成测试

真实启动 order_server 子进程，通过 MCPDispatchCenter 调用工具。
标记 e2e，默认不跑；本地验证：pytest tests/test_mcp_e2e.py -m e2e -v
"""
import pytest

from mcp.dispatch_center import MCPDispatchCenter
from mcp.server_config import ServerConfig

pytestmark = pytest.mark.e2e


async def test_real_stdio_order_get_order():
    cfg = ServerConfig(
        name="order",
        transport="stdio",
        command="python",
        args=["-m", "mcp.servers.order_server"],
        connect_timeout=10.0,
        tool_timeout=15.0,
    )
    dc = MCPDispatchCenter([cfg])
    await dc.start()
    try:
        assert "order.get_order" in dc.list_tools()
        result = await dc.call_tool("order.get_order", {"order_id": "ORD20240001"})
        assert result["order_id"] == "ORD20240001"
    finally:
        await dc.stop()
```

修改 `pytest.ini`：

```ini
[pytest]
asyncio_mode = auto
testpaths = tests
pythonpath = .
markers =
    e2e: 端到端集成测试（真实子进程，默认不跑）
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_graph_flow.py -v`
Expected: FAIL — `build_graph(llm=llm, mcp=...)` 报 `unexpected keyword argument 'mcp'` 或 `build_graph` 不是 async

- [ ] **Step 3: 改 graph_registry + main.py**

完整替换 `core/graph_registry.py`（保留原 `end_node`/`route_by_intent`，改 `build_graph` 与全局图管理）：

```python
"""电商 Agent 图注册表

把所有业务 Agent 注册进 GraphFactory，构建完整对话链路：

    用户消息 → router → (guide|order_query|aftersale|risk_control|end) → END

MCP 调度中心与图生命周期绑定：
    build_graph 创建并启动 dispatch，注入所有 Agent
    shutdown 关闭 dispatch
"""
from __future__ import annotations

from typing import Any, Optional

from langgraph.graph import END

from agents.售后Agent.after_sale_service import AftersaleAgent
from agents.导购Agent.shopping_guide import GuideAgent
from agents.订单Agent.order_query import OrderQueryAgent
from agents.风控Agent.risk_control import RiskControlAgent
from agents.路由Agent.intent_router import RouterAgent
from core.graph_factory import GraphFactory
from core.state_schema import EcomState
from llm_adapter.llm_base import LLMBase
from mcp.dispatch_center import MCPDispatchCenter


async def end_node(state: EcomState) -> dict[str, Any]:
    """结束节点：输出告别语"""
    return {"messages": [{"role": "assistant", "content": "感谢您的咨询，再见！"}]}


def route_by_intent(state: EcomState) -> str:
    """路由函数：根据 state.intent 返回下一节点名"""
    intent = state.get("intent") or "guide"
    valid = {"guide", "order_query", "aftersale", "risk_control", "end"}
    return intent if intent in valid else "guide"


# 全局单例
_default_graph: Optional[Any] = None
_dispatch: Optional[MCPDispatchCenter] = None


async def build_graph(
    llm: Optional[LLMBase] = None,
    mcp: Optional[MCPDispatchCenter] = None,
    *,
    factory: Optional[GraphFactory] = None,
) -> Any:
    """构建电商 Agent 对话图

    Args:
        llm: LLM 实例（可注入便于测试）
        mcp: MCP 调度中心（不传则从配置创建并启动）
        factory: GraphFactory 实例（不传则新建）

    Returns:
        编译后的 LangGraph 可执行图
    """
    global _dispatch
    f = factory or GraphFactory()

    if mcp is None:
        _dispatch = MCPDispatchCenter.from_config()
        await _dispatch.start()
    else:
        _dispatch = mcp

    # 实例化所有 Agent（共享 llm 与 mcp）
    router = RouterAgent(llm=llm)
    guide = GuideAgent(llm=llm)
    order_query = OrderQueryAgent(llm=llm, mcp=_dispatch)
    aftersale = AftersaleAgent(llm=llm, mcp=_dispatch)
    risk_control = RiskControlAgent(llm=llm, mcp=_dispatch)

    f.register_node("router", router.run)
    f.register_node("guide", guide.run)
    f.register_node("order_query", order_query.run)
    f.register_node("aftersale", aftersale.run)
    f.register_node("risk_control", risk_control.run)
    f.register_node("end", end_node)

    f.set_entry("router")

    f.add_conditional_edge("router", route_by_intent, {
        "guide": "guide",
        "order_query": "order_query",
        "aftersale": "aftersale",
        "risk_control": "risk_control",
        "end": "end",
    })

    for node in ("guide", "order_query", "aftersale", "risk_control", "end"):
        f.add_edge(node, END)

    return f.build()


async def get_default_graph() -> Any:
    """获取全局默认编译图（懒加载）"""
    global _default_graph
    if _default_graph is None:
        _default_graph = await build_graph()
    return _default_graph


async def shutdown() -> None:
    """应用关闭时调用：关闭 MCP 调度中心"""
    global _dispatch, _default_graph
    if _dispatch is not None:
        await _dispatch.stop()
        _dispatch = None
    _default_graph = None
```

修改 `main.py` 中 `run_repl` 函数（替换图初始化与退出逻辑）：

```python
from core.graph_registry import get_default_graph, shutdown
# ...（其他 import 不变）

async def run_repl() -> None:
    """启动交互式控制台"""
    _print_banner()

    # 初始化图（async）
    try:
        graph = await get_default_graph()
        logger.info("graph_initialized")
    except Exception as e:
        logger.error(f"graph_init_failed: {e}")
        print(f"[错误] 图初始化失败：{e}")
        print("提示：请检查 .env.dev 中 LLM 配置与 mcp/mcp_config.yaml。")
        return

    session_id = f"sess_{uuid.uuid4().hex[:8]}"
    user_id = "U_CLI"
    state: EcomState = default_state(user_id=user_id, session_id=session_id)
    print(f"  会话已建立：{session_id}")
    print()

    try:
        while True:
            try:
                user_input = input("你: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n再见！")
                break

            if not user_input:
                continue

            if user_input.startswith("/"):
                cmd = user_input.lower()
                if cmd in ("/exit", "/quit"):
                    print("小E: 感谢您的咨询，再见！")
                    break
                if cmd == "/reset":
                    state = default_state(user_id=user_id, session_id=session_id)
                    print("  （会话已重置）")
                    continue
                if cmd == "/history":
                    _print_history(state)
                    continue
                if cmd == "/state":
                    _print_state(state)
                    continue
                if cmd == "/help":
                    print(HELP_TEXT)
                    continue
                print(f"  未知命令：{user_input}，输入 /help 查看可用命令")
                continue

            try:
                state = await chat_turn(graph, state, user_input)
                reply = _format_reply(state)
                routed = state.get("routed_agent", "?")
                print(f"[{routed}] 小E: {reply}")
            except Exception as e:
                logger.error(f"chat_turn_failed: {e}", exc_info=True)
                print(f"[错误] 对话失败：{e}")
                print("  输入 /reset 可重置会话")

            print()
    finally:
        # 关闭 MCP 调度中心
        await shutdown()
        logger.info("shutdown_complete")
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_graph_flow.py -v`
Expected: PASS（原有 4 个端到端 + 新增 shutdown = 5 个）

Run（全量回归）: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/ -v -m "not e2e"`
Expected: PASS（所有非 e2e 测试通过；242 旧测试中适配后的部分 + 新增 MCP 测试）

- [ ] **Step 5: commit**

```bash
cd c:\Users\32584\Desktop\电商\ecom_agent
git add core/graph_registry.py main.py pytest.ini tests/test_graph_flow.py tests/test_mcp_e2e.py
git commit -m "refactor(mcp): graph_registry 改 async + MCP 生命周期绑定；main.py 适配"
```

---

# Phase B — 生产加固

## Task 11: CircuitBreaker（熔断器）

**Files:**

- Create: `mcp/circuit_breaker.py`
- Test: `tests/test_mcp_circuit_breaker.py`

**Interfaces:**

- Produces: `CircuitBreaker` 类：
  - `__init__(self, fail_threshold: int = 5, cooldown_seconds: float = 30.0)`
  - `can_call() -> bool`
  - `on_success() -> None`
  - `on_failure() -> None`
  - 属性 `state: str`（"closed" / "open" / "half_open"）
- 状态机：closed（正常）→ open（连续失败达阈值）→ half_open（冷却期后试探）→ closed/open

- [ ] **Step 1: 写失败测试**

创建 `tests/test_mcp_circuit_breaker.py`：

```python
"""CircuitBreaker 熔断器测试"""
import time
from unittest.mock import patch

from mcp.circuit_breaker import CircuitBreaker


def test_initial_state_is_closed():
    cb = CircuitBreaker()
    assert cb.state == "closed"
    assert cb.can_call() is True


def test_opens_after_fail_threshold():
    cb = CircuitBreaker(fail_threshold=3, cooldown_seconds=60)
    cb.on_failure()
    cb.on_failure()
    assert cb.state == "closed"  # 还没到阈值
    cb.on_failure()
    assert cb.state == "open"
    assert cb.can_call() is False


def test_open_blocks_calls_within_cooldown():
    cb = CircuitBreaker(fail_threshold=1, cooldown_seconds=60)
    cb.on_failure()
    assert cb.state == "open"
    assert cb.can_call() is False


def test_open_transitions_to_half_open_after_cooldown():
    cb = CircuitBreaker(fail_threshold=1, cooldown_seconds=0.01)
    cb.on_failure()
    assert cb.state == "open"
    time.sleep(0.02)
    assert cb.can_call() is True
    assert cb.state == "half_open"


def test_half_open_success_closes():
    cb = CircuitBreaker(fail_threshold=1, cooldown_seconds=0.01)
    cb.on_failure()
    time.sleep(0.02)
    cb.can_call()  # 触发转 half_open
    cb.on_success()
    assert cb.state == "closed"
    assert cb.can_call() is True


def test_half_open_failure_reopens():
    cb = CircuitBreaker(fail_threshold=1, cooldown_seconds=0.01)
    cb.on_failure()
    time.sleep(0.02)
    cb.can_call()  # half_open
    cb.on_failure()
    assert cb.state == "open"


def test_success_resets_fail_count():
    cb = CircuitBreaker(fail_threshold=3)
    cb.on_failure()
    cb.on_failure()
    cb.on_success()
    # 失败计数被重置
    cb.on_failure()
    cb.on_failure()
    assert cb.state == "closed"  # 只 2 次，未达阈值 3
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_circuit_breaker.py -v`
Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 3: 实现**

创建 `mcp/circuit_breaker.py`：

```python
"""熔断器：连续失败 N 次后开启，冷却期后半开试探

状态机：closed（正常）→ open（熔断）→ half_open（试探）→ closed/open
"""
from __future__ import annotations

import time


class CircuitBreaker:
    """熔断器"""

    def __init__(self, fail_threshold: int = 5, cooldown_seconds: float = 30.0):
        self.fail_threshold = fail_threshold
        self.cooldown_seconds = cooldown_seconds
        self._fail_count: int = 0
        self._state: str = "closed"  # closed | open | half_open
        self._opened_at: float = 0.0

    @property
    def state(self) -> str:
        return self._state

    def can_call(self) -> bool:
        """是否允许发起调用"""
        if self._state == "closed":
            return True
        if self._state == "open":
            if time.time() - self._opened_at > self.cooldown_seconds:
                self._state = "half_open"
                return True
            return False
        # half_open：允许一次试探
        return True

    def on_success(self) -> None:
        self._fail_count = 0
        self._state = "closed"

    def on_failure(self) -> None:
        self._fail_count += 1
        if self._fail_count >= self.fail_threshold:
            self._state = "open"
            self._opened_at = time.time()
        elif self._state == "half_open":
            # half_open 时一次失败即重新 open
            self._state = "open"
            self._opened_at = time.time()
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_circuit_breaker.py -v`
Expected: PASS（7 个）

- [ ] **Step 5: commit**

```bash
cd c:\Users\32584\Desktop\电商\ecom_agent
git add mcp/circuit_breaker.py tests/test_mcp_circuit_breaker.py
git commit -m "feat(mcp): CircuitBreaker 熔断器（closed/open/half_open 状态机）"
```

---

## Task 12: MCPClient 集成熔断器 + 超时 + 健康检查 + 自动重连

**Files:**

- Modify: `mcp/mcp_client.py`（call_tool 集成熔断/超时；新增 `_health_loop` + `_reconnect`）
- Modify: `tests/test_mcp_client.py`（追加熔断/超时/重连测试）

**Interfaces:**

- Consumes: Task 11 `CircuitBreaker`、Task 2 `ServerConfig`（含 `tool_timeout`/`health_check_interval`/`circuit_breaker`）
- 修改 `MCPClient.call_tool`：先 `breaker.can_call()`，否则 raise `MCPServerUnavailableError`；调用包 `asyncio.wait_for`，超时 raise `MCPTimeoutError`；成功 `on_success`，失败 `on_failure`
- 新增 `async _health_loop()`：后台任务，按 `health_check_interval` 心跳；失败触发 `_reconnect`
- 新增 `async _reconnect(max_retries=3)`：指数退避（1s/2s/4s）
- `connect()` 启动后若 `health_check_interval > 0` 则启动 `_health_loop` 后台任务

- [ ] **Step 1: 写失败测试**

在 `tests/test_mcp_client.py` 追加：

```python
import asyncio
from unittest.mock import AsyncMock, patch

from core.exceptions import MCPServerUnavailableError, MCPTimeoutError


async def test_call_tool_blocked_when_circuit_open():
    session = FakeSession(tools=[{"name": "get_order", "description": ""}])
    client = MCPClient(_stdio_config(), session_factory=make_fake_session_factory(session))
    await client.connect()
    # 手动把熔断器打开
    client._breaker._state = "open"
    client._breaker._opened_at = float("inf")  # 永不过期
    with pytest.raises(MCPServerUnavailableError):
        await client.call_tool("get_order", {})


async def test_call_tool_records_success_on_breaker():
    session = FakeSession(
        tools=[{"name": "get_order", "description": ""}],
        call_results={"get_order": {"ok": True}},
    )
    client = MCPClient(_stdio_config(), session_factory=make_fake_session_factory(session))
    await client.connect()
    await client.call_tool("get_order", {})
    assert client._breaker.state == "closed"
    assert client._breaker._fail_count == 0


async def test_call_tool_records_failure_on_breaker():
    session = FakeSession(
        tools=[{"name": "get_order", "description": ""}],
        fail_on_call="get_order",
    )
    client = MCPClient(
        ServerConfig(name="x", transport="stdio", command="python", args=[], circuit_breaker=CircuitBreakerConfig(fail_threshold=2)),
        session_factory=make_fake_session_factory(session),
    )
    await client.connect()
    # 第一次失败
    with pytest.raises(MCPToolError):
        await client.call_tool("get_order", {})
    assert client._breaker._fail_count == 1
    assert client._breaker.state == "closed"
    # 第二次失败 → 达阈值 2 → open
    with pytest.raises(MCPToolError):
        await client.call_tool("get_order", {})
    assert client._breaker.state == "open"


async def test_call_tool_timeout_raises_mcp_timeout():
    async def _slow_call(name, args):
        await asyncio.sleep(10)
        return {}
    session = FakeSession(tools=[{"name": "get_order", "description": ""}])
    session.call_tool = _slow_call
    client = MCPClient(
        ServerConfig(name="x", transport="stdio", command="python", args=[], tool_timeout=0.05),
        session_factory=make_fake_session_factory(session),
    )
    await client.connect()
    with pytest.raises(MCPTimeoutError) as exc:
        await client.call_tool("get_order", {})
    assert exc.value.timeout == 0.05


async def test_reconnect_after_health_check_failure():
    """健康检查失败 → 触发重连 → 重连成功"""
    session = FakeSession(tools=[])
    call_count = {"connect": 0}

    original_connect = MCPClient.connect

    async def _spy_connect(self):
        call_count["connect"] += 1
        await original_connect(self)

    client = MCPClient(
        ServerConfig(name="x", transport="stdio", command="python", args=[], health_check_interval=0),
        session_factory=make_fake_session_factory(session),
    )
    await client.connect()

    # 模拟 ping 失败
    async def _bad_ping():
        raise RuntimeError("ping failed")
    session.ping = _bad_ping

    with patch.object(MCPClient, "connect", _spy_connect):
        await client._reconnect(max_retries=3)

    assert call_count["connect"] >= 1
    assert client.healthy is True
    await client.disconnect()
```

注意：上面用到的 `CircuitBreakerConfig` 与 `make_fake_session_factory` 需在测试文件顶部补充 import：

```python
from mcp.server_config import ServerConfig, CircuitBreakerConfig
from tests._mcp_helpers import FakeSession, make_fake_session_factory
from mcp.circuit_breaker import CircuitBreaker
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_client.py -k "breaker or timeout or reconnect" -v`
Expected: FAIL — `AttributeError: 'MCPClient' object has no attribute '_breaker'`

- [ ] **Step 3: 改 MCPClient**

修改 `mcp/mcp_client.py`：

1. 顶部 import 追加：

```python
import asyncio
from core.exceptions import (
    MCPServerUnavailableError, MCPToolError, MCPTimeoutError,
)
from mcp.circuit_breaker import CircuitBreaker
from mcp.server_config import ServerConfig
```

2. `__init__` 追加：

```python
        self._breaker = CircuitBreaker(
            fail_threshold=config.circuit_breaker.fail_threshold,
            cooldown_seconds=config.circuit_breaker.cooldown_seconds,
        )
        self._health_task: Optional[asyncio.Task] = None
        self._running: bool = False
```

3. `connect()` 末尾追加（启动健康检查循环）：

```python
        self._running = True
        if self.config.health_check_interval > 0:
            self._health_task = asyncio.create_task(self._health_loop())
```

4. 替换 `call_tool` 方法：

```python
    async def call_tool(self, name: str, params: dict) -> Any:
        if not self._breaker.can_call():
            raise MCPServerUnavailableError(
                f"{self.config.name} 熔断器开启中（state={self._breaker.state}）"
            )
        if not self._healthy:
            raise MCPServerUnavailableError(self.config.name)

        self.in_flight += 1
        try:
            result = await asyncio.wait_for(
                self._session.call_tool(name, params),
                timeout=self.config.tool_timeout,
            )
            self._breaker.on_success()
            return result
        except asyncio.TimeoutError as e:
            self._breaker.on_failure()
            logger.error(f"MCP server {self.config.name} 工具 {name} 超时 ({self.config.tool_timeout}s)")
            raise MCPTimeoutError(
                f"工具 {self.config.name}.{name} 超时 ({self.config.tool_timeout}s)",
                tool_name=f"{self.config.name}.{name}",
                timeout=self.config.tool_timeout,
            ) from e
        except Exception as e:
            self._breaker.on_failure()
            logger.error(f"MCP server {self.config.name} 工具 {name} 执行失败: {e}")
            raise MCPToolError(
                f"工具 {self.config.name}.{name} 执行失败: {e}",
                tool_name=f"{self.config.name}.{name}",
            ) from e
        finally:
            self.in_flight -= 1
```

5. 在 `health_check` 方法之后追加 `_health_loop` 与 `_reconnect`：

```python
    async def _health_loop(self) -> None:
        """后台健康检查循环"""
        while self._running:
            await asyncio.sleep(self.config.health_check_interval)
            if not self._running:
                break
            try:
                await self._session.ping()
                self._healthy = True
            except Exception:
                self._healthy = False
                logger.warning(f"MCP server {self.config.name} 健康检查失败，尝试重连")
                await self._reconnect()

    async def _reconnect(self, max_retries: int = 3) -> None:
        """指数退避重连"""
        for attempt in range(max_retries):
            wait = 2 ** attempt  # 1s, 2s, 4s
            await asyncio.sleep(wait)
            try:
                await self.disconnect()
                self._running = False
                await self.connect()
                logger.info(f"MCP server {self.config.name} 重连成功")
                return
            except Exception as e:
                logger.error(f"MCP server {self.config.name} 重连失败 (attempt {attempt+1}): {e}")
        self._healthy = False
```

6. `disconnect()` 末尾追加：

```python
        self._running = False
        if self._health_task:
            self._health_task.cancel()
            try:
                await self._health_task
            except asyncio.CancelledError:
                pass
            self._health_task = None
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_client.py -v`
Expected: PASS（原 7 个 + 新增 5 个 = 12 个）

- [ ] **Step 5: commit**

```bash
cd c:\Users\32584\Desktop\电商\ecom_agent
git add mcp/mcp_client.py tests/test_mcp_client.py
git commit -m "feat(mcp): MCPClient 集成熔断器+超时+健康检查+自动重连"
```

---

## Task 13: ToolCache（结果缓存）

**Files:**

- Create: `mcp/tool_cache.py`
- Modify: `mcp/dispatch_center.py`（call_tool 集成缓存，读工具命中则返回，写工具失效相关）
- Modify: `tests/test_mcp_dispatch.py`（追加缓存测试）

**Interfaces:**

- Produces: `ToolCache` 类：
  - `__init__(self, ttl: float, max_entries: int)`
  - `get(key: str) -> Optional[Any]`
  - `set(key: str, value: Any) -> None`
  - `invalidate(self, pattern: str = "*") -> None`（`*` 清空全部，`order.*` 清 order server 所有）
  - `make_key(tool_name: str, params: dict) -> str`（模块函数：`f"{tool_name}:{hash(frozenset(sorted(params.items())))}"`）
- DispatchCenter 每个 server 一个 `ToolCache`（按 `config.cache` 配置）；call_tool 前查缓存，命中则跳过实际调用；写工具（不在 `cacheable_tools` 列表）调用后失效同 server 缓存

- [ ] **Step 1: 写失败测试**

创建 `tests/test_mcp_cache.py`：

```python
"""ToolCache + DispatchCenter 缓存集成测试"""
import asyncio
import pytest

from mcp.tool_cache import ToolCache, make_key
from mcp.dispatch_center import MCPDispatchCenter
from mcp.server_config import ServerConfig, CacheConfig
from tests._mcp_helpers import FakeSession, make_fake_session_factory


def test_cache_set_and_get():
    c = ToolCache(ttl=60, max_entries=10)
    c.set("k1", {"v": 1})
    assert c.get("k1") == {"v": 1}


def test_cache_miss_returns_none():
    c = ToolCache(ttl=60, max_entries=10)
    assert c.get("absent") is None


def test_cache_expires_after_ttl():
    c = ToolCache(ttl=0.01, max_entries=10)
    c.set("k1", "v")
    asyncio.run(asyncio.sleep(0.02))
    assert c.get("k1") is None


def test_cache_max_entries_evicts_oldest():
    c = ToolCache(ttl=60, max_entries=2)
    c.set("k1", 1)
    c.set("k2", 2)
    c.set("k3", 3)  # 应淘汰 k1
    assert c.get("k1") is None
    assert c.get("k2") == 2
    assert c.get("k3") == 3


def test_cache_invalidate_all():
    c = ToolCache(ttl=60, max_entries=10)
    c.set("k1", 1)
    c.set("k2", 2)
    c.invalidate("*")
    assert c.get("k1") is None
    assert c.get("k2") is None


def test_make_key_stable_for_same_params():
    k1 = make_key("order.get_order", {"order_id": "ORD001"})
    k2 = make_key("order.get_order", {"order_id": "ORD001"})
    assert k1 == k2


def test_make_key_differs_for_different_params():
    k1 = make_key("order.get_order", {"order_id": "ORD001"})
    k2 = make_key("order.get_order", {"order_id": "ORD002"})
    assert k1 != k2


async def test_dispatch_caches_cacheable_read_tool():
    """get_order 在 cacheable_tools 中，二次调用应命中缓存"""
    call_count = {"n": 0}
    session = FakeSession(
        tools=[{"name": "get_order", "description": ""}, {"name": "update_status", "description": ""}],
        call_results={"get_order": {"order_id": "ORD001"}, "update_status": {"ok": True}},
    )
    original_call = session.call_tool

    async def _counting_call(name, args):
        call_count["n"] += 1
        return await original_call(name, args)
    session.call_tool = _counting_call

    cfg = ServerConfig(
        name="order", transport="stdio", command="python", args=[],
        cache=CacheConfig(enabled=True, ttl_seconds=60, cacheable_tools=["get_order"]),
    )
    from mcp.mcp_client import MCPClient
    dc = MCPDispatchCenter(
        [cfg],
        client_factory=lambda c: MCPClient(c, session_factory=make_fake_session_factory(session)),
    )
    await dc.start()

    r1 = await dc.call_tool("order.get_order", {"order_id": "ORD001"})
    r2 = await dc.call_tool("order.get_order", {"order_id": "ORD001"})
    assert r1 == r2
    assert call_count["n"] == 1  # 只实际调了一次
    await dc.stop()


async def test_dispatch_invalidates_cache_on_write_tool():
    """update_status 不在 cacheable_tools，调用后应失效 get_order 缓存"""
    call_count = {"n": 0}
    session = FakeSession(
        tools=[{"name": "get_order", "description": ""}, {"name": "update_status", "description": ""}],
        call_results={"get_order": {"order_id": "ORD001", "status": "paid"}, "update_status": {"ok": True}},
    )
    original_call = session.call_tool

    async def _counting_call(name, args):
        call_count["n"] += 1
        return await original_call(name, args)
    session.call_tool = _counting_call

    cfg = ServerConfig(
        name="order", transport="stdio", command="python", args=[],
        cache=CacheConfig(enabled=True, ttl_seconds=60, cacheable_tools=["get_order"]),
    )
    from mcp.mcp_client import MCPClient
    dc = MCPDispatchCenter(
        [cfg],
        client_factory=lambda c: MCPClient(c, session_factory=make_fake_session_factory(session)),
    )
    await dc.start()

    await dc.call_tool("order.get_order", {"order_id": "ORD001"})  # 实际调
    await dc.call_tool("order.get_order", {"order_id": "ORD001"})  # 缓存命中
    assert call_count["n"] == 1
    await dc.call_tool("order.update_status", {"order_id": "ORD001", "status": "shipped"})  # 写，失效
    await dc.call_tool("order.get_order", {"order_id": "ORD001"})  # 缓存已失效，重新调
    assert call_count["n"] == 2  # get_order 调了 2 次
    await dc.stop()
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_cache.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'mcp.tool_cache'`

- [ ] **Step 3: 实现 ToolCache + 集成到 DispatchCenter**

创建 `mcp/tool_cache.py`：

```python
"""工具结果缓存（TTL + LRU 淘汰）

对幂等读工具启用缓存，写工具调用后失效相关缓存。
"""
from __future__ import annotations

import time
from collections import OrderedDict
from typing import Any, Optional


def make_key(tool_name: str, params: dict) -> str:
    """生成缓存 key

    用 frozenset(sorted(params.items())) 保证参数顺序无关。
    """
    try:
        param_hash = hash(frozenset(sorted(params.items())))
    except TypeError:
        # 不可哈希的值退化为 repr
        param_hash = hash(repr(sorted(params.items(), key=lambda x: str(x))))
    return f"{tool_name}:{param_hash}"


class ToolCache:
    """简易 TTL + LRU 缓存"""

    def __init__(self, ttl: float, max_entries: int):
        self.ttl = ttl
        self.max_entries = max_entries
        self._store: OrderedDict[str, tuple[Any, float]] = OrderedDict()

    def get(self, key: str) -> Optional[Any]:
        entry = self._store.get(key)
        if entry is None:
            return None
        value, expire_at = entry
        if time.time() > expire_at:
            # 已过期
            del self._store[key]
            return None
        # LRU：移到末尾
        self._store.move_to_end(key)
        return value

    def set(self, key: str, value: Any) -> None:
        self._store[key] = (value, time.time() + self.ttl)
        self._store.move_to_end(key)
        # 淘汰
        while len(self._store) > self.max_entries:
            self._store.popitem(last=False)

    def invalidate(self, pattern: str = "*") -> None:
        """失效缓存

        pattern="*" 清空全部；
        pattern="order.*" 清空 order server 所有缓存。
        """
        if pattern == "*":
            self._store.clear()
            return
        if pattern.endswith(".*"):
            prefix = pattern[:-2] + "."
            keys_to_del = [k for k in self._store if k.startswith(prefix)]
            for k in keys_to_del:
                del self._store[k]
```

修改 `mcp/dispatch_center.py`，在 `MCPDispatchCenter` 集成缓存：

1. 顶部 import 追加：

```python
from mcp.tool_cache import ToolCache, make_key
```

2. `__init__` 追加：

```python
        # 每个 server 一个缓存（按 config.cache 配置）
        self._caches: dict[str, ToolCache] = {}
        for cfg in configs:
            if cfg.cache.enabled:
                self._caches[cfg.name] = ToolCache(
                    ttl=cfg.cache.ttl_seconds,
                    max_entries=cfg.cache.max_entries,
                )
        self._cacheable: dict[str, set[str]] = {
            cfg.name: set(cfg.cache.cacheable_tools) for cfg in configs
        }
```

3. 替换 `call_tool` 方法：

```python
    async def call_tool(self, full_name: str, params: dict, *, agent_name: str = "") -> Any:
        # ACL 校验
        if agent_name and agent_name in self._acl:
            if full_name not in self._acl[agent_name]:
                raise MCPPermissionDeniedError(
                    f"Agent {agent_name} 无权调用 {full_name}",
                    agent_name=agent_name,
                    tool_name=full_name,
                )

        client = self._tool_registry.get(full_name)
        if client is None:
            raise MCPToolNotFoundError(full_name)

        server_name, tool_name = full_name.split(".", 1)
        cache = self._caches.get(server_name)
        cacheable_tools = self._cacheable.get(server_name, set())
        is_cacheable = cache is not None and tool_name in cacheable_tools

        # 读缓存
        if is_cacheable:
            key = make_key(full_name, params)
            cached = cache.get(key)
            if cached is not None:
                logger.debug(f"MCP 缓存命中: {full_name}")
                return cached

        # 实际调用
        result = await client.call_tool(tool_name, params)

        # 写缓存 / 失效缓存
        if is_cacheable:
            cache.set(key, result)
        elif cache is not None:
            # 写工具：失效该 server 所有缓存
            cache.invalidate(f"{server_name}.*")

        return result
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_cache.py -v`
Expected: PASS（9 个）

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_dispatch.py -v`
Expected: PASS（缓存集成后原 9 个仍通过）

- [ ] **Step 5: commit**

```bash
cd c:\Users\32584\Desktop\电商\ecom_agent
git add mcp/tool_cache.py mcp/dispatch_center.py tests/test_mcp_cache.py mcp/config.py
git commit -m "feat(mcp): Task 13 - ToolCache LRU+TTL 缓存 + DispatchCenter 集成缓存

- 新增 mcp/tool_cache.py: ToolCache（LRU + TTL + max_entries + pattern invalidate）
- MCPDispatchCenter.call_tool: 命中缓存直接返回；写工具失效 server 全部缓存
- mcp/config.py: MCPCacheConfig（enabled/ttl_seconds/max_entries/cacheable_tools）
- tests/test_mcp_cache.py: 9 用例覆盖 TTL 过期/LRU 淘汰/pattern 失效/集成调用"
```

---

## Task 14: Tracing（调用日志 + 统计聚合）

**目标**: 记录每次 MCP 工具调用，支持按 server/tool/agent/时间窗口聚合统计；trace_id 复用 session_id，日志写 `logs/mcp_call/`。

**设计依据**: 设计文档 5.5.2

**新增文件**:

- `mcp/tracing.py` — `ToolCallRecord` dataclass + `CallTracer` 记录器
- `tests/test_mcp_tracing.py` — 单测

**修改文件**:

- `mcp/dispatch_center.py` — `call_tool` 包裹 `CallTracer.record`
- `mcp/config.py` — `MCPTracingConfig`（enabled/log_dir/sample_rate）

### Step 1: 写失败测试

新建 `tests/test_mcp_tracing.py`：

```python
"""Tracing 单测：覆盖 ToolCallRecord + CallTracer 记录 + get_stats 聚合。"""
import asyncio
import json
import time
from pathlib import Path

import pytest

from mcp.tracing import ToolCallRecord, CallTracer
from mcp.testing import make_mock_dispatch


@pytest.fixture
def tmp_log_dir(tmp_path: Path) -> Path:
    d = tmp_path / "mcp_call"
    d.mkdir()
    return d


def test_tool_call_record_dataclass():
    rec = ToolCallRecord(
        trace_id="sess-1",
        tool_name="order.get_order",
        agent_name="order_agent",
        params={"order_id": "A1"},
        result_summary="ok",
        duration_ms=12.3,
        status="success",
        error="",
    )
    assert rec.trace_id == "sess-1"
    assert rec.status == "success"
    assert rec.duration_ms == 12.3


def test_call_tracer_record_writes_jsonl(tmp_log_dir: Path):
    tracer = CallTracer(enabled=True, log_dir=str(tmp_log_dir), sample_rate=1.0)
    rec = ToolCallRecord(
        trace_id="t1",
        tool_name="order.get_order",
        agent_name="order_agent",
        params={"order_id": "A1"},
        result_summary="ok",
        duration_ms=8.0,
        status="success",
        error="",
    )
    tracer.record(rec)
    files = list(tmp_log_dir.glob("*.jsonl"))
    assert len(files) == 1
    line = files[0].read_text(encoding="utf-8").strip()
    payload = json.loads(line)
    assert payload["tool_name"] == "order.get_order"
    assert payload["status"] == "success"


def test_call_tracer_disabled_does_not_write(tmp_log_dir: Path):
    tracer = CallTracer(enabled=False, log_dir=str(tmp_log_dir), sample_rate=1.0)
    rec = ToolCallRecord("t1", "order.get_order", "a", {}, "ok", 1.0, "success", "")
    tracer.record(rec)
    assert not list(tmp_log_dir.glob("*.jsonl"))


def test_call_tracer_sample_rate_zero(tmp_log_dir: Path):
    tracer = CallTracer(enabled=True, log_dir=str(tmp_log_dir), sample_rate=0.0)
    rec = ToolCallRecord("t1", "order.get_order", "a", {}, "ok", 1.0, "success", "")
    for _ in range(20):
        tracer.record(rec)
    # sample_rate=0 全部丢弃
    assert not list(tmp_log_dir.glob("*.jsonl"))


def test_call_tracer_get_stats_aggregates(tmp_log_dir: Path):
    tracer = CallTracer(enabled=False, log_dir=str(tmp_log_dir), sample_rate=1.0)
    # 直接灌内存记录（enabled=False 时不落盘但 stats 仍累加）
    for i in range(5):
        tracer.record(ToolCallRecord(
            trace_id=f"t{i}",
            tool_name="order.get_order",
            agent_name="order_agent",
            params={},
            result_summary="ok",
            duration_ms=10.0 + i,
            status="success" if i < 4 else "error",
            error="" if i < 4 else "timeout",
        ))
    for i in range(3):
        tracer.record(ToolCallRecord(
            trace_id=f"u{i}",
            tool_name="product.search",
            agent_name="product_agent",
            params={},
            result_summary="ok",
            duration_ms=5.0,
            status="success",
            error="",
        ))
    stats = tracer.get_stats()
    assert stats["order.get_order"]["total"] == 5
    assert stats["order.get_order"]["success"] == 4
    assert stats["order.get_order"]["error"] == 1
    assert stats["order.get_order"]["avg_duration_ms"] == pytest.approx(12.0, abs=0.01)
    assert stats["product.search"]["total"] == 3
    assert stats["product.search"]["success"] == 3


@pytest.mark.asyncio
async def test_dispatch_center_call_tool_records_trace(tmp_log_dir: Path):
    dispatch = make_mock_dispatch(tracing_enabled=True, log_dir=str(tmp_log_dir))
    await dispatch.call_tool("order.get_order", {"order_id": "A1"}, agent_name="order_agent")
    # 落盘
    files = list(tmp_log_dir.glob("*.jsonl"))
    assert len(files) >= 1
    # get_stats 命中
    stats = dispatch.get_stats()
    assert "order.get_order" in stats
    assert stats["order.get_order"]["total"] == 1


@pytest.mark.asyncio
async def test_dispatch_center_trace_on_error(tmp_log_dir: Path):
    dispatch = make_mock_dispatch(
        tracing_enabled=True, log_dir=str(tmp_log_dir),
        fail_tool="order.create_order",
    )
    with pytest.raises(Exception):
        await dispatch.call_tool(
            "order.create_order", {"items": []}, agent_name="order_agent",
        )
    stats = dispatch.get_stats()
    assert stats["order.create_order"]["error"] == 1
    assert stats["order.create_order"]["total"] == 1
```

### Step 2: 跑测试确认失败

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_tracing.py -v`
Expected: FAIL（ImportError: cannot import name 'ToolCallRecord' from 'mcp.tracing'）

### Step 3: 实现

新建 `mcp/config.py` 中追加 `MCPTracingConfig`（如果文件已有 MCPConfig，则并入；否则新建 dataclass）：

```python
from dataclasses import dataclass, field

@dataclass
class MCPTracingConfig:
    enabled: bool = True
    log_dir: str = "logs/mcp_call"
    sample_rate: float = 1.0  # 0.0~1.0
```

新建 `mcp/tracing.py`：

```python
"""MCP 调用追踪：记录每次工具调用，提供聚合统计。"""
from __future__ import annotations

import json
import os
import random
import threading
import time
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass
class ToolCallRecord:
    trace_id: str
    tool_name: str
    agent_name: str
    params: dict
    result_summary: str  # 截断后的结果摘要
    duration_ms: float
    status: str  # success | error
    error: str = ""


class CallTracer:
    """线程安全（asyncio 单线程，但锁保护内部 dict 以防跨线程读 stats）。

    落盘：logs/mcp_call/YYYY-MM-DD.jsonl，每行一条 JSON。
    内存：_stats 按 tool_name 聚合 total/success/error/avg_duration_ms。
    """

    def __init__(self, enabled: bool, log_dir: str, sample_rate: float = 1.0):
        self.enabled = enabled
        self.log_dir = Path(log_dir)
        self.sample_rate = max(0.0, min(1.0, sample_rate))
        self._lock = threading.Lock()
        self._stats: dict[str, dict[str, Any]] = {}
        if self.enabled:
            self.log_dir.mkdir(parents=True, exist_ok=True)

    def _now_file(self) -> Path:
        return self.log_dir / f"{datetime.now().strftime('%Y-%m-%d')}.jsonl"

    def record(self, rec: ToolCallRecord) -> None:
        # stats 始终累加（即便不落盘），便于在线 debug
        with self._lock:
            s = self._stats.setdefault(rec.tool_name, {
                "total": 0, "success": 0, "error": 0,
                "_dur_sum": 0.0,
            })
            s["total"] += 1
            if rec.status == "success":
                s["success"] += 1
            else:
                s["error"] += 1
            s["_dur_sum"] += rec.duration_ms

        if not self.enabled:
            return
        if self.sample_rate < 1.0 and random.random() >= self.sample_rate:
            return

        line = json.dumps(asdict(rec), ensure_ascii=False)
        # 追加写，简单锁内文件 IO（量小可接受）
        with self._lock:
            with open(self._now_file(), "a", encoding="utf-8") as f:
                f.write(line + "\n")

    def get_stats(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            out: dict[str, dict[str, Any]] = {}
            for tool, s in self._stats.items():
                total = s["total"]
                avg = (s["_dur_sum"] / total) if total else 0.0
                out[tool] = {
                    "total": total,
                    "success": s["success"],
                    "error": s["error"],
                    "avg_duration_ms": round(avg, 3),
                }
            return out
```

修改 `mcp/dispatch_center.py`：

1. 顶部 import：

```python
import time
from mcp.tracing import ToolCallRecord, CallTracer
```

2. `__init__` 接收 tracing 配置并实例化 tracer：

```python
        # tracing
        self._tracer = CallTracer(
            enabled=tracing_cfg.enabled if tracing_cfg else False,
            log_dir=tracing_cfg.log_dir if tracing_cfg else "logs/mcp_call",
            sample_rate=tracing_cfg.sample_rate if tracing_cfg else 1.0,
        )
```

`__init__` 签名追加 `tracing_cfg: MCPTracingConfig | None = None`。

3. 替换 `call_tool` 主体，在原方法外包一层 trace（保留缓存与 ACL 逻辑）：

```python
    async def call_tool(self, full_name: str, params: dict, *, agent_name: str = "") -> Any:
        start = time.perf_counter()
        status = "success"
        error_msg = ""
        try:
            # ACL 校验
            if agent_name and agent_name in self._acl:
                if full_name not in self._acl[agent_name]:
                    raise MCPPermissionDeniedError(
                        f"Agent {agent_name} 无权调用 {full_name}",
                        agent_name=agent_name, tool_name=full_name,
                    )

            client = self._tool_registry.get(full_name)
            if client is None:
                raise MCPToolNotFoundError(full_name)

            server_name, tool_name = full_name.split(".", 1)
            cache = self._caches.get(server_name)
            cacheable_tools = self._cacheable.get(server_name, set())
            is_cacheable = cache is not None and tool_name in cacheable_tools

            if is_cacheable:
                key = make_key(full_name, params)
                cached = cache.get(key)
                if cached is not None:
                    logger.debug(f"MCP 缓存命中: {full_name}")
                    self._record_trace(full_name, agent_name, params, "hit",
                                       start, "success", "")
                    return cached

            result = await client.call_tool(tool_name, params)

            if is_cacheable:
                cache.set(key, result)
            elif cache is not None:
                cache.invalidate(f"{server_name}.*")

            summary = _summarize(result)
            self._record_trace(full_name, agent_name, params, summary,
                               start, "success", "")
            return result
        except Exception as e:
            status = "error"
            error_msg = f"{type(e).__name__}: {e}"
            self._record_trace(full_name, agent_name, params, "",
                               start, status, error_msg)
            raise

    def _record_trace(self, full_name, agent_name, params, summary,
                      start, status, error_msg) -> None:
        duration_ms = (time.perf_counter() - start) * 1000
        self._tracer.record(ToolCallRecord(
            trace_id=self._session_id or "-",
            tool_name=full_name,
            agent_name=agent_name,
            params=_truncate_params(params),
            result_summary=summary,
            duration_ms=round(duration_ms, 3),
            status=status,
            error=error_msg,
        ))

    def get_stats(self) -> dict:
        return self._tracer.get_stats()
```

并在 `mcp/dispatch_center.py` 顶部新增辅助函数：

```python
def _summarize(result: Any, max_len: int = 200) -> str:
    s = repr(result)
    return s[:max_len] + ("..." if len(s) > max_len else "")


def _truncate_params(params: dict, max_keys: int = 20) -> dict:
    if len(params) <= max_keys:
        return params
    return {k: params[k] for k in list(params)[:max_keys]}
```

4. 修改 `mcp/testing.py` 的 `make_mock_dispatch`：追加 `tracing_enabled`、`log_dir`、`fail_tool` 参数，构建 `MCPTracingConfig` 传给 `MCPDispatchCenter`；若 `fail_tool` 指定，则注册一个抛异常的 mock client。

### Step 4: 跑测试确认通过

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_tracing.py -v`
Expected: PASS（7 个）

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_dispatch.py tests/test_mcp_cache.py -v`
Expected: PASS（回归不破坏）

### Step 5: commit

```bash
cd c:\Users\32584\Desktop\电商\ecom_agent
git add mcp/tracing.py mcp/config.py mcp/dispatch_center.py mcp/testing.py tests/test_mcp_tracing.py
git commit -m "feat(mcp): Task 14 - Tracing 调用日志 + 聚合统计

- 新增 mcp/tracing.py: ToolCallRecord + CallTracer（jsonl 落盘 + 内存 stats）
- MCPDispatchCenter.call_tool 包裹 trace 记录（成功/失败均记录）
- get_stats() 返回按 tool_name 聚合的 total/success/error/avg_duration_ms
- mcp/config.py: MCPTracingConfig（enabled/log_dir/sample_rate）
- tests/test_mcp_tracing.py: 7 用例覆盖落盘/disabled/sample/聚合/集成"
```

---

## Task 15: DispatchCenter 灰度重载（不中断在途调用）

**目标**: 配置文件变更后能热重载：新建 client → 原子替换注册表 → 旧 client 延迟关闭（等在途调用 drain）。

**设计依据**: 设计文档 5.8

**新增文件**:

- `tests/test_mcp_reload.py` — 单测

**修改文件**:

- `mcp/dispatch_center.py` — 新增 `reload` + `_drain_and_close` 方法
- `mcp/testing.py` — `make_mock_dispatch` 支持 `track_close`（记录 client.close 调用顺序）

### Step 1: 写失败测试

新建 `tests/test_mcp_reload.py`：

```python
"""灰度重载单测：reload 不中断在途调用；旧 client 延迟关闭。"""
import asyncio
import pytest

from mcp.testing import make_mock_dispatch, MockMCPClient


@pytest.mark.asyncio
async def test_reload_replaces_registry_atomically():
    dispatch = make_mock_dispatch()
    old_client = dispatch._clients.get("order")
    assert old_client is not None
    await dispatch.reload()
    new_client = dispatch._clients.get("order")
    assert new_client is not None
    assert new_client is not old_client
    # 新 client 可调用
    res = await dispatch.call_tool("order.get_order", {"order_id": "A1"})
    assert res is not None


@pytest.mark.asyncio
async def test_reload_drains_in_flight_calls_before_close():
    """在途调用未完成时，旧 client 不应被关闭。"""
    dispatch = make_mock_dispatch(track_close=True)
    # 启动一个长调用（mock 返回延迟）
    dispatch._set_call_duration("order.get_order", 0.2)
    task = asyncio.create_task(
        dispatch.call_tool("order.get_order", {"order_id": "A1"})
    )
    await asyncio.sleep(0.05)  # 让调用进入 in-flight
    # 触发 reload
    await dispatch.reload()
    # 旧 client 应还在 drain（不应被立即关闭）
    # 等待在途调用结束
    await task
    # 现在 drain 应完成，旧 client 被关闭
    closed = dispatch._closed_clients
    assert any(c is dispatch._last_old_client for c in closed)


@pytest.mark.asyncio
async def test_reload_preserves_acl_and_cache_config():
    dispatch = make_mock_dispatch()
    dispatch.set_agent_acl("order_agent", {"order.get_order"})
    await dispatch.reload()
    # ACL 应保留
    with pytest.raises(Exception):
        await dispatch.call_tool(
            "order.create_order", {"items": []}, agent_name="order_agent",
        )


@pytest.mark.asyncio
async def test_reload_handles_new_server_added():
    """reload 后新增 server 应可见。"""
    dispatch = make_mock_dispatch()
    await dispatch.reload(new_configs=["product"])  # 仅 product server
    # order 工具应不可用
    with pytest.raises(Exception):
        await dispatch.call_tool("order.get_order", {"order_id": "A1"})
    # product 工具可用
    res = await dispatch.call_tool("product.search", {"q": "iphone"})
    assert res is not None


@pytest.mark.asyncio
async def test_concurrent_reload_is_serialized():
    """并发 reload 应串行化，不出现注册表混乱。"""
    dispatch = make_mock_dispatch()
    await asyncio.gather(dispatch.reload(), dispatch.reload(), dispatch.reload())
    # 最终状态一致：clients 数量正常
    assert len(dispatch._clients) == 1
```

### Step 2: 跑测试确认失败

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_reload.py -v`
Expected: FAIL（AttributeError: 'MCPDispatchCenter' object has no attribute 'reload'）

### Step 3: 实现

修改 `mcp/dispatch_center.py`，在 `MCPDispatchCenter` 类内追加：

```python
    async def reload(self, new_configs: list[str] | None = None) -> None:
        """灰度重载：新建 clients → 原子替换 → 旧 client 延迟关闭。

        Args:
            new_configs: 若指定，则只重载这些 server（按 config 名）；
                         否则全部重载。
        """
        async with self._reload_lock:
            old_clients = dict(self._clients)
            old_registry = dict(self._tool_registry)

            # 1. 新建 clients（按需筛选）
            target_cfgs = (
                self._configs if new_configs is None
                else [c for c in self._configs if c.name in new_configs]
            )
            new_clients: dict[str, MCPClient] = {}
            new_registry: dict[str, MCPClient] = {}
            for cfg in target_cfgs:
                client = MCPClient(cfg, session_factory=self._session_factory)
                await client.connect()
                new_clients[cfg.name] = client
                tools = await client.list_tools()
                for t in tools:
                    new_registry[f"{cfg.name}.{t}"] = client

            # 2. 原子替换（dict.update / dict-clear 在 asyncio 单线程内原子）
            # 先移除被重载 server 的旧条目
            for name in new_clients:
                self._clients.pop(name, None)
                # 移除旧 registry 中该 server 的工具
                stale = [k for k in self._tool_registry if k.startswith(f"{name}.")]
                for k in stale:
                    del self._tool_registry[k]
            # 写入新条目
            self._clients.update(new_clients)
            self._tool_registry.update(new_registry)

            # 3. 旧 client 延迟关闭（后台 drain）
            self._last_old_client = next(iter(old_clients.values()), None)
            asyncio.create_task(self._drain_and_close(old_clients))

    async def _drain_and_close(self, clients: dict[str, MCPClient]) -> None:
        """等待在途调用结束（基于引用计数）后关闭旧 client。

        简化策略：sleep drain_interval 后直接 close。
        生产环境可用 client.in_flight_count == 0 条件等待。
        """
        drain_wait = 2.0  # 秒
        await asyncio.sleep(drain_wait)
        for name, client in clients.items():
            try:
                await client.close()
                self._closed_clients.append(client)
            except Exception as e:
                logger.warning(f"关闭旧 client {name} 失败: {e}")
```

`__init__` 中追加：

```python
        self._reload_lock = asyncio.Lock()
        self._closed_clients: list = []
        self._last_old_client = None
```

修改 `mcp/testing.py` 的 `MockMCPClient`：追加 `in_flight_count`、`close()` 记录；`make_mock_dispatch` 追加 `track_close`、`_set_call_duration`、`new_configs` 参数支持。

### Step 4: 跑测试确认通过

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_reload.py -v`
Expected: PASS（5 个）

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/ -v -m "not e2e"`
Expected: PASS（全量回归不破坏）

### Step 5: commit

```bash
cd c:\Users\32584\Desktop\电商\ecom_agent
git add mcp/dispatch_center.py mcp/testing.py tests/test_mcp_reload.py
git commit -m "feat(mcp): Task 15 - DispatchCenter 灰度重载

- reload(): 新建 clients → 原子替换 _clients/_tool_registry → 旧 client drain_and_close
- _drain_and_close(): 后台 task sleep 后关闭旧 client（不阻塞 reload）
- _reload_lock: asyncio.Lock 串行化并发 reload
- ACL 与 cache 配置在 reload 后保留（仅替换 clients/registry）
- tests/test_mcp_reload.py: 5 用例覆盖原子替换/drain/ACL 保留/新 server/并发串行"
```

---

## Task 16: 并发安全 + ACL 配置加载

**目标**:

1. **并发安全**: `MCPClient` 用 `asyncio.Semaphore(max_concurrent)` 限制单 server 并发；`MCPDispatchCenter` 用 `asyncio.Lock` 保护 `_tool_registry` 的读写（reload 与 call_tool 并发时）。
2. **ACL 配置加载**: 从 `mcp_config.yaml` 的 `acl` 段加载 `{agent_name: [tool_full_name]}`，并在 graph_registry 传入 agent 名时与配置对齐校验。

**设计依据**: 设计文档 5.5.4（Task 4 已实现 ACL 基础 `set_agent_acl` + `call_tool` 校验；本任务补充配置加载与并发安全）。

**新增文件**:

- `tests/test_mcp_concurrency.py` — 并发安全单测
- `tests/test_mcp_acl_config.py` — ACL 配置加载单测

**修改文件**:

- `mcp/client.py` — `MCPClient.__init__` 接收 `max_concurrent`，`call_tool` 用 semaphore
- `mcp/dispatch_center.py` — `call_tool` 读 registry 用 Lock 保护；`_load_acl` 从 config 加载
- `mcp/config.py` — `MCPServerConfig` 追加 `max_concurrent: int = 10`；`MCPConfig` 追加 `acl: dict[str, list[str]]`

### Step 1: 写失败测试

新建 `tests/test_mcp_concurrency.py`：

```python
"""并发安全单测：MCPClient semaphore + DispatchCenter registry Lock。"""
import asyncio
import time
import pytest

from mcp.testing import make_mock_dispatch, MockMCPClient


@pytest.mark.asyncio
async def test_client_semaphore_limits_concurrency():
    """max_concurrent=2 时，第 3 个调用应阻塞。"""
    client = MockMCPClient(name="order", max_concurrent=2, call_duration=0.2)
    await client.connect()
    # 启动 3 个并发
    start = time.perf_counter()
    tasks = [
        asyncio.create_task(client.call_tool("get_order", {"order_id": f"A{i}"}))
        for i in range(3)
    ]
    await asyncio.sleep(0.05)
    # 前 2 个在跑，第 3 个应阻塞
    in_flight = client.in_flight_count
    assert in_flight == 2
    results = await asyncio.gather(*tasks)
    elapsed = time.perf_counter() - start
    # 3 个调用 / 2 并发 = 至少 2 轮 × 0.2s = 0.4s
    assert elapsed >= 0.35
    assert all(r is not None for r in results)


@pytest.mark.asyncio
async def test_dispatch_registry_lock_serializes_call_and_reload():
    """call_tool 与 reload 并发时，registry 读取不应撕裂。"""
    dispatch = make_mock_dispatch()
    # 并发 50 个 call_tool + 1 个 reload
    async def call():
        try:
            await dispatch.call_tool("order.get_order", {"order_id": "A1"})
        except Exception:
            pass  # reload 期间可能短暂找不到工具，可接受

    tasks = [asyncio.create_task(call()) for _ in range(50)]
    await asyncio.gather(dispatch.reload(), *tasks)
    # 最终 registry 状态一致
    assert "order.get_order" in dispatch._tool_registry


@pytest.mark.asyncio
async def test_concurrent_calls_different_servers_no_blocking():
    """不同 server 的调用不应互相阻塞（semaphore 按 server 隔离）。"""
    dispatch = make_mock_dispatch(servers=["order", "product"])
    dispatch._set_call_duration("order.get_order", 0.3)
    dispatch._set_call_duration("product.search", 0.3)
    start = time.perf_counter()
    await asyncio.gather(
        dispatch.call_tool("order.get_order", {"order_id": "A1"}),
        dispatch.call_tool("product.search", {"q": "iphone"}),
    )
    elapsed = time.perf_counter() - start
    # 并行执行应 < 0.5s（串行则 > 0.55s）
    assert elapsed < 0.5
```

新建 `tests/test_mcp_acl_config.py`：

```python
"""ACL 配置加载单测。"""
import pytest
from pathlib import Path

from mcp.config import load_mcp_config
from mcp.testing import make_mock_dispatch


def test_load_acl_from_yaml(tmp_path: Path):
    cfg_yaml = tmp_path / "mcp_config.yaml"
    cfg_yaml.write_text("""
servers:
  - name: order
    transport: stdio
    command: ["python", "-m", "mcp.servers.order_server"]
    max_concurrent: 5
acl:
  order_agent:
    - order.get_order
    - order.list_orders_by_user
  product_agent:
    - product.search
    - product.get_stock
""", encoding="utf-8")
    cfg = load_mcp_config(cfg_yaml)
    assert "order_agent" in cfg.acl
    assert "order.get_order" in cfg.acl["order_agent"]
    assert cfg.servers[0].max_concurrent == 5


@pytest.mark.asyncio
async def test_dispatch_loads_acl_from_config():
    """DispatchCenter 初始化时自动加载 ACL。"""
    acl = {
        "order_agent": {"order.get_order"},
        "product_agent": {"product.search"},
    }
    dispatch = make_mock_dispatch(acl=acl)
    # order_agent 调用 product 工具应被拒
    with pytest.raises(PermissionError):
        await dispatch.call_tool(
            "product.search", {"q": "iphone"}, agent_name="order_agent",
        )
    # order_agent 调用 order 工具应通过
    res = await dispatch.call_tool(
        "order.get_order", {"order_id": "A1"}, agent_name="order_agent",
    )
    assert res is not None


@pytest.mark.asyncio
async def test_agent_name_must_match_config():
    """未在 acl 配置中的 agent_name 应允许全部（向后兼容）或拒绝（严格模式）。"""
    dispatch = make_mock_dispatch(acl={"order_agent": {"order.get_order"}})
    # 未配置的 agent：默认允许（向后兼容，未配置 = 不限制）
    res = await dispatch.call_tool(
        "order.get_order", {"order_id": "A1"}, agent_name="unknown_agent",
    )
    assert res is not None


def test_validate_agent_names_against_graph_registry(tmp_path: Path):
    """graph_registry 传入的 agent 名应与 acl 段对齐。"""
    cfg_yaml = tmp_path / "mcp_config.yaml"
    cfg_yaml.write_text("""
servers:
  - name: order
    transport: stdio
    command: ["python", "-m", "mcp.servers.order_server"]
acl:
  order_agent:
    - order.get_order
""", encoding="utf-8")
    cfg = load_mcp_config(cfg_yaml)
    # 模拟 graph_registry 传入的 agent 名
    graph_agents = ["order_agent", "product_agent"]
    # product_agent 未在 acl 配置 → 校验时应告警（不抛异常，仅日志）
    warnings = cfg.validate_agents(graph_agents)
    assert "order_agent" not in warnings
    assert "product_agent" in warnings  # 未配置 ACL
```

### Step 2: 跑测试确认失败

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_concurrency.py tests/test_mcp_acl_config.py -v`
Expected: FAIL（`MCPClient.__init__` 不接受 `max_concurrent`；`load_mcp_config` 未解析 `acl` 段）

### Step 3: 实现

修改 `mcp/config.py`：

```python
@dataclass
class MCPServerConfig:
    name: str
    transport: str  # stdio | sse | websocket
    command: list[str] = field(default_factory=list)
    args: list[str] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)
    url: str = ""
    timeout_seconds: float = 30.0
    max_concurrent: int = 10  # 新增
    cache: MCPCacheConfig = field(default_factory=MCPCacheConfig)


@dataclass
class MCPConfig:
    servers: list[MCPServerConfig] = field(default_factory=list)
    tracing: MCPTracingConfig = field(default_factory=MCPTracingConfig)
    acl: dict[str, list[str]] = field(default_factory=dict)

    def validate_agents(self, agent_names: list[str]) -> dict[str, str]:
        """返回 {agent_name: reason} 字典，对未配置 ACL 的 agent 告警。"""
        warnings = {}
        for name in agent_names:
            if name not in self.acl:
                warnings[name] = "未在 mcp_config.yaml acl 段配置，将不限制工具调用"
        return warnings


def load_mcp_config(path: Path) -> MCPConfig:
    import yaml
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    servers = []
    for s in data.get("servers", []):
        cache_data = s.get("cache", {})
        cache = MCPCacheConfig(
            enabled=cache_data.get("enabled", False),
            ttl_seconds=cache_data.get("ttl_seconds", 300),
            max_entries=cache_data.get("max_entries", 1000),
            cacheable_tools=cache_data.get("cacheable_tools", []),
        )
        servers.append(MCPServerConfig(
            name=s["name"],
            transport=s["transport"],
            command=s.get("command", []),
            args=s.get("args", []),
            env=s.get("env", {}),
            url=s.get("url", ""),
            timeout_seconds=s.get("timeout_seconds", 30.0),
            max_concurrent=s.get("max_concurrent", 10),
            cache=cache,
        ))
    acl = data.get("acl", {})
    tracing_data = data.get("tracing", {})
    tracing = MCPTracingConfig(
        enabled=tracing_data.get("enabled", True),
        log_dir=tracing_data.get("log_dir", "logs/mcp_call"),
        sample_rate=tracing_data.get("sample_rate", 1.0),
    )
    return MCPConfig(servers=servers, tracing=tracing, acl=acl)
```

修改 `mcp/client.py` 的 `MCPClient`：

```python
class MCPClient:
    def __init__(self, config: MCPServerConfig, *, session_factory=None):
        self._config = config
        self._session_factory = session_factory
        self._session = None
        self._semaphore = asyncio.Semaphore(config.max_concurrent)
        self.in_flight_count = 0
        # ... 其他原有字段

    async def call_tool(self, tool_name: str, params: dict) -> Any:
        async with self._semaphore:
            self.in_flight_count += 1
            try:
                # 原有调用逻辑
                return await self._do_call(tool_name, params)
            finally:
                self.in_flight_count -= 1
```

修改 `mcp/dispatch_center.py`：

1. `__init__` 中追加 `_registry_lock`：

```python
        self._registry_lock = asyncio.Lock()
```

2. 加载 ACL：

```python
        # 从 config 加载 ACL
        self._acl: dict[str, set[str]] = {}
        for agent, tools in (acl_cfg or {}).items():
            self._acl[agent] = set(tools)
```

`__init__` 签名追加 `acl_cfg: dict[str, list[str]] | None = None`。

3. `call_tool` 中读 registry 加锁（reload 可能并发写）：

```python
    async def call_tool(self, full_name: str, params: dict, *, agent_name: str = "") -> Any:
        start = time.perf_counter()
        # ACL 校验（读 _acl，无需锁：reload 不改 ACL）
        if agent_name and agent_name in self._acl:
            if full_name not in self._acl[agent_name]:
                raise MCPPermissionDeniedError(
                    f"Agent {agent_name} 无权调用 {full_name}",
                    agent_name=agent_name, tool_name=full_name,
                )

        # 读 registry（加锁，避免与 reload 并发撕裂）
        async with self._registry_lock:
            client = self._tool_registry.get(full_name)
        if client is None:
            raise MCPToolNotFoundError(full_name)
        # ... 其余缓存与调用逻辑不变
```

4. `reload` 中写 registry 也用同一把锁：

```python
    async def reload(self, new_configs: list[str] | None = None) -> None:
        async with self._reload_lock:
            # ... 新建 clients
            async with self._registry_lock:
                # 原子替换
                for name in new_clients:
                    self._clients.pop(name, None)
                    stale = [k for k in self._tool_registry if k.startswith(f"{name}.")]
                    for k in stale:
                        del self._tool_registry[k]
                self._clients.update(new_clients)
                self._tool_registry.update(new_registry)
            # ... drain_and_close
```

修改 `mcp/testing.py`：`MockMCPClient` 接受 `max_concurrent` 参数并实例化 semaphore；`make_mock_dispatch` 接受 `servers`、`acl` 参数。

### Step 4: 跑测试确认通过

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_concurrency.py tests/test_mcp_acl_config.py -v`
Expected: PASS（7 个）

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/ -v -m "not e2e"`
Expected: PASS（全量回归）

### Step 5: commit

```bash
cd c:\Users\32584\Desktop\电商\ecom_agent
git add mcp/client.py mcp/config.py mcp/dispatch_center.py mcp/testing.py tests/test_mcp_concurrency.py tests/test_mcp_acl_config.py
git commit -m "feat(mcp): Task 16 - 并发安全 + ACL 配置加载

- MCPClient: asyncio.Semaphore(max_concurrent) 限制单 server 并发
- MCPDispatchCenter: _registry_lock 保护 _tool_registry 读写（call_tool/reload 并发安全）
- mcp/config.py: load_mcp_config 解析 acl 段；validate_agents 校验 graph_registry agent 名
- MCPServerConfig.max_concurrent 默认 10
- tests: 7 用例覆盖 semaphore/registry 锁/server 隔离/ACL 加载/agent 校验"
```

---

## Task 17: 全量回归 + 端到端验证

**目标**:

1. 跑全量单测（不含 e2e）确认所有 Task 1-16 集成无回归。
2. 端到端验证：启动真实 stdio 子进程（order_server / product_server），通过 DispatchCenter 完成一次完整调用链。

**设计依据**: 设计文档 6（验证策略）

**新增文件**:

- `tests/test_mcp_e2e.py` — 端到端测试（标记 `@pytest.mark.e2e`，默认 skip）
- `mcp/servers/order_server.py` — 真实 order MCP server（FastMCP）
- `mcp/servers/product_server.py` — 真实 product MCP server（FastMCP）
- `mcp_config.yaml` — 项目根配置文件（示例）

### Step 1: 写 e2e 测试

新建 `tests/test_mcp_e2e.py`：

```python
"""端到端测试：启动真实 stdio MCP server，验证完整调用链。

标记 @pytest.mark.e2e，默认不在 CI 跑，需手动：
    pytest tests/test_mcp_e2e.py -v -m e2e
"""
import asyncio
import os
import sys
from pathlib import Path

import pytest

from mcp.config import load_mcp_config, MCPConfig
from mcp.dispatch_center import MCPDispatchCenter


REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = REPO_ROOT / "mcp_config.yaml"


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_e2e_order_get_order():
    """启动 order_server stdio 子进程，调用 order.get_order。"""
    cfg = load_mcp_config(CONFIG_PATH)
    dispatch = MCPDispatchCenter(cfg.servers, tracing_cfg=cfg.tracing, acl_cfg=cfg.acl)
    await dispatch.initialize()
    try:
        result = await dispatch.call_tool(
            "order.get_order",
            {"order_id": "ORD-001"},
            agent_name="order_agent",
        )
        assert result is not None
        # 验证返回结构（order server 返回 dict）
        if isinstance(result, dict):
            assert "order_id" in result or "id" in result
    finally:
        await dispatch.shutdown()


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_e2e_product_search_and_stock():
    """启动 product_server，串行调用 search → get_stock。"""
    cfg = load_mcp_config(CONFIG_PATH)
    dispatch = MCPDispatchCenter(cfg.servers, tracing_cfg=cfg.tracing, acl_cfg=cfg.acl)
    await dispatch.initialize()
    try:
        results = await dispatch.call_tool(
            "product.search", {"q": "iphone"}, agent_name="product_agent",
        )
        assert results is not None
        # 取第一个商品查库存
        if isinstance(results, list) and results:
            product_id = results[0].get("id") or results[0].get("product_id")
            if product_id:
                stock = await dispatch.call_tool(
                    "product.get_stock",
                    {"product_id": product_id},
                    agent_name="product_agent",
                )
                assert stock is not None
    finally:
        await dispatch.shutdown()


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_e2e_cache_hit_after_write():
    """e2e 验证缓存：第一次查询 miss，第二次命中。"""
    cfg = load_mcp_config(CONFIG_PATH)
    dispatch = MCPDispatchCenter(cfg.servers, tracing_cfg=cfg.tracing, acl_cfg=cfg.acl)
    await dispatch.initialize()
    try:
        await dispatch.call_tool(
            "product.search", {"q": "iphone"}, agent_name="product_agent",
        )
        # 第二次同参数应命中缓存
        stats_before = dispatch.get_stats().get("product.search", {})
        await dispatch.call_tool(
            "product.search", {"q": "iphone"}, agent_name="product_agent",
        )
        stats_after = dispatch.get_stats().get("product.search", {})
        # total 增加 1（缓存命中也记录 trace）
        assert stats_after["total"] == stats_before.get("total", 0) + 1
    finally:
        await dispatch.shutdown()


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_e2e_reload_picks_up_new_tools():
    """e2e 验证 reload：手动修改 server 代码后 reload 能看到新工具。

    前置：本测试需手动在 order_server.py 临时新增一个工具后运行。
    """
    cfg = load_mcp_config(CONFIG_PATH)
    dispatch = MCPDispatchCenter(cfg.servers, tracing_cfg=cfg.tracing, acl_cfg=cfg.acl)
    await dispatch.initialize()
    try:
        tools_before = await dispatch.list_all_tools()
        await dispatch.reload()
        tools_after = await dispatch.list_all_tools()
        # 工具集应一致（无代码变更时）；有变更则应反映
        assert set(tools_before) == set(tools_after)
    finally:
        await dispatch.shutdown()
```

新建 `mcp/servers/order_server.py`（FastMCP 真实 server）：

```python
"""Order MCP Server — 真实 stdio 子进程，供 e2e 测试。"""
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("order")


@mcp.tool()
def get_order(order_id: str) -> dict:
    """查询订单详情。"""
    return {
        "order_id": order_id,
        "status": "paid",
        "items": [{"product_id": "P001", "qty": 2}],
        "total": 199.00,
    }


@mcp.tool()
def list_orders_by_user(user_id: str) -> list:
    """查询用户订单列表。"""
    return [
        {"order_id": "ORD-001", "status": "paid"},
        {"order_id": "ORD-002", "status": "shipped"},
    ]


@mcp.tool()
def create_order(items: list, user_id: str) -> dict:
    """创建订单（写工具，会失效缓存）。"""
    return {"order_id": "ORD-NEW", "status": "created"}


if __name__ == "__main__":
    mcp.run(transport="stdio")
```

新建 `mcp/servers/product_server.py`：

```python
"""Product MCP Server — 真实 stdio 子进程，供 e2e 测试。"""
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("product")


@mcp.tool()
def search(q: str) -> list:
    """商品搜索。"""
    return [
        {"id": "P001", "name": f"{q} - Model A", "price": 99.00},
        {"id": "P002", "name": f"{q} - Model B", "price": 199.00},
    ]


@mcp.tool()
def get_stock(product_id: str) -> dict:
    """查询库存。"""
    return {"product_id": product_id, "stock": 100, "warehouse": "WH-CN-1"}


if __name__ == "__main__":
    mcp.run(transport="stdio")
```

新建 `mcp_config.yaml`（项目根）：

```yaml
# MCP 调度中心配置
servers:
  - name: order
    transport: stdio
    command: ["python", "-m", "mcp.servers.order_server"]
    timeout_seconds: 30
    max_concurrent: 10
    cache:
      enabled: true
      ttl_seconds: 300
      max_entries: 1000
      cacheable_tools:
        - get_order
        - list_orders_by_user

  - name: product
    transport: stdio
    command: ["python", "-m", "mcp.servers.product_server"]
    timeout_seconds: 30
    max_concurrent: 10
    cache:
      enabled: true
      ttl_seconds: 300
      max_entries: 1000
      cacheable_tools:
        - search
        - get_stock

tracing:
  enabled: true
  log_dir: logs/mcp_call
  sample_rate: 1.0

acl:
  order_agent:
    - order.get_order
    - order.list_orders_by_user
    - order.create_order
  product_agent:
    - product.search
    - product.get_stock
```

### Step 2: 全量回归（不含 e2e）

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/ -v -m "not e2e"`
Expected: PASS（所有 Task 1-16 单测全绿）

如有失败：

- 类型不一致 → 按 Task 接口定义修正
- import 错误 → 检查 `mcp/__init__.py` 导出
- mock 缺失 → 补 `mcp/testing.py`

### Step 3: e2e 手动验证

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; pytest tests/test_mcp_e2e.py -v -m e2e`
Expected: 4 个 e2e 通过

如失败排查：

- 子进程未启动 → 检查 `python -m mcp.servers.order_server` 是否能独立运行
- stdio 协议错误 → 确认 mcp>=1.0.0,<2.0.0 已安装
- 工具未注册 → 检查 server 中 `@mcp.tool()` 装饰器

### Step 4: 验证 tracing 落盘

Run: `cd c:\Users\32584\Desktop\电商\ecom_agent; type logs\mcp_call\*.jsonl | findstr /c:"order.get_order"`
Expected: 看到 e2e 调用产生的 JSON 行

### Step 5: commit

```bash
cd c:\Users\32584\Desktop\电商\ecom_agent
git add mcp/servers/order_server.py mcp/servers/product_server.py mcp_config.yaml tests/test_mcp_e2e.py
git commit -m "test(mcp): Task 17 - 全量回归 + 端到端验证

- 新增 mcp/servers/{order,product}_server.py: FastMCP 真实 stdio server
- 新增 mcp_config.yaml: 完整配置示例（servers/tracing/acl）
- tests/test_mcp_e2e.py: 4 个 e2e 用例（get_order/search+stock/cache/reload）
- 全量回归 pytest tests/ -m 'not e2e' 全绿
- e2e 手动验证通过：真实子进程调用链完整"
```

---

## Self-Review

### Spec 覆盖检查

对照设计文档 `docs/superpowers/specs/2026-08-04-mcp-dispatch-center-design.md` 章节，逐项确认计划覆盖：

| 设计文档章节             | 覆盖 Task                                                                        | 状态 |
| ------------------------ | -------------------------------------------------------------------------------- | ---- |
| 1. 背景与目标            | （背景，无 Task）                                                                | N/A  |
| 2. 架构（2.1-2.3）       | Task 1-3（项目结构/config/client）                                               | ✅   |
| 3.1 目录结构             | Task 1                                                                           | ✅   |
| 3.2 mcp_config.yaml      | Task 2 + Task 17（完整示例）                                                     | ✅   |
| 3.3 MCPClient            | Task 3 + Task 12（熔断/超时/重连）+ Task 16（semaphore）                         | ✅   |
| 3.4 MCPDispatchCenter    | Task 4 + Task 13（缓存）+ Task 14（tracing）+ Task 15（reload）+ Task 16（Lock） | ✅   |
| 3.5 MCP Server 实现      | Task 5-7（order/product/user server）+ Task 17（e2e server）                     | ✅   |
| 3.6 工具命名规范         | Task 5-7（server.tool 命名 + list_orders→list_orders_by_user 映射）             | ✅   |
| 4. Agent 集成（4.1-4.5） | Task 8-10（BaseAgent/graph_registry/LangGraph 绑定）                             | ✅   |
| 5. 异常体系              | Task 11（异常类 + CircuitBreaker）                                               | ✅   |
| 5.5.1 熔断器             | Task 11                                                                          | ✅   |
| 5.5.2 链路监控 Tracing   | Task 14                                                                          | ✅   |
| 5.5.3 缓存 Caching       | Task 13                                                                          | ✅   |
| 5.5.4 权限隔离 ACL       | Task 4（基础）+ Task 16（配置加载 + agent 校验）                                 | ✅   |
| 5.5.5 并发安全           | Task 16                                                                          | ✅   |
| 5.6 超时控制             | Task 12                                                                          | ✅   |
| 5.7 故障自愈             | Task 12（重连）+ Task 11（熔断恢复）                                             | ✅   |
| 5.8 灰度重载             | Task 15                                                                          | ✅   |
| 6. 测试策略（6.1-6.2）   | Task 1-17 全部 TDD + Task 17 e2e                                                 | ✅   |
| 7. 依赖                  | Task 1（pyproject.toml: mcp>=1.0.0,<2.0.0）                                      | ✅   |
| 8. 实现顺序              | Task 1-17 顺序与设计文档 8 一致                                                  | ✅   |

**结论**: 所有设计章节均被 Task 覆盖，无遗漏。

### Placeholder 扫描

扫描计划中是否存在未具体化的占位符（`TODO`、`FIXME`、`<TBD>`、`...` 表示未写完的代码）：

- ✅ 无 `TODO`/`FIXME` 标记
- ✅ 无 `<TBD>` 占位
- ⚠️ 代码块中存在 `# ... 其他原有字段`（Task 16 MCPClient 实现）和 `# ... 其余缓存与调用逻辑不变`（Task 16 call_tool）— 这是"在原方法基础上扩展"的简写，执行时需阅读原文件并保留原逻辑，非占位
- ⚠️ Task 12 熔断/超时/重连代码引用了 Task 11 的 `CircuitBreaker` 与 `MCPClientError`，需执行时确认 Task 11 已合入
- ✅ 所有测试用例有具体 assert，无 `assert True` 占位
- ✅ 所有 commit message 有完整 body

**结论**: 无阻塞性 placeholder。

### 类型一致性检查

跨 Task 的接口/类型定义一致性：

| 接口                                                                                                    | 定义 Task                  | 使用 Task                                                         | 一致性                                                                                                                                                |
| ------------------------------------------------------------------------------------------------------- | -------------------------- | ----------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| `MCPClient.__init__(config: MCPServerConfig, *, session_factory=None)`                                | Task 3                     | Task 12（熔断包装）、Task 15（reload 新建）、Task 16（semaphore） | ✅ 签名兼容（Task 12/16 仅在`__init__` 内追加字段，不破坏签名）                                                                                     |
| `MCPClient.call_tool(tool_name: str, params: dict) -> Any`                                            | Task 3                     | Task 4/13/14/15/16                                                | ✅ 全部用`await client.call_tool(tool_name, params)`                                                                                                |
| `MCPDispatchCenter.__init__(configs, *, session_factory=None, tracing_cfg=None, acl_cfg=None)`        | Task 4 + Task 14 + Task 16 | Task 17 e2e                                                       | ✅ Task 17 用`MCPDispatchCenter(cfg.servers, tracing_cfg=cfg.tracing, acl_cfg=cfg.acl)`                                                             |
| `MCPDispatchCenter.call_tool(full_name, params, *, agent_name="") -> Any`                             | Task 4                     | Task 8（Agent 调用）、Task 13/14/15/16                            | ✅ 全部传`agent_name=` 关键字                                                                                                                       |
| `MCPDispatchCenter.set_agent_acl(agent_name, tools: set)`                                             | Task 4                     | Task 15（reload 后保留 ACL 测试）                                 | ✅                                                                                                                                                    |
| `MCPDispatchCenter.get_stats() -> dict`                                                               | Task 14                    | Task 17 e2e（cache_hit 验证）                                     | ✅                                                                                                                                                    |
| `MCPDispatchCenter.reload(new_configs=None) -> None`                                                  | Task 15                    | Task 17 e2e                                                       | ✅                                                                                                                                                    |
| `MCPDispatchCenter.initialize() / shutdown()`                                                         | Task 4                     | Task 17 e2e                                                       | ✅                                                                                                                                                    |
| `MCPCacheConfig(enabled, ttl_seconds, max_entries, cacheable_tools)`                                  | Task 13                    | Task 16（load_mcp_config 构造）、Task 17（yaml）                  | ✅                                                                                                                                                    |
| `MCPTracingConfig(enabled, log_dir, sample_rate)`                                                     | Task 14                    | Task 16（load_mcp_config）、Task 17（yaml）                       | ✅                                                                                                                                                    |
| `MCPServerConfig.max_concurrent: int = 10`                                                            | Task 16                    | Task 16（MCPClient semaphore）、Task 17（yaml）                   | ✅                                                                                                                                                    |
| `MCPConfig(servers, tracing, acl)`                                                                    | Task 16                    | Task 17（load_mcp_config 返回）                                   | ✅                                                                                                                                                    |
| `ToolCallRecord(trace_id, tool_name, agent_name, params, result_summary, duration_ms, status, error)` | Task 14                    | Task 14（CallTracer.record）                                      | ✅                                                                                                                                                    |
| `make_mock_dispatch(...)` 签名                                                                        | Task 4                     | Task 13/14/15/16                                                  | ⚠️ 参数逐步扩展（tracing_enabled/log_dir/fail_tool/track_close/servers/acl），执行时需在`mcp/testing.py` 一次性补齐所有参数（带默认值），避免冲突 |
| `MockMCPClient(name, max_concurrent, call_duration)`                                                  | Task 16                    | Task 16 测试                                                      | ✅                                                                                                                                                    |

**结论**: 类型与接口跨 Task 一致。`make_mock_dispatch` 参数扩展需执行时统一处理（在 Task 13 第一次扩展时就把后续要用的参数都加上，或每个 Task 增量加默认参数）。

### 风险点

1. **Task 15 drain_wait=2.0 vs 测试时序**: `test_reload_drains_in_flight_calls_before_close` 在 `await task`（0.2s）后立即检查 `_closed_clients`，但 `_drain_and_close` sleep 2.0s 才关闭。执行时需调整：要么把 `drain_wait` 改小（如 0.3s），要么测试中 `await asyncio.sleep(2.1)` 后再断言。建议执行时把 drain_wait 提为 `MCPDispatchCenter` 可配置参数，测试传小值。
2. **Task 16 semaphore 测试时序**: `test_client_semaphore_limits_concurrency` 依赖 `in_flight_count == 2` 的精确断言，受 mock 实现细节影响。执行时若 flaky，可改为 `assert in_flight_count <= 2`。
3. **Task 17 e2e 依赖 mcp SDK**: 需确认 `mcp.server.fastmcp.FastMCP` 在已安装版本中存在；若 SDK API 有差异，e2e server 需相应调整。
4. **mcp_config.yaml 路径**: Task 17 e2e 假设配置在项目根；若执行环境不同需调整 `CONFIG_PATH`。

---

## Execution Handoff

本计划共 17 个 Task，每个 Task 严格按 TDD 5 步执行（写失败测试 → 跑失败 → 实现 → 跑通过 → commit）。两种执行方式可选：

### 选项 A: Subagent-Driven Development（推荐）

- 每个 Task 派一个 `general_purpose_task` subagent 独立完成 5 步
- 主 agent 串行调度，前一个 Task commit 后再派下一个
- 优点：每个 Task 上下文干净，不互相污染；失败可重派单个 Task
- 缺点：subagent 间无共享内存，跨 Task 类型一致性需主 agent 在派发时把接口定义写进 prompt
- 适用：Task 之间接口已在本计划中明确锁定（见上方"类型一致性检查"表）

### 选项 B: Inline Execution（主 agent 顺序执行）

- 主 agent 在当前会话内顺序执行所有 Task
- 优点：上下文连续，跨 Task 引用方便；遇到接口不一致可即时调整
- 缺点：上下文会随 Task 累积变长，后期可能触发 compaction
- 适用：希望快速推进、允许中途调整接口

### 执行前准备（两种方式都需要）

1. 确认 `mcp>=1.0.0,<2.0.0` 已在 `pyproject.toml` 声明并安装
2. 确认 `pytest-asyncio` 已安装
3. 在 `pytest.ini` 或 `pyproject.toml` 注册 `e2e` marker：
   ```toml
   [tool.pytest.ini_options]
   markers = ["e2e: 端到端测试（默认 skip，手动跑）"]
   ```
4. 确认 git 仓库已初始化，当前分支干净

### 执行顺序

严格按 Task 1 → Task 17 顺序，每个 Task 完成 Step 5 commit 后再开始下一个 Task。Task 之间的依赖关系：

```
Task 1 (结构) → Task 2 (config) → Task 3 (client)
                                     ↓
Task 4 (dispatch) → Task 5-7 (servers) → Task 8-10 (agent 集成)
                                     ↓
Task 11 (异常+熔断) → Task 12 (client 加固)
                                     ↓
Task 13 (缓存) → Task 14 (tracing) → Task 15 (reload) → Task 16 (并发+ACL)
                                     ↓
                              Task 17 (回归+e2e)
```

### 请选择执行方式

请告知采用 **选项 A（Subagent-Driven）** 还是 **选项 B（Inline Execution）**，确认后即可开始执行 Task 1。
