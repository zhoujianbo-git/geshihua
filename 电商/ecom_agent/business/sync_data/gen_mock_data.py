# ecom_agent/business/sync_data/gen_mock_data.py
"""mock 数据生成脚本

用法：
python -m business.sync_data.gen_mock_data --days 30
python -m business.sync_data.gen_mock_data --from-date 2026-08-11 --to-date 2026-08-20
"""
from __future__ import annotations
import json
import random
from datetime import date, datetime, timedelta
from pathlib import Path
from config.settings import get_settings


def _gen_one_day(day: date) -> dict:
    """生成一天数据：40 订单 + ~38 支付 + 120 广告点（含 ~5% 异常）"""
    now_iso = datetime.utcnow().isoformat(timespec="seconds")
    orders = []
    payments = []
    ad_spends = []

    for i in range(40):
        order_id = f"ORD{day.strftime('%Y%m%d')}{i:03d}"
        sku = f"SKU-{random.choice(['A01','B02','C03','D04'])}"
        amount = round(random.uniform(20, 500), 2)
        platform_choice = random.choice(["amazon", "tiktok"])

        orders.append({
            "platform": platform_choice,
            "platform_order_id": order_id,
            "sku": sku,
            "qty": random.randint(1, 5),
            "amount": amount,
            "currency": "USD",
            "order_time": f"{day.isoformat()}T{random.randint(0,23):02d}:00:00",
            "status": "shipped",
            "synced_at": now_iso,
        })

        # 3% 订单缺支付（异常注入）
        if random.random() > 0.03:
            payments.append({
                "platform": platform_choice,
                "platform_order_id": order_id,
                "amount": amount,
                "currency": "USD",
                "pay_time": f"{day.isoformat()}T{random.randint(0,23):02d}:30:00",
                "pay_method": random.choice(["alipay","wechat","visa"]),
                "synced_at": now_iso,
            })

        # 2% 支付多出订单（异常注入）
        if random.random() < 0.02:
            payments.append({
                "platform": platform_choice,
                "platform_order_id": f"ORD-EXTRA-{order_id}",
                "amount": round(random.uniform(20, 200), 2),
                "currency": "USD",
                "pay_time": f"{day.isoformat()}T12:00:00",
                "pay_method": "unknown",
                "synced_at": now_iso,
            })

    for i in range(120):
        sku = f"SKU-{random.choice(['A01','B02','C03','D04'])}"
        ad_spends.append({
            "platform": "google_ads",
            "sku": sku,
            "spend": round(random.uniform(10, 100), 2),
            "clicks": random.randint(5, 50),
            "impressions": random.randint(100, 1000),
            "spend_date": f"{day.isoformat()}T00:00:00",
            "synced_at": now_iso,
        })

    return {
        "amazon": {"orders": [o for o in orders if o["platform"]=="amazon"]},
        "tiktok": {"orders": [o for o in orders if o["platform"]=="tiktok"]},
        "google_ads": {"spends": ad_spends},
        "erp": {"payments": payments},
    }


def _write_day(base: Path, day: date) -> None:
    data = _gen_one_day(day)
    for platform, payload in data.items():
        sub_dir = base / platform
        sub_dir.mkdir(parents=True, exist_ok=True)
        if "orders" in payload:
            (sub_dir / f"orders_{day.isoformat()}.json").write_text(
                json.dumps(payload["orders"], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        if "spends" in payload:
            (sub_dir / f"spends_{day.isoformat()}.json").write_text(
                json.dumps(payload["spends"], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        if "payments" in payload:
            (sub_dir / f"payments_{day.isoformat()}.json").write_text(
                json.dumps(payload["payments"], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )


def main(
    days: int = 30,
    start_date: date | None = None,
    end_date: date | None = None,
) -> None:
    s = get_settings()
    base = Path(s.SYNC_MOCK_DIR)
    base.mkdir(parents=True, exist_ok=True)

    if start_date is not None or end_date is not None:
        if start_date is None or end_date is None:
            raise ValueError("start_date and end_date must be used together")
        if start_date > end_date:
            raise ValueError("start_date must not be after end_date")
        days_to_generate: list[date] = []
        current = start_date
        while current <= end_date:
            days_to_generate.append(current)
            current += timedelta(days=1)
    else:
        today = date.today()
        days_to_generate = [today - timedelta(days=idx) for idx in range(days)]

    for day in days_to_generate:
        _write_day(base, day)

    print(f"已生成 {len(days_to_generate)} 天 mock 数据 -> {base}")


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--from-date", type=date.fromisoformat, default=None)
    p.add_argument("--to-date", type=date.fromisoformat, default=None)
    args = p.parse_args()
    if args.from_date is not None or args.to_date is not None:
        main(start_date=args.from_date, end_date=args.to_date)
    else:
        main(args.days)
