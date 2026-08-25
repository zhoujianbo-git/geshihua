import pytest

from core.exceptions import (
    EcomAgentError, ConfigError, LLMError, ToolError,
    N8nError, RouterError, HumanInterventionRequired,
    RiskControlError, StateError,
)


def test_base_error_has_code():
    err = EcomAgentError("出错了")
    assert err.code == "ECOM_ERROR"
    assert str(err) == "出错了"


def test_config_error_default():
    err = ConfigError()
    assert err.code == "CONFIG_ERROR"


def test_llm_error_with_provider():
    err = LLMError("请求超时", provider="doubao")
    assert err.code == "LLM_ERROR"
    assert err.provider == "doubao"


def test_tool_error_with_tool_name():
    err = ToolError("查询失败", tool_name="order_api")
    assert err.code == "TOOL_ERROR"
    assert err.tool_name == "order_api"


def test_n8n_error_inherits_tool_error():
    err = N8nError("工作流失败", workflow_id="wf_001")
    assert isinstance(err, ToolError)
    assert err.code == "TOOL_ERROR"
    assert err.tool_name == "n8n"
    assert err.workflow_id == "wf_001"


def test_router_error_code():
    err = RouterError()
    assert err.code == "ROUTER_ERROR"


def test_human_intervention_with_reason():
    err = HumanInterventionRequired(reason="大额退款需审核")
    assert err.code == "HUMAN_INTERVENTION"
    assert err.reason == "大额退款需审核"


def test_risk_control_error_with_level():
    err = RiskControlError(risk_level="high")
    assert err.code == "RISK_CONTROL"
    assert err.risk_level == "high"


def test_state_error_code():
    err = StateError()
    assert err.code == "STATE_ERROR"


def test_all_inherit_from_base():
    for exc_cls in [
        ConfigError, LLMError, ToolError, N8nError,
        RouterError, HumanInterventionRequired,
        RiskControlError, StateError,
    ]:
        assert issubclass(exc_cls, EcomAgentError)


def test_errors_are_raisable():
    with pytest.raises(LLMError) as exc_info:
        raise LLMError("模拟LLM失败")
    assert "模拟LLM失败" in str(exc_info.value)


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
    err = MCPPermissionDeniedError("无权调用", agent_name="service", tool_name="order.get_order")
    assert err.code == "MCP_PERMISSION_DENIED"
    assert err.agent_name == "service"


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
