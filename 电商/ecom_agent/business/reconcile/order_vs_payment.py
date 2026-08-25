"""A 规则：订单 vs 支付

3 类差异：
1. 缺支付（订单有但支付无）→ high
2. 多余支付（支付有但订单无）→ medium
3. 金额不一致（|差|>0.01）→ high
"""
from __future__ import annotations
from business.reconcile.base import BaseReconciler, ReconcileDiff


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
