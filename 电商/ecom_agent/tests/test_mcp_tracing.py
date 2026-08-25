"""Tracing 单测：覆盖 ToolCallRecord + CallTracer 记录 + get_stats 聚合。"""
import asyncio
import json
import time
from pathlib import Path

import pytest

from mcp_core.tracing import ToolCallRecord, CallTracer
from mcp_core.testing import make_mock_dispatch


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
