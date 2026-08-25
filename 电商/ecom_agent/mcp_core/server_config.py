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
    """从 yaml 加载 server 列表（返回全部，含 enabled=False）"""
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
        result.append(cfg)
    return result


def load_acl(path: str) -> dict[str, list[str]]:
    """从 yaml 加载 ACL（agent_name → 允许调用的工具全名列表）

    支持两种写法：
      - ``agent: {allow: [tool1, tool2]}``
      - ``agent: [tool1, tool2]``
    """
    p = Path(path)
    if not p.exists():
        raise MCPError(f"MCP 配置文件不存在: {path}")
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    acl_raw = data.get("acl") or {}
    result: dict[str, list[str]] = {}
    for agent, entry in acl_raw.items():
        if isinstance(entry, dict):
            result[agent] = list(entry.get("allow") or [])
        elif isinstance(entry, list):
            result[agent] = list(entry)
        else:
            result[agent] = []
    return result
