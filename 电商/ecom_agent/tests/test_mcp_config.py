"""ServerConfig + yaml 加载测试"""
import pytest

from mcp_core.server_config import ServerConfig, load_server_configs, load_acl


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
