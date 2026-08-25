"""MCP Tracing 配置

控制调用追踪的开关、落盘目录与采样率。
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class MCPTracingConfig:
    """调用追踪配置

    Attributes:
        enabled: 是否开启追踪（落盘 + 内存统计）
        log_dir: jsonl 落盘目录，按日期切分文件
        sample_rate: 采样率 0.0~1.0，仅影响落盘，不影响内存 stats 累加
    """
    enabled: bool = True
    log_dir: str = "logs/mcp_call"
    sample_rate: float = 1.0
