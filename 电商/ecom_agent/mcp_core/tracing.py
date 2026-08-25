"""MCP 调用追踪：记录每次工具调用，提供聚合统计。

- ``ToolCallRecord``：单次调用记录 dataclass。
- ``CallTracer``：记录器，jsonl 落盘 + 内存按 tool_name 聚合 stats。

落盘路径：``<log_dir>/YYYY-MM-DD.jsonl``，每行一条 JSON。
内存统计始终累加（即便 enabled=False 或被采样丢弃），便于在线 debug。
"""
from __future__ import annotations

import json
import random
import threading
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass
class ToolCallRecord:
    """单次 MCP 工具调用记录

    Attributes:
        trace_id: 追踪 ID，复用 session_id
        tool_name: 工具全名（server.tool）
        agent_name: 调用方 Agent 名
        params: 调用参数（已截断）
        result_summary: 结果摘要（已截断）
        duration_ms: 耗时（毫秒）
        status: success | error
        error: 错误信息（成功时为空）
    """
    trace_id: str
    tool_name: str
    agent_name: str
    params: dict
    result_summary: str
    duration_ms: float
    status: str
    error: str = ""


class CallTracer:
    """调用追踪记录器

    线程安全（asyncio 单线程，但锁保护内部 dict 以防跨线程读 stats）。

    落盘：``<log_dir>/YYYY-MM-DD.jsonl``，每行一条 JSON。
    内存：``_stats`` 按 tool_name 聚合 total/success/error/avg_duration_ms。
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
