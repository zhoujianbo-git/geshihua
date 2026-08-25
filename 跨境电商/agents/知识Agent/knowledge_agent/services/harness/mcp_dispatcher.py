"""
MCP 调度中心（Model Context Protocol Dispatcher）
统一管理所有 Harness 工具的注册、调用、链编排和监控
"""

import time
from typing import Dict, Any, List, Callable, Optional
from dataclasses import dataclass


@dataclass
class ToolDefinition:
    """MCP 工具定义"""
    name: str
    description: str
    input_schema: Dict
    handler: Callable
    timeout: float = 10.0
    retry: int = 1


@dataclass
class CallTrace:
    """单次调用追踪记录"""
    tool_name: str
    input_args: Dict
    output: Any
    duration_ms: float
    success: bool
    error: Optional[str] = None


class MCPDispatcher:
    """
    MCP 调度中心

    职责：
    1. 工具注册表（Registry）  — 所有 Harness 模块在这里注册
    2. 单工具调用              — 带超时、重试、追踪
    3. 调用链编排（Chain）     — 多步骤串联，支持 $ 引用前序输出
    4. 监控指标                — 调用次数、错误率、平均耗时
    """

    def __init__(self):
        self._registry: Dict[str, ToolDefinition] = {}
        self._traces: List[CallTrace] = []
        self._metrics: Dict[str, Dict] = {}

    # ───────────────── 工具注册 ─────────────────

    def register(self, tool: ToolDefinition):
        """注册一个 MCP 工具"""
        self._registry[tool.name] = tool
        self._metrics[tool.name] = {"calls": 0, "errors": 0, "total_time_ms": 0}
        print(f"[MCP] 注册工具: {tool.name} — {tool.description}")

    def list_tools(self) -> List[Dict]:
        """返回所有已注册工具的元信息"""
        return [
            {
                "name": t.name,
                "description": t.description,
                "input_schema": t.input_schema,
            }
            for t in self._registry.values()
        ]

    # ───────────────── 单工具调用 ─────────────────

    def call(self, tool_name: str, args: Dict) -> Any:
        """
        调用指定工具，自动记录追踪信息

        Args:
            tool_name: 工具名称
            args:      传给工具 handler 的参数字典

        Returns:
            工具执行结果
        """
        tool = self._registry.get(tool_name)
        if not tool:
            raise ValueError(f"[MCP] 工具不存在: {tool_name}")

        start = time.time()
        self._metrics[tool_name]["calls"] += 1

        for attempt in range(tool.retry + 1):
            try:
                result = tool.handler(**args)
                duration = (time.time() - start) * 1000
                self._metrics[tool_name]["total_time_ms"] += duration
                self._traces.append(CallTrace(
                    tool_name=tool_name, input_args=args,
                    output=result, duration_ms=duration, success=True
                ))
                return result
            except Exception as e:
                if attempt == tool.retry:
                    duration = (time.time() - start) * 1000
                    self._metrics[tool_name]["errors"] += 1
                    self._traces.append(CallTrace(
                        tool_name=tool_name, input_args=args,
                        output=None, duration_ms=duration,
                        success=False, error=str(e)
                    ))
                    raise

    # ───────────────── 调用链编排 ─────────────────

    def execute_chain(self, chain: List[Dict]) -> Dict:
        """
        执行工具调用链（多步骤串联）

        chain 格式：
        [
            {"tool": "intent_classify", "args": {"query": "..."}, "save_as": "step1"},
            {"tool": "query_rewrite",   "args": {"query": "...", "intent": "$step1.intent"}, "save_as": "step2"},
            {"tool": "hybrid_search",   "args": {"queries": "$step2.rewritten_queries"}, "save_as": "step3"}
        ]

        其中 $xxx.yyy 表示引用前序步骤 save_as 名为 xxx 的输出中的 yyy 字段

        Returns:
            所有步骤的输出字典 {save_as_name: result, ...}
        """
        context = {}

        for step in chain:
            tool_name = step["tool"]
            raw_args = step["args"]
            save_as = step.get("save_as", tool_name)

            # 解析 $ 引用，替换为前序步骤的实际输出值
            resolved_args = self._resolve_refs(raw_args, context)

            # 执行工具
            result = self.call(tool_name, resolved_args)
            context[save_as] = result

        return context

    def _resolve_refs(self, args: Dict, context: Dict) -> Dict:
        """
        解析参数中的 $ 引用

        "$step1.intent"     → 取 context["step1"]["intent"]
        "$step2"            → 取 context["step2"]（整个对象）
        "普通字符串"         → 原样返回
        """
        resolved = {}
        for key, value in args.items():
            if isinstance(value, str) and value.startswith("$"):
                parts = value[1:].split(".", 1)
                ref_name = parts[0]
                ref_data = context.get(ref_name)
                if len(parts) == 2 and isinstance(ref_data, dict):
                    resolved[key] = ref_data.get(parts[1])
                else:
                    resolved[key] = ref_data
            else:
                resolved[key] = value
        return resolved

    # ───────────────── 监控指标 ─────────────────

    def get_metrics(self) -> Dict:
        """获取所有工具的调用统计"""
        result = {}
        for name, m in self._metrics.items():
            avg = m["total_time_ms"] / max(m["calls"], 1)
            result[name] = {
                "calls": m["calls"],
                "errors": m["errors"],
                "error_rate": f"{m['errors'] / max(m['calls'], 1) * 100:.1f}%",
                "avg_time_ms": round(avg, 2),
            }
        return result

    def get_traces(self, last_n: int = 50) -> List[Dict]:
        """获取最近 N 条调用追踪"""
        return [
            {
                "tool": t.tool_name,
                "duration_ms": round(t.duration_ms, 2),
                "success": t.success,
                "error": t.error,
            }
            for t in self._traces[-last_n:]
        ]
