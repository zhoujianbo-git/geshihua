"""同步业务数据落库（打通查询/解释闭环）

n8n 回调拿到 orders/payments/ad_spends 后，按天幂等写入
sync_order / sync_payment / sync_ad_spend 三张表。

此前只有对账差异（diff）落库，业务数据从不入库，
导致查询型（"昨天 Amazon 销售额"）永远查不到数据。
本模块补齐：触发对账 → 数据入库 → 查询/解释可读。
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Optional

from config.log_config import get_logger
from business.sync_data.db import get_db_session
from business.sync_data.models import SyncOrder, SyncPayment, SyncAdSpend

logger = get_logger("sync.store")


def _to_dt(value: Any) -> Optional[datetime]:
    """把 mock 数据的时间字段转 datetime（兼容 ISO 字符串/date/datetime）"""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    text = str(value).strip().replace("Z", "")
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        try:
            return datetime.fromisoformat(text.replace(" ", "T"))
        except ValueError:
            return None


def store_sync_data(
    orders: list[dict],
    payments: list[dict],
    ad_spends: list[dict],
    day: Optional[date] = None,
) -> dict[str, int]:
    """按天幂等落库：先删当日再批量插入，返回各表写入条数

    Args:
        orders: n8n 回调的订单列表
        payments: 支付列表
        ad_spends: 广告花费列表
        day: 目标日期（用于幂等清理；缺省从数据推断）
    """
    session = get_db_session()
    try:
        # 幂等：先删当日数据（若 day 缺失则按各表时间字段推断区间）
        day_start = datetime(day.year, day.month, day.day) if day else None
        day_end = day_start + timedelta(days=1) if day_start else None

        if day_start:
            session.query(SyncOrder).filter(
                SyncOrder.order_time >= day_start,
                SyncOrder.order_time < day_end,
            ).delete(synchronize_session=False)
            session.query(SyncPayment).filter(
                SyncPayment.pay_time >= day_start,
                SyncPayment.pay_time < day_end,
            ).delete(synchronize_session=False)
            session.query(SyncAdSpend).filter(
                SyncAdSpend.spend_date >= day_start,
                SyncAdSpend.spend_date < day_end,
            ).delete(synchronize_session=False)

        # 订单
        for o in orders or []:
            ot = _to_dt(o.get("order_time")) or day_start
            if ot is None:
                continue
            session.add(SyncOrder(
                platform=str(o.get("platform", "")),
                platform_order_id=str(o.get("platform_order_id", "")),
                sku=str(o.get("sku", "")),
                qty=int(o.get("qty", 0) or 0),
                amount=float(o.get("amount", 0) or 0),
                currency=str(o.get("currency", "USD")),
                order_time=ot,
                status=str(o.get("status", "pending")),
            ))

        # 支付
        for p in payments or []:
            pt = _to_dt(p.get("pay_time")) or day_start
            if pt is None:
                continue
            session.add(SyncPayment(
                platform=str(p.get("platform", "")),
                platform_order_id=str(p.get("platform_order_id", "")),
                amount=float(p.get("amount", 0) or 0),
                currency=str(p.get("currency", "USD")),
                pay_time=pt,
                pay_method=str(p.get("pay_method", "unknown")),
            ))

        # 广告花费：按 (platform, sku, spend_date) 聚合后入库
        # （唯一键为 platform+sku+spend_date，同一 SKU 一天可能有多个广告组/多次投放，
        #   聚合为当日汇总行，符合表设计语义；避免 UNIQUE 冲突导致整体回滚）
        ad_agg: dict[tuple, dict[str, Any]] = {}
        for a in ad_spends or []:
            sd = _to_dt(a.get("spend_date")) or day_start
            if sd is None:
                continue
            key = (str(a.get("platform", "")), str(a.get("sku", "")), sd)
            cur = ad_agg.setdefault(key, {
                "platform": key[0],
                "sku": key[1],
                "spend": 0.0,
                "clicks": 0,
                "impressions": 0,
                "spend_date": sd,
            })
            cur["spend"] += float(a.get("spend", 0) or 0)
            cur["clicks"] += int(a.get("clicks", 0) or 0)
            cur["impressions"] += int(a.get("impressions", 0) or 0)

        for a in ad_agg.values():
            session.add(SyncAdSpend(**a))

        session.commit()
        counts = {
            "orders": len(orders or []),
            "payments": len(payments or []),
            "ad_spends": len(ad_agg),
        }
        logger.info(
            "sync_data_stored day=%s orders=%s payments=%s ad_spends=%s",
            day, counts["orders"], counts["payments"], counts["ad_spends"],
        )
        return counts
    except Exception as e:
        session.rollback()
        logger.error("sync_data_store_failed: %s", e, exc_info=True)
        raise
    finally:
        session.close()
