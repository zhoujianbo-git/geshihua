"""C 规则：广告 ROAS

按 SKU 聚合：广告花费 vs 该 SKU 订单收入
ROAS = revenue / ad_spend
- ROAS < 1.0 = 亏损（high，立即停投）
- ROAS 1.0-2.0 = 持平偏弱（medium，观察）
- ROAS > 2.0 = 正常（不产生 diff）
"""
from __future__ import annotations
from collections import defaultdict
from business.reconcile.base import BaseReconciler, ReconcileDiff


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
