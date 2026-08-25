# MCP 调度中心设计文档

> 日期: 2026-08-04
> 状态: 已批准，待实现

## 1. 背景与目标

### 1.1 现状

当前电商 Agent 项目中，工具调用通过硬编码 import + 构造函数注入完成：

```python
class OrderQueryAgent(BaseAgent):
    def __init__(self, llm=None, order_client=None):
        self.order_client = order_client or MockOrderClient()
```

问题：
- 加新工具需改 Agent 代码并重新部署
- 工具与主服务强耦合，无法独立扩展
- 无法在运行时动态增减工具

### 1.2 目标

引入 MCP（Model Context Protocol）调度中心，实现：
- **工具热插拔**：加/减工具只需改配置 + 加 server 文件，不动 Agent
- **解耦**：工具作为独立进程运行，主服务通过统一协议调用
- **双传输**：开发用 stdio（本地子进程），生产用 SSE/HTTP（远程服务）

### 1.3 范围

MCP 化的工具（有外部状态/IO）：
- `ecom_api/`：订单、商品、物流、库存接口
- `n8n_client/`：N8n webhook 触发与回调
- `rag/`：知识库检索（本期占位）
- `mock/`：订单/商品 Mock 数据（作为 ecom_api 的开发期实现）

不 MCP 化的工具（纯函数无状态）：
- `common/`：脱敏、时间、重试、签名

## 2. 架构

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────┐
│  主服务（LangGraph Agent 进程）                       │
│                                                       │
│  RouterAgent ──→ GuideAgent / OrderQueryAgent / ...  │
│       │              │                                │
│       │              ↓                                │
│       │     MCPDispatchCenter.call_tool(              │
│       │         "order.get_order", {order_id: ...}    │
│       │     )                                          │
│       │              │                                │
│  ┌────┴──────────────┴─────────────────────────┐     │
│  │  MCPDispatchCenter                           │     │
│  │  ├── 工具注册表: {"order.get_order": client} │     │
│  │  ├── MCPClient(order) ── stdio ──┐           │     │
│  │  ├── MCPClient(goods)  ── stdio ──┤           │     │
│  │  └── MCPClient(n8n)    ── stdio ──┤           │     │
│  └────────────────────────────────────┤──────────┘     │
└───────────────────────────────────────┼───────────────┘
                                         │
                    ┌────────────────────┼───────────────┐
                    │                    │               │
              ┌─────┴──────┐    ┌───────┴──────┐  ┌────┴───────┐
              │ Order MCP  │    │ Goods MCP    │  │ N8n MCP    │
              │ Server     │    │ Server       │  │ Server     │
              │            │    │              │  │            │
              │ get_order  │    │ get_goods    │  │ trigger_wf │
              │ list_orders│    │ search_goods │  │            │
              │ update_st  │    │ check_stock  │  │            │
              └────────────┘    └──────────────┘  └────────────┘
              (封装 MockOrderClient)  (MockGoodsClient)  (WebhookClient)
```

### 2.2 调用流程

```
1. Agent 调用 dispatch.call_tool("order.get_order", {"order_id": "ORD001"})
2. DispatchCenter 查工具注册表，找到 "order" server 对应的 MCPClient
3. MCPClient 通过 stdio/SSE 发送 MCP 协议请求: tools/call
4. MCP Server 执行实际工具逻辑（调用 MockOrderClient.get_order）
5. 结果原路返回
```

### 2.3 传输方式

| 方式 | 场景 | 实现 |
|---|---|---|
| stdio | 开发/单机部署 | MCP server 作为子进程，stdin/stdout 通信 |
| SSE | 生产/分布式 | MCP server 作为 HTTP 服务，SSE 长连接通信 |

DispatchCenter 根据配置文件中每个 server 的 `transport` 字段自动选择。

## 3. 组件设计

### 3.1 目录结构

```
mcp/
├── __init__.py
├── dispatch_center.py     # MCPDispatchCenter
├── mcp_client.py          # MCPClient
├── mcp_config.yaml        # server 注册表
└── servers/
    ├── __init__.py
    ├── order_server.py    # 订单工具 MCP server
    ├── goods_server.py    # 商品工具 MCP server
    ├── n8n_server.py      # N8n 工具 MCP server
    └── rag_server.py      # RAG 工具 MCP server（占位）
```

### 3.2 mcp_config.yaml

```yaml
servers:
  - name: order
    transport: stdio            # stdio | sse
    command: python             # stdio 专用
    args: ["-m", "mcp.servers.order_server"]
    # url: http://localhost:9001  # sse 专用
    enabled: true

  - name: goods
    transport: stdio
    command: python
    args: ["-m", "mcp.servers.goods_server"]
    enabled: true

  - name: n8n
    transport: stdio
    command: python
    args: ["-m", "mcp.servers.n8n_server"]
    enabled: true

  - name: rag
    transport: stdio
    command: python
    args: ["-m", "mcp.servers.rag_server"]
    enabled: false
```

### 3.3 MCPClient

封装单个 MCP server 连接。

```python
class MCPClient:
    """单个 MCP server 的连接封装

    支持 stdio（子进程）和 sse（HTTP 长连接）两种传输。
    """

    def __init__(self, config: ServerConfig):
        self.config = config
        self._session: Optional[ClientSession] = None
        self._tools: list[ToolSchema] = []
        self._healthy: bool = False

    async def connect(self) -> None:
        """建立连接并发现工具"""
        if self.config.transport == "stdio":
            # 启动子进程，建立 stdio transport
            transport = stdio_client(server_params)
        else:
            # 建立 SSE 连接
            transport = sse_client(self.config.url)

        self._session = ClientSession(transport)
        await self._session.initialize()
        self._tools = await self._session.list_tools()
        self._healthy = True

    async def call_tool(self, name: str, params: dict) -> Any:
        """调用工具"""
        if not self._healthy:
            raise MCPServerUnavailableError(self.config.name)
        result = await self._session.call_tool(name, params)
        return result

    async def list_tools(self) -> list[ToolSchema]:
        """返回此 server 提供的工具列表"""
        return self._tools

    async def health_check(self) -> bool:
        """心跳检测"""
        ...

    async def disconnect(self) -> None:
        """关闭连接"""
        ...
```

### 3.4 MCPDispatchCenter

中央调度，管理所有 server 连接，提供统一调用入口。

```python
class MCPDispatchCenter:
    """MCP 调度中心

    管理多个 MCP server 连接，提供统一的工具调用接口。
    Agent 只需认 dispatch_center，无需关心工具在哪个 server。
    """

    def __init__(self):
        self._clients: dict[str, MCPClient] = {}        # server_name → client
        self._tool_registry: dict[str, MCPClient] = {}   # "order.get_order" → client

    @classmethod
    def from_config(cls, path: str = "mcp/mcp_config.yaml") -> "MCPDispatchCenter":
        """从 yaml 配置创建"""
        ...

    async def start(self) -> None:
        """连接所有 enabled server，发现工具，构建注册表"""
        for name, client in self._clients.items():
            try:
                await client.connect()
                for tool in await client.list_tools():
                    self._tool_registry[f"{name}.{tool.name}"] = client
            except Exception as e:
                logger.error(f"MCP server {name} 连接失败: {e}")
                # 标记不可用，继续启动其他 server

    async def call_tool(self, full_name: str, params: dict) -> Any:
        """调用工具

        Args:
            full_name: 工具全名，格式 "server_name.tool_name"
                       如 "order.get_order"
            params: 工具参数
        """
        client = self._tool_registry.get(full_name)
        if not client:
            raise MCPToolNotFoundError(full_name)

        _, tool_name = full_name.split(".", 1)
        return await client.call_tool(tool_name, params)

    def list_tools(self) -> list[str]:
        """返回所有可用工具全名"""
        return list(self._tool_registry.keys())

    async def reload(self) -> None:
        """重连所有 server（热插拔入口）"""
        await self.stop()
        await self.start()

    async def stop(self) -> None:
        """关闭所有连接"""
        for client in self._clients.values():
            await client.disconnect()
        self._tool_registry.clear()
```

### 3.5 MCP Server 实现

以 `order_server.py` 为例：

```python
"""订单工具 MCP server

封装 MockOrderClient，通过 MCP 协议暴露工具。
"""
from mcp.server import Server
from tools.mock.mock_order import MockOrderClient

server = Server("order")
order_client = MockOrderClient()

@server.tool()
async def get_order(order_id: str) -> dict:
    """查询订单详情"""
    return await order_client.get_order(order_id)

@server.tool()
async def list_orders(user_id: str) -> list[dict]:
    """查询用户订单列表"""
    return await order_client.list_orders(user_id)

@server.tool()
async def update_status(order_id: str, status: str) -> dict:
    """更新订单状态"""
    return await order_client.update_status(order_id, status)

if __name__ == "__main__":
    server.run(transport="stdio")
```

其他 server（goods/n8n/rag）同理，封装对应的工具类。

### 3.6 工具命名规范

`{server_name}.{tool_name}`

| 工具全名 | server | 工具 | 底层实现 |
|---|---|---|---|
| `order.get_order` | order | get_order | MockOrderClient.get_order |
| `order.list_orders` | order | list_orders | MockOrderClient.list_orders |
| `order.update_status` | order | update_status | MockOrderClient.update_status |
| `goods.get_goods` | goods | get_goods | MockGoodsClient.get_goods |
| `goods.search_goods` | goods | search_goods | MockGoodsClient.search_goods |
| `goods.check_stock` | goods | check_stock | MockGoodsClient.check_stock |
| `n8n.trigger_workflow` | n8n | trigger_workflow | WebhookClient.trigger_workflow |

## 4. Agent 集成

### 4.1 BaseAgent 改动

```python
class BaseAgent(ABC):
    def __init__(self, llm=None, mcp=None):
        self.llm = llm or create_llm()
        self.mcp = mcp  # MCPDispatchCenter 实例（可选，测试时可不传）
```

### 4.2 Agent 调用改动

以 OrderQueryAgent 为例：

```python
# 改前
class OrderQueryAgent(BaseAgent):
    def __init__(self, llm=None, order_client=None):
        super().__init__(llm)
        self.order_client = order_client or MockOrderClient()

    async def run(self, state):
        order = await self.order_client.get_order(order_id)

# 改后
class OrderQueryAgent(BaseAgent):
    async def run(self, state):
        order = await self.mcp.call_tool("order.get_order", {"order_id": order_id})
```

构造函数不再接收 order_client，统一走 dispatch_center。

### 4.3 graph_registry 改动

```python
async def build_graph(llm=None, mcp=None):
    if mcp is None:
        mcp = MCPDispatchCenter.from_config()
        await mcp.start()

    router = RouterAgent(llm=llm, mcp=mcp)
    guide = GuideAgent(llm=llm, mcp=mcp)
    order_query = OrderQueryAgent(llm=llm, mcp=mcp)
    ...
```

### 4.4 兼容性

- 测试环境注入 MockMCPDispatchCenter（模拟工具调用，不走真实子进程）
- 现有 242 项测试需适配（把直接工具调用改为 mock dispatch 注入）

### 4.5 LangGraph 与 MCP 调度的绑定关系

#### 生命周期绑定

```
应用启动
  ↓
graph_registry.build_graph()
  ↓
创建 MCPDispatchCenter.from_config()  ← MCP 生命周期与图绑定
  ↓
await dispatch.start()                ← 连接所有 server、发现工具
  ↓
注入 dispatch 到所有 Agent（mcp=dispatch）
  ↓
编译 LangGraph 图
  ↓
graph.ainvoke(state)                  ← 每轮对话时，Agent 通过 dispatch 调工具
  ↓
应用关闭
  ↓
await dispatch.stop()                 ← 关闭所有 server 连接
```

#### 职责边界

| 层 | 职责 | 不做的事 |
|---|---|---|
| LangGraph | 状态流转、节点路由、条件分支 | 不直接调工具 |
| Agent 节点 | 业务逻辑、LLM 调用、决定调哪个工具 | 不管理 server 连接 |
| MCPDispatchCenter | 工具发现、调用、熔断/缓存/ACL | 不做业务逻辑 |
| MCPClient | 单 server 连接、协议通信 | 不做路由决策 |

#### 状态传递

```
EcomState.session_id → 作为 trace_id 传入 dispatch
                     → Agent 调 call_tool 时附带 agent_name=self.name
                     → dispatch 记录日志时带上 trace_id
                     → 可追溯完整链路：用户消息 → 路由 → Agent → MCP → 工具
```

#### 单例与注入

- `MCPDispatchCenter` 在一次 `build_graph()` 调用中创建一次，所有 Agent 共享同一实例
- `graph_registry` 持有 dispatch 引用，应用关闭时调 `dispatch.stop()`
- `main.py` / `server.py` 调用 `build_graph()` 后，dispatch 随图生命周期存在

```python
# graph_registry.py
_compiled_graph = None
_dispatch: Optional[MCPDispatchCenter] = None

async def build_graph(llm=None, mcp=None):
    global _dispatch
    if mcp is None:
        _dispatch = MCPDispatchCenter.from_config()
        await _dispatch.start()
    else:
        _dispatch = mcp
    # 注入到所有 Agent
    ...

async def shutdown():
    """应用关闭时调用"""
    global _dispatch
    if _dispatch:
        await _dispatch.stop()
        _dispatch = None
```

## 5. 异常体系

新增 MCP 相关异常（继承现有 EcomAgentError）：

```python
class MCPError(EcomAgentError):
    """MCP 调度层基础异常"""
    code = "MCP_ERROR"

class MCPServerUnavailableError(MCPError):
    """MCP server 不可用（进程崩溃/连接断开/熔断器开启）"""
    code = "MCP_SERVER_UNAVAILABLE"

class MCPToolNotFoundError(MCPError):
    """请求的工具不存在"""
    code = "MCP_TOOL_NOT_FOUND"

class MCPToolError(MCPError):
    """工具执行报错（包裹底层异常）"""
    code = "MCP_TOOL_EXECUTION_ERROR"

class MCPTimeoutError(MCPError):
    """工具调用超时"""
    code = "MCP_TIMEOUT"

class MCPPermissionDeniedError(MCPError):
    """Agent 无权调用该工具"""
    code = "MCP_PERMISSION_DENIED"

class MCPConcurrencyLimitError(MCPError):
    """超出并发限制"""
    code = "MCP_CONCURRENCY_LIMIT"
```

### 错误处理策略

| 场景 | 异常 | DispatchCenter 行为 | Agent 行为 |
|---|---|---|---|
| server 连接失败 | MCPServerUnavailableError | 标记不可用，继续服务其他 server | 捕获，返回友好提示 |
| 熔断器开启 | MCPServerUnavailableError | fast-fail，不实际发请求 | 捕获，降级处理 |
| 工具名不存在 | MCPToolNotFoundError | 直接抛出 | Agent 捕获，引导用户 |
| 工具执行报错 | MCPToolError | 包裹原异常抛出 | Agent 按业务降级 |
| 调用超时 | MCPTimeoutError | 取消请求，记录熔断计数 | Agent 捕获，提示重试 |
| 权限不足 | MCPPermissionDeniedError | 直接抛出 | 不应发生（配置错误） |
| 并发超限 | MCPConcurrencyLimitError | 排队等待或拒绝 | Agent 捕获，提示稍后重试 |

## 5.5 生产加固模块

### 5.5.1 熔断器（Circuit Breaker）

每个 MCPClient 内置熔断器，防止 server 故障时雪崩。

```python
class CircuitBreaker:
    """熔断器：连续失败 N 次后开启，冷却期后半开试探

    状态机：closed（正常）→ open（熔断）→ half_open（试探）→ closed/open
    """
    def __init__(self, fail_threshold: int = 5, cooldown_seconds: float = 30.0):
        self.fail_threshold = fail_threshold
        self.cooldown_seconds = cooldown_seconds
        self._fail_count = 0
        self._state = "closed"     # closed | open | half_open
        self._opened_at: float = 0

    def can_call(self) -> bool:
        """是否允许发起调用"""
        if self._state == "closed":
            return True
        if self._state == "open":
            if time.time() - self._opened_at > self.cooldown_seconds:
                self._state = "half_open"
                return True
            return False
        # half_open: 只允许一次试探
        return True

    def on_success(self) -> None:
        self._fail_count = 0
        self._state = "closed"

    def on_failure(self) -> None:
        self._fail_count += 1
        if self._fail_count >= self.fail_threshold:
            self._state = "open"
            self._opened_at = time.time()
```

熔断器配置在 `mcp_config.yaml` 中按 server 覆盖：

```yaml
servers:
  - name: order
    transport: stdio
    command: python
    args: ["-m", "mcp.servers.order_server"]
    enabled: true
    circuit_breaker:          # 可选，不配用默认值
      fail_threshold: 5
      cooldown_seconds: 30
```

### 5.5.2 链路监控（Tracing）

DispatchCenter 记录每次工具调用的全链路日志：

```python
@dataclass
class ToolCallRecord:
    """单次工具调用记录"""
    trace_id: str           # 贯穿 LangGraph → Agent → MCP 的唯一 ID
    tool_name: str          # "order.get_order"
    server_name: str        # "order"
    params: dict            # 调用参数（脱敏后）
    result: Any             # 返回值（或异常信息）
    duration_ms: float      # 耗时
    success: bool           # 是否成功
    timestamp: str          # ISO 时间戳
```

- `trace_id` 从 LangGraph state 的 `session_id` + 调用序号生成
- 调用日志写入 `logs/mcp_call/` 目录（复用现有 log_config）
- 暴露 `dispatch.get_stats()` 返回聚合统计（各 server 调用次数/成功率/平均耗时）

### 5.5.3 缓存（Caching）

对幂等读工具（如 `get_order`、`get_goods`）启用结果缓存：

```yaml
servers:
  - name: order
    # ...
    cache:
      enabled: true
      ttl_seconds: 60       # 缓存有效期
      max_entries: 1000     # 最大缓存条数
      cacheable_tools:      # 哪些工具可缓存
        - get_order
        - list_orders
```

```python
class ToolCache:
    """简易 TTL 缓存"""
    def __init__(self, ttl: float, max_entries: int):
        self._store: dict[str, tuple[Any, float]] = {}  # key → (value, expire_at)
        ...

    def get(self, key: str) -> Optional[Any]: ...
    def set(self, key: str, value: Any) -> None: ...
    def invalidate(self, pattern: str = "*") -> None: ...
```

缓存 key = `f"{tool_name}:{hash(params)}"`。写工具（如 `update_status`）不缓存且自动失效相关读缓存。

### 5.5.4 权限隔离（ACL）

每个 Agent 只能调用白名单内的工具，防止越权：

```yaml
# mcp_config.yaml 新增 acl 段
acl:
  guide_agent:
    allow: ["goods.get_goods", "goods.search_goods"]
  order_query_agent:
    allow: ["order.get_order", "order.list_orders"]
  aftersale_agent:
    allow: ["order.get_order", "n8n.trigger_workflow"]
  risk_control_agent:
    allow: ["order.get_order"]
```

```python
class MCPDispatchCenter:
    def set_agent_acl(self, agent_name: str, allowed_tools: list[str]) -> None:
        """设置 Agent 的工具访问白名单"""
        self._acl[agent_name] = set(allowed_tools)

    async def call_tool(self, full_name: str, params: dict, *, agent_name: str = "") -> Any:
        if agent_name and agent_name in self._acl:
            if full_name not in self._acl[agent_name]:
                raise MCPPermissionDeniedError(f"{agent_name} 无权调用 {full_name}")
        ...
```

BaseAgent 在调用时自动传入 `agent_name=self.name`。

### 5.5.5 并发安全

**连接级并发控制**：每个 server 限制最大并发调用数（信号量）：

```yaml
servers:
  - name: order
    max_concurrent: 10      # 单 server 最大并发调用数
```

```python
class MCPClient:
    def __init__(self, config):
        self._semaphore = asyncio.Semaphore(config.max_concurrent)

    async def call_tool(self, name, params):
        async with self._semaphore:
            # 实际调用
            ...
```

**DispatchCenter 线程安全**：
- `_tool_registry` 在 `start()` 后只读，`reload()` 时整体替换（不就地修改）
- 所有状态变更通过 `asyncio.Lock` 保护

## 5.6 超时控制

三层超时，从外到内逐层收紧：

```yaml
servers:
  - name: order
    connect_timeout: 5.0      # 连接建立超时
    tool_timeout: 10.0        # 单次工具调用超时
    health_check_interval: 60  # 健康检查间隔（秒），0 表示不检查
```

```python
class MCPClient:
    async def call_tool(self, name, params):
        try:
            return await asyncio.wait_for(
                self._session.call_tool(name, params),
                timeout=self.config.tool_timeout,
            )
        except asyncio.TimeoutError:
            self._breaker.on_failure()
            raise MCPTimeoutError(f"{self.config.name}.{name} 超时 ({self.config.tool_timeout}s)")
```

## 5.7 故障自愈

MCPClient 内置健康检查 + 自动重连：

```python
class MCPClient:
    async def _health_loop(self):
        """后台健康检查循环"""
        while self._running:
            await asyncio.sleep(self.config.health_check_interval)
            try:
                await self._session.ping()
                self._healthy = True
            except Exception:
                self._healthy = False
                logger.warning(f"MCP server {self.config.name} 健康检查失败，尝试重连")
                await self._reconnect()

    async def _reconnect(self, max_retries: int = 3):
        """指数退避重连"""
        for attempt in range(max_retries):
            wait = 2 ** attempt  # 1s, 2s, 4s
            await asyncio.sleep(wait)
            try:
                await self.disconnect()
                await self.connect()
                logger.info(f"MCP server {self.config.name} 重连成功")
                return
            except Exception as e:
                logger.error(f"重连失败 (attempt {attempt+1}): {e}")
        # 重连耗尽，标记不可用，等下次健康检查再试
        self._healthy = False
```

## 5.8 灰度重载（Graceful Reload）

`reload()` 不中断在途调用：

```python
class MCPDispatchCenter:
    async def reload(self, server_name: str = None):
        """灰度重载：不中断在途调用

        策略：
        1. 创建新 client 连接
        2. 新连接成功后，原子替换注册表中的旧 client
        3. 旧 client 延迟关闭（等待在途调用完成，最多等 grace_period 秒）
        """
        if server_name:
            await self._reload_one(server_name)
        else:
            for name in list(self._clients.keys()):
                await self._reload_one(name)

    async def _reload_one(self, name: str, grace_period: float = 30.0):
        old_client = self._clients[name]
        new_client = MCPClient(old_client.config)
        await new_client.connect()

        # 原子替换注册表
        async with self._lock:
            for tool_name, client in self._tool_registry.items():
                if client is old_client:
                    self._tool_registry[tool_name] = new_client
            self._clients[name] = new_client

        # 旧 client 延迟关闭
        asyncio.create_task(self._drain_and_close(old_client, grace_period))

    async def _drain_and_close(self, client: MCPClient, grace_period: float):
        """等待在途调用完成或超时后关闭"""
        deadline = time.time() + grace_period
        while time.time() < deadline:
            if client.in_flight == 0:
                break
            await asyncio.sleep(0.5)
        await client.disconnect()


## 6. 测试策略

### 6.1 Mock MCP Server

测试用 in-process mock server，不走真实子进程：

```python
class MockMCPServer:
    """测试用 mock MCP server，直接注册工具回调"""
    def __init__(self):
        self._tools = {}
    def register(self, name, handler):
        self._tools[name] = handler
    async def call_tool(self, name, params):
        return await self._tools[name](**params)
```

### 6.2 测试覆盖

| 测试文件 | 覆盖内容 |
|---|---|
| tests/test_mcp_client.py | MCPClient 连接/发现/调用/断开/健康检查 |
| tests/test_mcp_dispatch.py | DispatchCenter 多 server 注册/发现/调用/故障隔离/热重载 |
| tests/test_mcp_servers.py | 各 MCP server 工具正确性 |
| tests/test_agents.py | 适配 mock dispatch center 注入 |

## 7. 依赖

```txt
# requirements.txt 新增
mcp>=1.0.0
```

## 8. 实现顺序

**Phase A — 核心调度（最小可用）**
1. `core/exceptions.py` — 新增 7 个 MCP 异常类
2. `mcp/mcp_client.py` — MCPClient（stdio + SSE 连接封装、超时控制）
3. `mcp/dispatch_center.py` — MCPDispatchCenter（注册表 + 调度 + ACL）
4. `mcp/mcp_config.yaml` — server 配置（含超时/并发/ACL）
5. `mcp/servers/order_server.py` — 订单 MCP server（验证链路）
6. `mcp/servers/goods_server.py` + `n8n_server.py` — 其余 server
7. `BaseAgent` + 5 个 Agent 适配
8. `graph_registry` 适配（生命周期绑定 + shutdown）
9. 测试全量适配 + 新增 MCP 测试
10. 端到端验证（CLI 跑通真实 MCP 调用）

**Phase B — 生产加固**
11. `mcp/circuit_breaker.py` — 熔断器
12. MCPClient 集成熔断器 + 健康检查 + 自动重连
13. `mcp/tool_cache.py` — 结果缓存（TTL + 自动失效）
14. `mcp/tracing.py` — 链路监控（ToolCallRecord + 日志 + get_stats）
15. DispatchCenter 灰度重载（不中断在途调用）
16. 并发安全（信号量 + asyncio.Lock）
17. 生产加固测试 + 全量回归
