"""对账引擎基类与数据结构"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ReconcileDiff:
    """一条对账差异"""
    rule: str
    platform: str
    diff_key: str
    diff_type: str
    expected: float = 0.0
    actual: float = 0.0
    severity: str = "low"
    detail: dict[str, Any] = field(default_factory=dict)


class BaseReconciler:
    """对账规则基类"""
    rule: str = "base"

    def reconcile(self, *args, **kwargs) -> list[ReconcileDiff]:
        raise NotImplementedError
