# Task 1 Brief: 数据层骨架（SQLite + ORM + mock 数据生成）

> **项目位置**: `c:\Users\32584\Desktop\电商\ecom_agent`
> **分支**: `feat/m5-sync-agent` (BASE = f820fbd)
> **语言**: 中文注释、中文 commit message

## 全局约束（来自 plan）

- 用 SQLite 替代 MySQL（文件 `storage/sync_data.db`），免部署
- 全 mock 数据（4 平台：Amazon/TikTok/GoogleAds/ERP）
- 数据规模 30 天 × 4 平台，~5% 故意异常
- 不实现 D 决策型能力
- 沿用 ecom_agent 项目惯例：中文注释、深蓝色科技风、`config.settings.get_settings()` 单例、`config.log_config.get_logger()`

## 文件清单

- Create: `ecom_agent/core/sync_data/__init__.py`
- Create: `ecom_agent/core/sync_data/models.py`
- Create: `ecom_agent/core/sync_data/db.py`
- Create: `ecom_agent/core/sync_data/loader.py`
- Create: `ecom_agent/core/sync_data/gen_mock_data.py`
- Modify: `ecom_agent/config/settings.py`（追加 SYNC_* 字段）
- Modify: `ecom_agent/.env.dev`（追加 SYNC_DB_PATH）
- Test: `ecom_agent/tests/test_sync_data.py`

## 接口契约

- Produces: `SyncOrder` / `SyncPayment` / `SyncAdSpend` / `ReconcileDiffRecord` ORM
- Produces: `init_db(db_path=None) -> None` / `get_db_session() -> Session`
- Produces: `MockDataLoader(mock_dir=None).load_orders(day, platform="amazon") -> list[dict]` / `load_payments` / `load_ad_spends`
- Produces: `gen_mock_data.main(days=30) -> None` + `_gen_one_day(day) -> dict`

## Step 1: settings 加 SYNC_* 配置

修改 `ecom_agent/config/settings.py`，Settings 类末尾追加：

```python
    # M5 数据同步 Agent
    SYNC_DB_PATH: str = "storage/sync_data.db"
    SYNC_MOCK_DIR: str = "storage/sync_mock"
    SYNC_RECONCILE_THRESHOLD: float = 0.05
    SYNC_ROAS_LOW: float = 1.0
    SYNC_ROAS_MEDIUM: float = 2.0
```

修改 `ecom_agent/.env.dev`，末尾追加：

```
# M5 数据同步 Agent
SYNC_DB_PATH=storage/sync_data.db
SYNC_MOCK_DIR=storage/sync_mock
```

## Step 2: ORM 模型 (`core/sync_data/__init__.py` + `models.py`)

`__init__.py`:
```python
"""M5 数据同步 Agent 数据层"""
```

`models.py`:
```python
"""SQLAlchemy ORM：订单/支付/广告花费/对账差异

逻辑外键（无 FK 约束），复合唯一索引防重复入库。
"""
from __future__ import annotations
from datetime import datetime
from sqlalchemy import Column, String, Float, DateTime, Integer, Index
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class SyncOrder(Base):
    __tablename__ = "sync_order"
    id = Column(Integer, primary_key=True, autoincrement=True)
    platform = Column(String(20), nullable=False)
    platform_order_id = Column(String(64), nullable=False)
    sku = Column(String(64), nullable=False)
    qty = Column(Integer, nullable=False, default=0)
    amount = Column(Float, nullable=False, default=0.0)
    currency = Column(String(10), default="USD")
    order_time = Column(DateTime, nullable=False)
    status = Column(String(20), default="pending")
    synced_at = Column(DateTime, default=datetime.utcnow)
    __table_args__ = (
        Index("ux_order_platform_id", "platform", "platform_order_id", unique=True),
    )


class SyncPayment(Base):
    __tablename__ = "sync_payment"
    id = Column(Integer, primary_key=True, autoincrement=True)
    platform = Column(String(20), nullable=False)
    platform_order_id = Column(String(64), nullable=False)
    amount = Column(Float, nullable=False, default=0.0)
    currency = Column(String(10), default="USD")
    pay_time = Column(DateTime, nullable=False)
    pay_method = Column(String(20), default="unknown")
    synced_at = Column(DateTime, default=datetime.utcnow)
    __table_args__ = (
        Index("ux_payment_platform_id", "platform", "platform_order_id", unique=True),
    )


class SyncAdSpend(Base):
    __tablename__ = "sync_ad_spend"
    id = Column(Integer, primary_key=True, autoincrement=True)
    platform = Column(String(20), nullable=False)
    sku = Column(String(64), nullable=False)
    spend = Column(Float, nullable=False, default=0.0)
    clicks = Column(Integer, default=0)
    impressions = Column(Integer, default=0)
    spend_date = Column(DateTime, nullable=False)
    synced_at = Column(DateTime, default=datetime.utcnow)
    __table_args__ = (
        Index("ux_adspend_platform_sku_date", "platform", "sku", "spend_date", unique=True),
    )


class ReconcileDiffRecord(Base):
    __tablename__ = "sync_reconcile_diff"
    id = Column(Integer, primary_key=True, autoincrement=True)
    rule = Column(String(40), nullable=False)
    platform = Column(String(20), nullable=False)
    diff_key = Column(String(64), nullable=False)
    diff_type = Column(String(40), nullable=False)
    expected = Column(Float, default=0.0)
    actual = Column(Float, default=0.0)
    severity = Column(String(10), default="low")
    detail = Column(String(500), default="")
    created_at = Column(DateTime, default=datetime.utcnow)
```

## Step 3: SQLite session 工厂 (`db.py`)

```python
# ecom_agent/core/sync_data/db.py
"""SQLite session 工厂（单例 engine，全局共享）"""
from __future__ import annotations
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from config.settings import get_settings
from core.sync_data.models import Base

_engine = None
_SessionLocal = None


def init_db(db_path: str | None = None) -> None:
    """初始化 SQLite：建库 + 建表"""
    global _engine, _SessionLocal
    s = get_settings()
    path = db_path or s.SYNC_DB_PATH
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    _engine = create_engine(f"sqlite:///{path}", echo=False)
    Base.metadata.create_all(_engine)
    _SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False)


def get_db_session() -> Session:
    if _SessionLocal is None:
        init_db()
    return _SessionLocal()
```

## Step 4: mock 数据 loader (`loader.py`)

```python
# ecom_agent/core/sync_data/loader.py
"""mock 数据 loader：从本地 JSON 读 30 天数据"""
from __future__ import annotations
import json
from datetime import date
from pathlib import Path
from typing import Optional
from config.settings import get_settings


class MockDataLoader:
    def __init__(self, mock_dir: Optional[str] = None):
        s = get_settings()
        self._dir = Path(mock_dir or s.SYNC_MOCK_DIR)

    def load_orders(self, day: date, platform: str = "amazon") -> list[dict]:
        path = self._dir / platform / f"orders_{day.isoformat()}.json"
        if not path.exists():
            return []
        return json.loads(path.read_text(encoding="utf-8"))

    def load_payments(self, day: date, platform: str = "erp") -> list[dict]:
        path = self._dir / platform / f"payments_{day.isoformat()}.json"
        if not path.exists():
            return []
        return json.loads(path.read_text(encoding="utf-8"))

    def load_ad_spends(self, day: date, platform: str = "google_ads") -> list[dict]:
        path = self._dir / platform / f"spends_{day.isoformat()}.json"
        if not path.exists():
            return []
        return json.loads(path.read_text(encoding="utf-8"))
```

## Step 5: mock 数据生成脚本 (`gen_mock_data.py`)

```python
# ecom_agent/core/sync_data/gen_mock_data.py
"""mock 数据生成脚本

用法：python -m core.sync_data.gen_mock_data --days 30
"""
from __future__ import annotations
import json
import random
from datetime import date, timedelta
from pathlib import Path
from config.settings import get_settings


def _gen_one_day(day: date) -> dict:
    """生成一天数据：40 订单 + ~38 支付 + 120 广告点（含 ~5% 异常）"""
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
        })

    return {
        "amazon": {"orders": [o for o in orders if o["platform"]=="amazon"]},
        "tiktok": {"orders": [o for o in orders if o["platform"]=="tiktok"]},
        "google_ads": {"spends": ad_spends},
        "erp": {"payments": payments},
    }


def main(days: int = 30) -> None:
    s = get_settings()
    base = Path(s.SYNC_MOCK_DIR)
    base.mkdir(parents=True, exist_ok=True)

    today = date.today()
    for idx in range(days):
        day = today - timedelta(days=idx)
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

    print(f"已生成 {days} 天 mock 数据 → {base}")


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--days", type=int, default=30)
    args = p.parse_args()
    main(args.days)
```

## Step 6: 测试 + 跑通 + commit

`tests/test_sync_data.py`:
```python
import pytest
import json
from datetime import date
from core.sync_data.db import init_db, get_db_session
from core.sync_data.models import SyncOrder
from core.sync_data.loader import MockDataLoader
from core.sync_data.gen_mock_data import _gen_one_day


def test_orm_crud(tmp_path):
    init_db(str(tmp_path / "test.db"))
    session = get_db_session()
    o = SyncOrder(
        platform="amazon", platform_order_id="ORD001", sku="SKU-A01",
        qty=2, amount=99.5, order_time=date(2026,7,15),
    )
    session.add(o)
    session.commit()
    got = session.query(SyncOrder).filter_by(platform_order_id="ORD001").first()
    assert got is not None
    assert got.amount == 99.5
    session.close()


def test_mock_loader(tmp_path):
    day = date(2026, 7, 15)
    data = _gen_one_day(day)
    (tmp_path / "amazon").mkdir()
    (tmp_path / "amazon" / f"orders_{day.isoformat()}.json").write_text(
        json.dumps(data["amazon"]["orders"])
    )
    loader = MockDataLoader(str(tmp_path))
    orders = loader.load_orders(day, platform="amazon")
    assert len(orders) > 0
    assert orders[0]["platform"] == "amazon"


def test_unique_index_blocks_dup(tmp_path):
    init_db(str(tmp_path / "test.db"))
    session = get_db_session()
    o1 = SyncOrder(
        platform="amazon", platform_order_id="ORD001", sku="A",
        qty=1, amount=10, order_time=date(2026,7,15),
    )
    session.add(o1)
    session.commit()
    o2 = SyncOrder(
        platform="amazon", platform_order_id="ORD001", sku="A",
        qty=1, amount=20, order_time=date(2026,7,15),
    )
    session.add(o2)
    with pytest.raises(Exception):
        session.commit()
    session.rollback()
    session.close()
```

Run: `pytest ecom_agent/tests/test_sync_data.py -v`
Expected: 3 个测试全过

Commit:
```bash
cd ecom_agent
git add core/sync_data/ config/settings.py .env.dev tests/test_sync_data.py
git commit -m "feat(sync): Task1 add data layer skeleton (SQLite ORM + mock loader)"
```

## 报告要求

完成后把完整报告写到 `.superpowers/sdd/task-1-report.md`，包含：
1. 实际创建/修改的文件列表
2. 测试命令 + 输出（pytest 全量结果）
3. commit hash
4. 自我审查发现（如有）
5. 状态（DONE / DONE_WITH_CONCERNS / NEEDS_CONTEXT / BLOCKED）

返回给我时只给：状态、commit hash、一行测试摘要、concerns（如有）。
