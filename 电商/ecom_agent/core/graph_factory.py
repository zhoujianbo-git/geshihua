"""LangGraph 图工厂

提供节点注册、边连接、条件路由、编译能力。
阶段 2 仅搭建骨架，具体业务节点在阶段 3 注册。
"""

from __future__ import annotations

from typing import Any, Callable, Optional

from langgraph.graph import END, START, StateGraph

from core.checkpoint_adapter import CheckpointAdapter, default_adapter
from core.exceptions import RouterError, StateError
from core.state_schema import EcomState


# 节点函数类型：接收 EcomState，返回部分更新
NodeFunc = Callable[[EcomState], dict[str, Any]]
# 路由函数类型：接收 EcomState，返回下一节点名
RouterFunc = Callable[[EcomState], str]


class GraphFactory:
    """LangGraph 图工厂

    用法：
        factory = GraphFactory()
        factory.register_node("router", router_node)
        factory.register_node("service", guide_node)
        factory.set_entry("router")
        factory.add_conditional_edge("router", route_fn, {"service": "service", ...})
        factory.add_edge("service", END)
        graph = factory.build()
    """

    def __init__(self, state_type: type = EcomState, checkpoint: Optional[CheckpointAdapter] = None):
        self._state_type = state_type
        self._checkpoint = checkpoint or default_adapter
        self._nodes: dict[str, NodeFunc] = {}
        self._entry: Optional[str] = None
        self._edges: list[tuple[str, str]] = []
        self._conditional_edges: list[tuple[str, RouterFunc, dict[str, str]]] = []

    def register_node(self, name: str, fn: NodeFunc) -> "GraphFactory":
        """注册节点"""
        if not name:
            raise StateError("节点名不能为空")
        if name in (START, END):
            raise StateError(f"节点名不能使用保留字: {name}")
        self._nodes[name] = fn
        return self

    def unregister_node(self, name: str) -> bool:
        """移除节点（同时移除关联边）"""
        if name not in self._nodes:
            return False
        del self._nodes[name]
        self._edges = [(f, t) for f, t in self._edges if f != name and t != name]
        self._conditional_edges = [
            (f, r, m) for f, r, m in self._conditional_edges if f != name
        ]
        if self._entry == name:
            self._entry = None
        return True

    def set_entry(self, name: str) -> "GraphFactory":
        """设置入口节点"""
        if name not in self._nodes:
            raise StateError(f"入口节点未注册: {name}")
        self._entry = name
        return self

    def add_edge(self, from_node: str, to_node: str) -> "GraphFactory":
        """添加固定边"""
        self._validate_node(from_node)
        if to_node != END and to_node not in self._nodes:
            raise StateError(f"目标节点未注册: {to_node}")
        self._edges.append((from_node, to_node))
        return self

    def add_conditional_edge(
        self, from_node: str, router: RouterFunc, mapping: dict[str, str]
    ) -> "GraphFactory":
        """添加条件路由边

        Args:
            from_node: 源节点
            router: 路由函数，返回下一节点名（需在 mapping keys 中）
            mapping: {router返回值: 目标节点名}
        """
        self._validate_node(from_node)
        for target in mapping.values():
            if target != END and target not in self._nodes:
                raise StateError(f"路由目标节点未注册: {target}")
        self._conditional_edges.append((from_node, router, mapping))
        return self

    def build(self):
        """编译生成可执行 graph"""
        if not self._entry:
            raise StateError("未设置入口节点")
        if not self._nodes:
            raise StateError("无已注册节点")

        graph = StateGraph(self._state_type)
        for name, fn in self._nodes.items():
            graph.add_node(name, fn)
        graph.set_entry_point(self._entry)
        for from_node, to_node in self._edges:
            graph.add_edge(from_node, to_node)
        for from_node, router, mapping in self._conditional_edges:
            graph.add_conditional_edges(from_node, router, mapping)
        return graph.compile()

    def list_nodes(self) -> list[str]:
        return list(self._nodes.keys())

    def list_edges(self) -> list[tuple[str, str]]:
        return list(self._edges)

    def _validate_node(self, name: str) -> None:
        if name not in self._nodes:
            raise StateError(f"节点未注册: {name}")


# 全局默认工厂
default_factory = GraphFactory()
