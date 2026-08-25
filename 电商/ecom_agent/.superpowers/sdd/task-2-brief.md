# Task 2 Brief: 对账引擎（A 订单vs支付 + C 广告ROAS）

> **项目位置**: `c:\Users\32584\Desktop\电商\ecom_agent`
> **分支**: `feat/m5-sync-agent` (BASE = 96a146a，Task 1 已完成)
> **语言**: 中文注释、中文 commit message

## 全局约束

- 对账规则：A 订单vs支付（必做）+ C 广告ROAS（必做）；B 库存vs销量（不做）
- 规则独立可插拔：加新规则只需继承 BaseReconciler 实现 reconcile()
- 沿用 ecom_agent 惯例：中文注释、`config.log_config.get_logger()`
- Task 1 已完成：`core/sync_data/` 模块可用（但本 task 不依赖）

## 文件清单

- Create: `ecom_agent/core/reconcile/__init__.py`
- Create: `ecom_agent/core/reconcile/base.py`
- Create: `ecom_agent/core/reconcile/order_vs_payment.py`
- Create: `ecom_agent/core/reconcile/ad_roas.py`
- Test: `ecom_agent/tests/test_reconcile_order_payment.py`
- Test: `ecom_agent/tests/test_reconcile_roas.py`

## 接口契约

- Consumes: `list[dict]` 订单/支付/广告 raw 数据（来自 loader 或 n8n 回调）
- Produces: `ReconcileDiff` dataclass 列表
- Produces: `OrderVsPaymentReconciler.reconcile(orders, payments) -> list[ReconcileDiff]`
- Produces: `AdRoasReconciler.reconcile(ad_spends, orders) -> list[ReconcileDiff]`

## Step 1: ReconcileDiff + 基类 (`__init__.py` + `base.py`)

`__init__.py`:
```python
"""M5 对账引擎"""
```

`base.py`:
```python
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
```

## Step 2: OrderVsPaymentReconciler (`order_vs_payment.py`)

```python
"""A 规则：订单 vs 支付

3 类差异：
1. 缺支付（订单有但支付无）→ high
2. 多余支付（支付有但订单无）→ medium
3. 金额不一致（|差|>0.01）→ high
"""
from __future__ import annotations
from core.reconcile.base import BaseReconciler, ReconcileDiff


class OrderVsPaymentReconciler(BaseReconciler):
    rule = "order_vs_payment"

    def reconcile(self, orders: list[dict], payments: list[dict]) -> list[ReconcileDiff]:
        diffs: list[ReconcileDiff] = []
        order_map = {o["platform_order_id"]: o for o in orders}
        payment_map = {p["platform_order_id"]: p for p in payments}

        # 1. 缺支付
        for oid, order in order_map.items():
            if oid not in payment_map:
                diffs.append(ReconcileDiff(
                    rule=self.rule,
                    platform=order.get("platform", "unknown"),
                    diff_key=oid,
                    diff_type="missing_payment",
                    expected=order.get("amount", 0.0),
                    actual=0.0,
                    severity="high",
                    detail={"reason": "订单存在但支付记录缺失", "order": order},
                ))

        # 2. 多余支付
        for pid, payment in payment_map.items():
            if pid not in order_map:
                diffs.append(ReconcileDiff(
                    rule=self.rule,
                    platform=payment.get("platform", "unknown"),
                    diff_key=pid,
                    diff_type="extra_payment",
                    expected=0.0,
                    actual=payment.get("amount", 0.0),
                    severity="medium",
                    detail={"reason": "支付存在但订单缺失（疑似退款时序错乱）", "payment": payment},
                ))

        # 3. 金额不一致
        for oid in order_map.keys() & payment_map.keys():
            o_amt = float(order_map[oid].get("amount", 0.0))
            p_amt = float(payment_map[oid].get("amount", 0.0))
            if abs(o_amt - p_amt) > 0.01:
                diffs.append(ReconcileDiff(
                    rule=self.rule,
                    platform=order_map[oid].get("platform", "unknown"),
                    diff_key=oid,
                    diff_type="amount_mismatch",
                    expected=o_amt,
                    actual=p_amt,
                    severity="high",
                    detail={"reason": f"金额差异 {o_amt - p_amt:.2f}"},
                ))

        return diffs
```

## Step 3: AdRoasReconciler (`ad_roas.py`)

```python
"""C 规则：广告 ROAS

按 SKU 聚合：广告花费 vs 该 SKU 订单收入
ROAS = revenue / ad_spend
- ROAS < 1.0 = 亏损（high，立即停投）
- ROAS 1.0-2.0 = 持平偏弱（medium，观察）
- ROAS > 2.0 = 正常（不产生 diff）
"""
from __future__ import annotations
from collections import defaultdict
from core.reconcile.base import BaseReconciler, ReconcileDiff


class AdRoasReconciler(BaseReconciler):
    rule = "ad_roas"

    def __init__(self, low_threshold: float = 1.0, medium_threshold: float = 2.0):
        self._low = low_threshold
        self._medium = medium_threshold

    def reconcile(self, ad_spends: list[dict], orders: list[dict]) -> list[ReconcileDiff]:
        spend_by_sku: dict[str, float] = defaultdict(float)
        for ad in ad_spends:
            spend_by_sku[ad["sku"]] += float(ad.get("spend", 0.0))

        revenue_by_sku: dict[str, float] = defaultdict(float)
        for o in orders:
            revenue_by_sku[o["sku"]] += float(o.get("amount", 0.0))

        diffs: list[ReconcileDiff] = []
        for sku, spend in spend_by_sku.items():
            revenue = revenue_by_sku.get(sku, 0.0)
            if spend <= 0:
                continue
            roas = revenue / spend

            if roas < self._low:
                diffs.append(ReconcileDiff(
                    rule=self.rule,
                    platform="google_ads",
                    diff_key=sku,
                    diff_type="low_roas",
                    expected=spend,
                    actual=revenue,
                    severity="high",
                    detail={"roas": round(roas, 3), "reason": f"ROAS={roas:.2f} < 1.0 亏损广告，建议立即停投"},
                ))
            elif roas < self._medium:
                diffs.append(ReconcileDiff(
                    rule=self.rule,
                    platform="google_ads",
                    diff_key=sku,
                    diff_type="low_roas",
                    expected=spend,
                    actual=revenue,
                    severity="medium",
                    detail={"roas": round(roas, 3), "reason": f"ROAS={roas:.2f} 持平偏弱，建议观察"},
                ))

        return diffs
```

## Step 4: 测试 + 跑通 + commit

`tests/test_reconcile_order_payment.py`:
```python
from core.reconcile.order_vs_payment import OrderVsPaymentReconciler


def test_no_diff_when_all_match():
    orders = [{"platform":"amazon","platform_order_id":"O1","amount":100.0,"sku":"A"}]
    payments = [{"platform":"amazon","platform_order_id":"O1","amount":100.0}]
    assert OrderVsPaymentReconciler().reconcile(orders, payments) == []


def test_missing_payment_high():
    orders = [{"platform":"amazon","platform_order_id":"O1","amount":100.0,"sku":"A"}]
    diffs = OrderVsPaymentReconciler().reconcile(orders, [])
    assert len(diffs) == 1
    assert diffs[0].diff_type == "missing_payment"
    assert diffs[0].severity == "high"


def test_extra_payment_medium():
    payments = [{"platform":"amazon","platform_order_id":"P1","amount":50.0}]
    diffs = OrderVsPaymentReconciler().reconcile([], payments)
    assert len(diffs) == 1
    assert diffs[0].diff_type == "extra_payment"
    assert diffs[0].severity == "medium"


def test_amount_mismatch_high():
    orders = [{"platform":"amazon","platform_order_id":"O1","amount":100.0,"sku":"A"}]
    payments = [{"platform":"amazon","platform_order_id":"O1","amount":99.0}]
    diffs = OrderVsPaymentReconciler().reconcile(orders, payments)
    assert len(diffs) == 1
    assert diffs[0].diff_type == "amount_mismatch"
    assert diffs[0].severity == "high"
```

`tests/test_reconcile_roas.py`:
```python
from core.reconcile.ad_roas import AdRoasReconciler


def test_roas_loss_high():
    diffs = AdRoasReconciler().reconcile(
        [{"sku":"A","spend":100.0}],
        [{"sku":"A","amount":30.0}],
    )
    assert len(diffs) == 1
    assert diffs[0].severity == "high"
    assert diffs[0].detail["roas"] == 0.3


def test_roas_medium():
    diffs = AdRoasReconciler().reconcile(
        [{"sku":"A","spend":100.0}],
        [{"sku":"A","amount":150.0}],
    )
    assert len(diffs) == 1
    assert diffs[0].severity == "medium"


def test_roas_normal_no_diff():
    diffs = AdRoasReconciler().reconcile(
        [{"sku":"A","spend":100.0}],
        [{"sku":"A","amount":600.0}],
    )
    assert diffs == []
```

Run: `pytest ecom_agent/tests/test_reconcile_*.py -v`
Expected: 7 个测试全过

Commit:
```bash
cd ecom_agent
git add core/reconcile/ tests/test_reconcile_*.py
git commit -m "feat(sync): Task2 add reconcile engine (order_vs_payment + ad_roas)"
```

## 报告要求

完成后把完整报告写到 `.superpowers/sdd/task-2-report.md`，包含：
1. 实际创建的文件列表
2. 测试命令 + 输出（7 个测试全过的摘要）
3. commit hash
4. 自我审查发现（如有）
5. 状态（DONE / DONE_WITH_CONCERNS / NEEDS_CONTEXT / BLOCKED）

返回给我时只给：状态、commit hash、一行测试摘要、concerns（如有）。
