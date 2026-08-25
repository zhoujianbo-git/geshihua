"""飞书多维表格台账写入（数据同步自动记账，无需人工审批）

统一数据同步流程：n8n 采集 → 回调落库（sync_order 等）→ 对账 →
**自动写飞书多维表格台账**（原 order-sync 工作流的审批+台账流程，
去掉审批环节后由后端在回调时自动执行）。

未配置 app_token/table_id 时跳过（不影响落库/对账主流程）。
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

import httpx

from config.log_config import get_logger
from config.settings import get_settings
from feishu_sdk.dialog import get_tenant_token

logger = get_logger("sync.ledger")

# 多维表格批量写记录 API
_LEDGER_URL = (
    "https://open.feishu.cn/open-apis/bitable/v1/apps/{app_token}/"
    "tables/{table_id}/records/batch_create"
)

# 订单状态 → 台账中文
_STATUS_CN = {
    "shipped": "已发货",
    "pending": "待发货",
    "cancelled": "已取消",
    "completed": "已完成",
    "paid": "已支付",
}


def _to_ms(value: Any) -> Optional[int]:
    """ISO 时间字符串/date/datetime → 毫秒时间戳（飞书日期字段）"""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return int(value.timestamp() * 1000)
    if isinstance(value, date):
        return int(datetime(value.year, value.month, value.day).timestamp() * 1000)
    text = str(value).strip().replace("Z", "")
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return int(datetime.strptime(text, fmt).timestamp() * 1000)
        except ValueError:
            continue
    return None


def _build_records(orders: list[dict]) -> list[dict]:
    """订单列表 → 多维表格记录（字段映射与原 order-sync 工作流一致）"""
    now_ms = int(datetime.now().timestamp() * 1000)
    records: list[dict] = []
    for o in orders:
        status = str(o.get("status", "")).lower()
        records.append({
            "fields": {
                "订单号": str(o.get("platform_order_id", "")),
                "平台": str(o.get("platform", "")),
                "SKU": str(o.get("sku", "")),
                "数量": int(o.get("qty", 0) or 0),
                "金额": float(o.get("amount", 0) or 0),
                "币种": str(o.get("currency", "USD")),
                "下单时间": _to_ms(o.get("order_time")) or now_ms,
                "订单状态": _STATUS_CN.get(status, str(o.get("status", ""))),
                "审批结果": "已同步",
                "同步时间": _to_ms(o.get("synced_at")) or now_ms,
                "备注": "自动对账同步",
            }
        })
    return records


async def write_ledger(orders: list[dict], day: Optional[date] = None) -> bool:
    """把订单批量写入飞书多维表格台账

    Args:
        orders: n8n 回调的订单列表（含 platform_order_id/sku/amount/order_time/status 等）
        day: 目标日期（仅用于日志）

    Returns:
        True 写入成功 / False 未配置或失败
    """
    s = get_settings()
    if not s.FEISHU_BITABLE_APP_TOKEN or not s.FEISHU_BITABLE_TABLE_ID:
        logger.info(
            "ledger_skipped: 未配置多维表格台账 (day=%s orders=%s)",
            day, len(orders or []),
        )
        return False
    if not orders:
        logger.info("ledger_skipped: 无订单可写 (day=%s)", day)
        return False

    records = _build_records(orders)
    token = await get_tenant_token()
    url = _LEDGER_URL.format(
        app_token=s.FEISHU_BITABLE_APP_TOKEN,
        table_id=s.FEISHU_BITABLE_TABLE_ID,
    )
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {token}"},
                json={"records": records},
            )
        body = resp.json()
        if body.get("code") != 0:
            logger.error(
                "ledger_write_failed: code=%s msg=%s (day=%s orders=%s)",
                body.get("code"), body.get("msg"), day, len(orders),
            )
            return False
        logger.info(
            "ledger_written day=%s orders=%s", day, len(orders),
        )
        return True
    except Exception as e:
        logger.error("ledger_write_exception: %s", e, exc_info=True)
        return False
