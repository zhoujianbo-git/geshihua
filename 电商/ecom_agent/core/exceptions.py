"""电商 Agent 系统基础异常体系

所有业务异常继承自 EcomAgentError，便于上层统一捕获与处理。
"""


class EcomAgentError(Exception):
    """所有电商 Agent 异常的基类"""

    def __init__(self, message: str = "", *, code: str = "ECOM_ERROR"):
        self.message = message
        self.code = code
        super().__init__(message)


class ConfigError(EcomAgentError):
    """配置加载或校验异常"""

    def __init__(self, message: str = "配置错误"):
        super().__init__(message, code="CONFIG_ERROR")


class LLMError(EcomAgentError):
    """LLM 调用异常（请求失败、响应解析失败、超时等）"""

    def __init__(self, message: str = "LLM 调用失败", *, provider: str = ""):
        self.provider = provider
        super().__init__(message, code="LLM_ERROR")


class ToolError(EcomAgentError):
    """工具调用异常（电商 API、RAG、N8n 等）"""

    def __init__(self, message: str = "工具调用失败", *, tool_name: str = ""):
        self.tool_name = tool_name
        super().__init__(message, code="TOOL_ERROR")


class N8nError(ToolError):
    """N8n 工作流调用异常"""

    def __init__(self, message: str = "N8n 调用失败", *, workflow_id: str = ""):
        self.workflow_id = workflow_id
        super().__init__(message, tool_name="n8n")


class ApprovalError(ToolError):
    """飞书审批 API 异常（未配置审批定义 / 创建实例失败等）"""

    def __init__(self, message: str = "飞书审批调用失败"):
        super().__init__(message, tool_name="approval")


class RouterError(EcomAgentError):
    """路由识别异常（意图无法识别、路由目标缺失等）"""

    def __init__(self, message: str = "路由异常"):
        super().__init__(message, code="ROUTER_ERROR")


class HumanInterventionRequired(EcomAgentError):
    """需要人工介入（触发 human-in-loop 暂停）"""

    def __init__(self, message: str = "需要人工介入", *, reason: str = ""):
        self.reason = reason
        super().__init__(message, code="HUMAN_INTERVENTION")


class RiskControlError(EcomAgentError):
    """风控拦截异常"""

    def __init__(self, message: str = "风控拦截", *, risk_level: str = "high"):
        self.risk_level = risk_level
        super().__init__(message, code="RISK_CONTROL")


class StateError(EcomAgentError):
    """状态读写异常（状态缺失、类型不匹配等）"""

    def __init__(self, message: str = "状态异常"):
        super().__init__(message, code="STATE_ERROR")


# ===== MCP 调度层异常 =====


class MCPError(EcomAgentError):
    """MCP 调度层基础异常"""

    def __init__(self, message: str = "MCP 调度异常", *, code: str = "MCP_ERROR"):
        super().__init__(message, code=code)


class MCPServerUnavailableError(MCPError):
    """MCP server 不可用（进程崩溃/连接断开/熔断器开启）"""

    def __init__(self, server_name: str = ""):
        self.server_name = server_name
        super().__init__(f"MCP server 不可用: {server_name}", code="MCP_SERVER_UNAVAILABLE")


class MCPToolNotFoundError(MCPError):
    """请求的工具不存在"""

    def __init__(self, tool_name: str = ""):
        self.tool_name = tool_name
        super().__init__(f"MCP 工具不存在: {tool_name}", code="MCP_TOOL_NOT_FOUND")


class MCPToolError(MCPError):
    """工具执行报错（包裹底层异常）"""

    def __init__(self, message: str = "工具执行失败", *, tool_name: str = ""):
        self.tool_name = tool_name
        super().__init__(message, code="MCP_TOOL_EXECUTION_ERROR")


class MCPTimeoutError(MCPError):
    """工具调用超时"""

    def __init__(self, message: str = "工具调用超时", *, tool_name: str = "", timeout: float = 0.0):
        self.tool_name = tool_name
        self.timeout = timeout
        super().__init__(message, code="MCP_TIMEOUT")


class MCPPermissionDeniedError(MCPError):
    """Agent 无权调用该工具"""

    def __init__(self, message: str = "权限不足", *, agent_name: str = "", tool_name: str = ""):
        self.agent_name = agent_name
        self.tool_name = tool_name
        super().__init__(message, code="MCP_PERMISSION_DENIED")


class MCPConcurrencyLimitError(MCPError):
    """超出并发限制"""

    def __init__(self, message: str = "并发超限", *, server_name: str = ""):
        self.server_name = server_name
        super().__init__(message, code="MCP_CONCURRENCY_LIMIT")
