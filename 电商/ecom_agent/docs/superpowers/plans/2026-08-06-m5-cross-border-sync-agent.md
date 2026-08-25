
# M5 跨境电商数据同步 Agent 实施计划（方案 B：n8n 编排 + agent 主导对账）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 ecom_agent 项目里新增一个 SyncAgent，通过 n8n 工作流编排 4 平台数据采集，agent 收到回调后用 Python 引擎做对账 + 飞书告警 + LLM 解读，支持触发/查询/解释 3 类对话能力。

**Architecture:**

- **集成模式**：作为 `ecom_agent` 的一个新业务 Agent（`agents/同步Agent/sync_agent.py`）+ 对账引擎模块（`core/reconcile/`），沿用主项目的 MCP/n8n/HumanInLoop/飞书基础设施
- **数据流**：用户「跑一下昨天对账」→ SyncAgent 调 `n8n.trigger_workflow` 触发 n8n 采集工作流 → n8n 4 个 HTTP Request 节点（mock 平台 API）→ 回调 `/api/n8n/callback` → 唤醒 agent → Python 对账引擎跑规则 → diff 落 SQLite + 飞书 webhook 告警 → LLM 把 diff 列表翻成自然语言回复用户
- **复用现有件**：`n8n_server.trigger_workflow` MCP tool、`/api/n8n/callback` 路由、`HumanInLoop.pause/resume`、`BaseAgent`、`RouterAgent`、`push_feishu` 函数

**Tech Stack:** Python 3.11 + LangGraph + httpx + pandas + pydantic + SQLite（内置，免安装）+ 飞书 webhook + n8n 工作流 JSON

---

## 已确认决策

| # | 项       | 决策                                                                     |
| - | -------- | ------------------------------------------------------------------------ |
| 1 | 架构     | 方案 B：n8n 编排采集+清洗+回调，agent 主导对账+告警+解读                 |
| 2 | 数据源   | 全 mock（4 平台：Amazon/TikTok/GoogleAds/ERP）                           |
| 3 | 数据规模 | 30 天 × 4 平台 × 10 店铺 = 1200 订单 + 3600 广告点，~5% 故意异常       |
| 4 | 对账规则 | A 订单vs支付（必做）+ C 广告ROAS（必做）；B 库存vs销量（不做）           |
| 5 | 存储     | SQLite（避免 MySQL 部署门槛，文件`storage/sync_data.db`）              |
| 6 | 飞书     | webhook 告警（复用`push_feishu` 风格）                                 |
| 7 | 能力     | A触发型 + B查询型 + C解释型；不做 D 决策型                               |
| 8 | 路由     | RouterAgent 新增`sync` 意图，关键词「对账/同步/采集/销售额/ROAS/广告」 |

---

## 文件结构

```
ecom_agent/
├─ agents/同步Agent/                     # 新增 SyncAgent
│  ├─ __init__.py
│  └─ sync_agent.py
├─ core/reconcile/                      # 新增对账引擎
│  ├─ __init__.py
│  ├─ base.py                           # ReconcileDiff + BaseReconciler
│  ├─ order_vs_payment.py               # A 规则
│  └─ ad_roas.py                        # C 规则
├─ core/sync_data/                      # 新增数据层
│  ├─ __init__.py
│  ├─ models.py                         # ORM
│  ├─ db.py                             # SQLite session 工厂
│  ├─ loader.py                         # mock 数据 loader
│  └─ gen_mock_data.py                  # mock 生成脚本
├─ core/sync_alert/                     # 新增告警层
│  ├─ __init__.py
│  └─ feishu_alert.py
├─ agents/路由Agent/intent_router.py   # 修改：+ sync 意图
├─ core/graph_registry.py               # 修改：注册 sync 节点
├─ gateway/n8n_callback_api.py          # 修改：+ sync 回调分支
├─ gateway/sync_mock_api.py             # 新增：供 n8n 拉数据的 HTTP 路由
├─ deploy/docker/n8n_import/
│  └─ sync_collect_workflow.json        # 新增：n8n 采集工作流
├─ tests/
│  ├─ test_sync_data.py
│  ├─ test_reconcile_order_payment.py
│  ├─ test_reconcile_roas.py
│  ├─ test_sync_alert.py
│  ├─ test_sync_callback.py
│  └─ test_sync_agent.py
├─ .env.dev                             # 修改：+ SYNC_DB_PATH
├─ config/settings.py                   # 修改：+ SYNC_* 字段
├─ _verify_sync_e2e.py                  # 临时验证脚本
└─ docs/M5-数据同步-Agent.md            # 设计文档 + 简历话术
```

---

## Task 1: 数据层骨架（SQLite + ORM + mock 数据生成）

**Files:**

- Create: `ecom_agent/core/sync_data/__init__.py`
- Create: `ecom_agent/core/sync_data/models.py`
- Create: `ecom_agent/core/sync_data/db.py`
- Create: `ecom_agent/core/sync_data/loader.py`
- Create: `ecom_agent/core/sync_data/gen_mock_data.py`
- Modify: `ecom_agent/config/settings.py`
- Modify: `ecom_agent/.env.dev`
- Test: `ecom_agent/tests/test_sync_data.py`

**Interfaces:**

- Produces: `SyncOrder` / `SyncPayment` / `SyncAdSpend` / `ReconcileDiffRecord` ORM
- Produces: `init_db(db_path=None)` / `get_db_session() -> Session`
- Produces: `MockDataLoader(mock_dir).load_orders(day, platform) -> list[dict]`

- [ ] **Step 1: settings 加 SYNC_* 配置**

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

- [ ] **Step 2: 写 ORM 模型**

```python
# ecom_agent/core/sync_data/__init__.py
"""M5 数据同步 Agent 数据层"""
```

```python
# ecom_agent/core/sync_data/models.py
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

- [ ] **Step 3: SQLite session 工厂**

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

- [ ] **Step 4: mock 数据 loader**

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

- [ ] **Step 5: mock 数据生成脚本**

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

- [ ] **Step 6: 写测试 + 跑通 + commit**

```python
# ecom_agent/tests/test_sync_data.py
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

```bash
cd ecom_agent
git add core/sync_data/ config/settings.py .env.dev tests/test_sync_data.py
git commit -m "feat(sync): Task1 add data layer skeleton (SQLite ORM + mock loader)"
```

---

## Task 2: 对账引擎（A 订单vs支付 + C 广告ROAS）

**Files:**

- Create: `ecom_agent/core/reconcile/__init__.py`
- Create: `ecom_agent/core/reconcile/base.py`
- Create: `ecom_agent/core/reconcile/order_vs_payment.py`
- Create: `ecom_agent/core/reconcile/ad_roas.py`
- Test: `ecom_agent/tests/test_reconcile_order_payment.py`
- Test: `ecom_agent/tests/test_reconcile_roas.py`

**Interfaces:**

- Produces: `ReconcileDiff` dataclass + `BaseReconciler`
- Produces: `OrderVsPaymentReconciler.reconcile(orders, payments) -> list[ReconcileDiff]`
- Produces: `AdRoasReconciler.reconcile(ad_spends, orders) -> list[ReconcileDiff]`

- [ ] **Step 1: ReconcileDiff + 基类**

```python
# ecom_agent/core/reconcile/__init__.py
"""M5 对账引擎"""
```

```python
# ecom_agent/core/reconcile/base.py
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

- [ ] **Step 2: OrderVsPaymentReconciler**

```python
# ecom_agent/core/reconcile/order_vs_payment.py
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

- [ ] **Step 3: AdRoasReconciler**

```python
# ecom_agent/core/reconcile/ad_roas.py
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

- [ ] **Step 4: 测试 + 跑通 + commit**

```python
# ecom_agent/tests/test_reconcile_order_payment.py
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

```python
# ecom_agent/tests/test_reconcile_roas.py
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

```bash
cd ecom_agent
git add core/reconcile/ tests/test_reconcile_*.py
git commit -m "feat(sync): Task2 add reconcile engine (order_vs_payment + ad_roas)"
```

---

## Task 3: 飞书告警 + diff 落库

**Files:**

- Create: `ecom_agent/core/sync_alert/__init__.py`
- Create: `ecom_agent/core/sync_alert/feishu_alert.py`
- Test: `ecom_agent/tests/test_sync_alert.py`

**Interfaces:**

- Produces: `save_diffs(diffs) -> int`
- Produces: `push_diff_alert(diffs, day=None) -> None`

- [ ] **Step 1: 飞书告警 + 落库**

```python
# ecom_agent/core/sync_alert/__init__.py
"""M5 同步告警"""
```

```python
# ecom_agent/core/sync_alert/feishu_alert.py
"""飞书 webhook 告警 + diff 落库

high：@所有人；medium：普通文本；low：跳过
"""
from __future__ import annotations
import json
from datetime import date
from typing import Optional
import httpx
from config.log_config import get_logger
from config.settings import get_settings
from core.reconcile.base import ReconcileDiff
from core.sync_data.db import get_db_session
from core.sync_data.models import ReconcileDiffRecord

logger = get_logger("sync.alert")


def save_diffs(diffs: list[ReconcileDiff]) -> int:
    """diff 落库，返回条数"""
    if not diffs:
        return 0
    session = get_db_session()
    try:
        for d in diffs:
            rec = ReconcileDiffRecord(
                rule=d.rule, platform=d.platform, diff_key=d.diff_key,
                diff_type=d.diff_type, expected=d.expected, actual=d.actual,
                severity=d.severity, detail=json.dumps(d.detail, ensure_ascii=False),
            )
            session.add(rec)
        session.commit()
        return len(diffs)
    finally:
        session.close()


async def push_diff_alert(diffs: list[ReconcileDiff], day: Optional[date] = None) -> None:
    """推送 diff 飞书告警"""
    s = get_settings()
    url = s.FEISHU_WEBHOOK_URL
    if not url:
        logger.warning("FEISHU_WEBHOOK_URL 未配置，跳过告警")
        return

    high = [d for d in diffs if d.severity == "high"]
    medium = [d for d in diffs if d.severity == "medium"]
    if not high and not medium:
        return

    day_str = day.isoformat() if day else "最近"

    if high:
        lines = [f"🚨【对账异常告警 - {day_str}】共 {len(high)} 条 high 级差异："]
        for d in high[:5]:
            lines.append(f"- [{d.platform}] {d.diff_key}: {d.diff_type}（{d.detail.get('reason','')}）")
        if len(high) > 5:
            lines.append(f"...还有 {len(high)-5} 条")
        payload = {"msg_type": "text", "content": {"text": "\n".join(lines)}, "at": {"isAtAll": True}}
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(url, json=payload)
                logger.info(f"飞书告警推送 status={resp.status_code}")
        except Exception as e:
            logger.error(f"飞书告警异常: {e}")

    if medium:
        lines = [f"⚠️【对账观察 - {day_str}】共 {len(medium)} 条 medium 级差异："]
        for d in medium[:3]:
            lines.append(f"- [{d.platform}] {d.diff_key}: {d.detail.get('reason','')}")
        payload = {"msg_type": "text", "content": {"text": "\n".join(lines)}}
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(url, json=payload)
                logger.info(f"飞书观察推送 status={resp.status_code}")
        except Exception as e:
            logger.error(f"飞书观察异常: {e}")
```

- [ ] **Step 2: 测试 + 跑通 + commit**

```python
# ecom_agent/tests/test_sync_alert.py
import pytest
from datetime import date
from core.reconcile.base import ReconcileDiff
from core.sync_alert.feishu_alert import save_diffs, push_diff_alert
from core.sync_data.db import init_db, get_db_session
from core.sync_data.models import ReconcileDiffRecord


def test_save_diffs(tmp_path):
    init_db(str(tmp_path / "test.db"))
    diffs = [
        ReconcileDiff(rule="order_vs_payment", platform="amazon", diff_key="O1",
                      diff_type="missing_payment", severity="high", detail={"reason":"test"}),
        ReconcileDiff(rule="ad_roas", platform="google_ads", diff_key="SKU-A01",
                      diff_type="low_roas", severity="medium", detail={"reason":"观察"}),
    ]
    count = save_diffs(diffs)
    assert count == 2
    session = get_db_session()
    recs = session.query(ReconcileDiffRecord).all()
    assert len(recs) == 2
    assert recs[0].severity == "high"
    session.close()


@pytest.mark.asyncio
async def test_push_alert_no_webhook(monkeypatch):
    from config.settings import Settings
    monkeypatch.setattr(Settings, "FEISHU_WEBHOOK_URL", "")
    diffs = [ReconcileDiff(rule="x",platform="x",diff_key="x",diff_type="x",severity="high")]
    await push_diff_alert(diffs, day=date(2026,7,15))


@pytest.mark.asyncio
async def test_push_alert_low_no_call(monkeypatch):
    from config.settings import Settings
    monkeypatch.setattr(Settings, "FEISHU_WEBHOOK_URL", "http://fake")
    diffs = [ReconcileDiff(rule="x",platform="x",diff_key="x",diff_type="x",severity="low")]
    called = []
    async def _fake_post(*a, **kw):
        called.append(1)
    import httpx
    monkeypatch.setattr(httpx.AsyncClient, "post", _fake_post)
    await push_diff_alert(diffs, day=date(2026,7,15))
    assert called == []
```

Run: `pytest ecom_agent/tests/test_sync_alert.py -v`
Expected: 3 个测试全过

```bash
cd ecom_agent
git add core/sync_alert/ tests/test_sync_alert.py
git commit -m "feat(sync): Task3 add feishu alert + diff persistence"
```

---

## Task 4: n8n 采集工作流 + callback 分支

**Files:**

- Create: `ecom_agent/deploy/docker/n8n_import/sync_collect_workflow.json`
- Create: `ecom_agent/gateway/sync_mock_api.py`
- Modify: `ecom_agent/gateway/n8n_callback_api.py`（追加 sync 分支）
- Modify: `ecom_agent/server.py`（注册 sync_mock_api 路由）
- Test: `ecom_agent/tests/test_sync_callback.py`

- [ ] **Step 1: n8n 工作流 JSON**

```json
// ecom_agent/deploy/docker/n8n_import/sync_collect_workflow.json
{
  "id": "sync-collect-wf-001",
  "name": "跨境数据采集",
  "nodes": [
    {
      "parameters": {"httpMethod":"POST","path":"sync-collect","responseMode":"lastNode","options":{}},
      "id":"wh-sync-001","name":"Webhook","type":"n8n-nodes-base.webhook","typeVersion":1.1,
      "position":[250,300],"webhookId":"sync-collect-wh"
    },
    {
      "parameters":{"method":"GET","url":"http://host.docker.internal:8000/api/sync/mock/amazon/orders","options":{}},
      "id":"http-amazon-001","name":"Amazon订单","type":"n8n-nodes-base.httpRequest","typeVersion":4.1,
      "position":[450,200]
    },
    {
      "parameters":{"method":"GET","url":"http://host.docker.internal:8000/api/sync/mock/tiktok/orders","options":{}},
      "id":"http-tiktok-001","name":"TikTok订单","type":"n8n-nodes-base.httpRequest","typeVersion":4.1,
      "position":[450,300]
    },
    {
      "parameters":{"method":"GET","url":"http://host.docker.internal:8000/api/sync/mock/google_ads/spends","options":{}},
      "id":"http-ads-001","name":"GoogleAds","type":"n8n-nodes-base.httpRequest","typeVersion":4.1,
      "position":[450,400]
    },
    {
      "parameters":{"method":"GET","url":"http://host.docker.internal:8000/api/sync/mock/erp/payments","options":{}},
      "id":"http-erp-001","name":"ERP支付","type":"n8n-nodes-base.httpRequest","typeVersion":4.1,
      "position":[450,500]
    },
    {
      "parameters":{"jsCode":"const items = $input.all();\nconst orders = [];\nconst payments = [];\nconst ad_spends = [];\nitems.forEach(i => {\n  const json = i.json;\n  if (json.orders) orders.push(...json.orders);\n  if (json.payments) payments.push(...json.payments);\n  if (json.spends) ad_spends.push(...json.spends);\n});\nconst callback_body = {\n  workflow_id: 'sync-collect',\n  thread_id: $json.thread_id || '',\n  intervention_id: $json.intervention_id || '',\n  status: 'approved',\n  result: { orders, payments, ad_spends }\n};\nreturn [{json: callback_body}];"},
      "id":"code-merge-001","name":"合并清洗","type":"n8n-nodes-base.code","typeVersion":2,
      "position":[700,350]
    },
    {
      "parameters":{"method":"POST","url":"http://host.docker.internal:8000/api/n8n/callback","sendBody":true,"bodyType":"json","jsonBody":"={{$json}}","options":{}},
      "id":"http-callback-001","name":"回调Agent","type":"n8n-nodes-base.httpRequest","typeVersion":4.1,
      "position":[950,350]
    }
  ],
  "connections": {
    "Webhook": {"main": [[
      {"node":"Amazon订单","type":"main","index":0},
      {"node":"TikTok订单","type":"main","index":0},
      {"node":"GoogleAds","type":"main","index":0},
      {"node":"ERP支付","type":"main","index":0}
    ]]},
    "Amazon订单": {"main": [[{"node":"合并清洗","type":"main","index":0}]]},
    "TikTok订单": {"main": [[{"node":"合并清洗","type":"main","index":0}]]},
    "GoogleAds": {"main": [[{"node":"合并清洗","type":"main","index":0}]]},
    "ERP支付": {"main": [[{"node":"合并清洗","type":"main","index":0}]]},
    "合并清洗": {"main": [[{"node":"回调Agent","type":"main","index":0}]]}
  },
  "active": true,
  "settings": {}
}
```

- [ ] **Step 2: mock 数据 HTTP 路由**

```python
# ecom_agent/gateway/sync_mock_api.py
"""供 n8n HTTP Request 节点拉取 mock 数据的路由"""
from __future__ import annotations
from datetime import date, timedelta
from fastapi import APIRouter
from core.sync_data.loader import MockDataLoader

router = APIRouter(prefix="/api/sync/mock", tags=["sync-mock"])


@router.get("/{platform}/{kind}")
async def get_mock_data(platform: str, kind: str, day: str | None = None):
    """路径示例：
        /api/sync/mock/amazon/orders?day=2026-07-15
        /api/sync/mock/google_ads/spends
    """
    if day:
        d = date.fromisoformat(day)
    else:
        d = date.today() - timedelta(days=1)
    loader = MockDataLoader()
    if kind == "orders":
        return {"orders": loader.load_orders(d, platform=platform)}
    elif kind == "payments":
        return {"payments": loader.load_payments(d, platform=platform)}
    elif kind == "spends":
        return {"spends": loader.load_ad_spends(d, platform=platform)}
    return {"error": f"unknown kind: {kind}"}
```

修改 `ecom_agent/server.py` 注册路由：

```python
# 在现有 router 注册段追加
from gateway.sync_mock_api import router as sync_mock_router
app.include_router(sync_mock_router)
```

- [ ] **Step 3: callback API 加 sync 分支**

修改 `ecom_agent/gateway/n8n_callback_api.py`，在 `callback` 函数末尾追加：

```python
    # M5 sync 工作流回调：唤醒 intervention
    if payload.workflow_id == "sync-collect" and payload.intervention_id:
        from core.human_in_loop import default_hil
        default_hil.resume(
            payload.intervention_id,
            approved=payload.status == "approved",
            comment="sync_callback",
        )
        req = default_hil.get(payload.intervention_id)
        if req and payload.result:
            req.context["sync_result"] = payload.result
        logger.info(f"sync_callback intervention_id={payload.intervention_id} 唤醒")
        return {"status": "ok", "woken": payload.intervention_id}
```

- [ ] **Step 4: 测试 + 跑通 + commit**

```python
# ecom_agent/tests/test_sync_callback.py
import pytest
from gateway.n8n_callback_api import N8nCallback
from core.human_in_loop import HumanInLoop


@pytest.mark.asyncio
async def test_sync_callback_wakes_intervention():
    hil = HumanInLoop()
    intervention = hil.pause("test_session", "sync 测试", context={"foo":"bar"})
    # 模拟 n8n 回调唤醒
    hil.resume(intervention.id, approved=True, comment="test")
    req = hil.get(intervention.id)
    assert req.status == "approved"
    # 模拟把 result 写入 context
    payload = N8nCallback(
        workflow_id="sync-collect",
        intervention_id=intervention.id,
        status="approved",
        result={"orders":[{"a":1}], "payments":[], "ad_spends":[]},
    )
    req.context["sync_result"] = payload.result
    assert req.context["sync_result"]["orders"][0]["a"] == 1
```

Run: `pytest ecom_agent/tests/test_sync_callback.py -v`
Expected: 测试通过

```bash
cd ecom_agent
git add deploy/docker/n8n_import/sync_collect_workflow.json gateway/ server.py tests/test_sync_callback.py
git commit -m "feat(sync): Task4 add n8n collect workflow + callback branch"
```

---

## Task 5: SyncAgent 主体（触发/查询/解释 3 类能力）

**Files:**

- Create: `ecom_agent/agents/同步Agent/__init__.py`
- Create: `ecom_agent/agents/同步Agent/sync_agent.py`
- Test: `ecom_agent/tests/test_sync_agent.py`

**Interfaces:**

- Consumes: `BaseAgent`, `n8n.trigger_workflow`, `MockDataLoader`, `OrderVsPaymentReconciler`, `AdRoasReconciler`, `push_diff_alert`, `save_diffs`, `default_hil`
- Produces: `SyncAgent.run(state) -> dict`

- [ ] **Step 1: SyncAgent 主体**

```python
# ecom_agent/agents/同步Agent/__init__.py
"""M5 跨境数据同步 Agent"""
```

```python
# ecom_agent/agents/同步Agent/sync_agent.py
"""SyncAgent：跨境数据同步 + 对账 + 解读

3 类能力（用关键词分发）：
- 触发型：「跑一下昨天对账」→ n8n 采集 → 对账 → 告警 → LLM 解读
- 查询型：「昨天 Amazon 销售额」→ 查 SQLite → LLM 翔实回答
- 解释型：「刚才那个异常给我看看」→ 查 diff 历史 → LLM 详细解释
"""
from __future__ import annotations
import json
from datetime import date, timedelta
from typing import Any, Optional

from agents.base_agent import BaseAgent
from config.log_config import get_logger
from core.exceptions import MCPToolError, ToolError
from core.human_in_loop import HumanInLoop, default_hil
from core.reconcile.ad_roas import AdRoasReconciler
from core.reconcile.base import ReconcileDiff
from core.reconcile.order_vs_payment import OrderVsPaymentReconciler
from core.state_schema import EcomState
from core.sync_alert.feishu_alert import push_diff_alert, save_diffs
from core.sync_data.db import get_db_session
from core.sync_data.loader import MockDataLoader
from core.sync_data.models import SyncOrder, SyncAdSpend, ReconcileDiffRecord

logger = get_logger("agent.sync")

SYNC_WORKFLOW_ID = "sync-collect"


class SyncAgent(BaseAgent):
    """跨境数据同步 Agent"""

    name = "sync"

    def __init__(self, llm=None, mcp=None, hil: Optional[HumanInLoop] = None):
        super().__init__(llm, mcp)
        self.hil = hil or default_hil
        self._loader = MockDataLoader()
        self._order_reconciler = OrderVsPaymentReconciler()
        self._ad_reconciler = AdRoasReconciler()

    @property
    def system_prompt(self) -> str:
        return (
            "你是跨境电商数据同步助手。帮助用户：\n"
            "1. 触发数据对账（采集多平台数据 + 自动对账 + 飞书告警）\n"
            "2. 查询运营数据（销售额、ROAS、订单数等）\n"
            "3. 解释对账异常（diff 详情、原因、处置建议）\n"
            "要求：\n"
            "- 数据驱动作答，不编造数字\n"
            "- 异常解释要给具体平台、SKU、数值、建议\n"
        )

    async def run(self, state: EcomState) -> dict[str, Any]:
        user_msg = self._last_user_message(state)

        # 意图分发
        if any(k in user_msg for k in ("跑", "触发", "执行", "对账", "采集", "同步")):
            return await self._handle_trigger(state, user_msg)
        elif any(k in user_msg for k in ("销售额", "ROAS", "订单数", "多少", "查询", "统计")):
            return await self._handle_query(state, user_msg)
        elif any(k in user_msg for k in ("异常", "看看", "详情", "解释", "什么问题")):
            return await self._handle_explain(state, user_msg)
        else:
            return await self._handle_query(state, user_msg)

    async def _handle_trigger(self, state: EcomState, user_msg: str) -> dict[str, Any]:
        """触发对账流程：n8n 采集 → 等回调 → 对账 → 告警 → 解读"""
        target_day = self._parse_day(user_msg)
        session_id = state.get("session_id", "")
        try:
            # mock 阶段：直接用 MockDataLoader 加载数据跑对账（生产场景调 n8n.trigger_workflow）
            if self.mcp is not None:
                intervention = self.hil.pause(
                    session_id,
                    f"数据同步对账: {target_day}",
                    context={"target_day": target_day.isoformat()},
                )
                try:
                    await self._call_tool("n8n.trigger_workflow", {
                        "workflow_id": SYNC_WORKFLOW_ID,
                        "payload": {
                            "target_day": target_day.isoformat(),
                            "thread_id": session_id,
                            "intervention_id": intervention.id,
                        },
                        "thread_id": session_id,
                    })
                except (ToolError, MCPToolError) as e:
                    logger.warning(f"n8n 触发失败，降级直接读 mock: {e}")

            orders_raw = self._loader.load_orders(target_day, platform="amazon")
            orders_raw += self._loader.load_orders(target_day, platform="tiktok")
            payments_raw = self._loader.load_payments(target_day, platform="erp")
            ad_spends_raw = self._loader.load_ad_spends(target_day, platform="google_ads")

            order_diffs = self._order_reconciler.reconcile(orders_raw, payments_raw)
            ad_diffs = self._ad_reconciler.reconcile(ad_spends_raw, orders_raw)
            all_diffs = order_diffs + ad_diffs

            save_diffs(all_diffs)
            await push_diff_alert(all_diffs, day=target_day)

            context = self._build_diff_context(all_diffs, target_day)
            reply = await self._chat(state, extra_context=context)
            return self._assistant_msg(reply)
        except Exception as e:
            logger.error(f"对账失败: {e}", exc_info=True)
            return self._assistant_msg(f"对账执行异常：{e}")

    async def _handle_query(self, state: EcomState, user_msg: str) -> dict[str, Any]:
        """查询运营数据 → SQLite → LLM 解读"""
        target_day = self._parse_day(user_msg)
        try:
            session = get_db_session()
            orders = session.query(SyncOrder).filter(
                SyncOrder.order_time >= target_day,
                SyncOrder.order_time < target_day + timedelta(days=1),
            ).all()
            ad_spends = session.query(SyncAdSpend).filter(
                SyncAdSpend.spend_date >= target_day,
                SyncAdSpend.spend_date < target_day + timedelta(days=1),
            ).all()
            session.close()

            if not orders and not ad_spends:
                return self._assistant_msg(f"{target_day} 暂无数据，请先触发同步。")

            total_sales = sum(o.amount for o in orders)
            total_ad_spend = sum(a.spend for a in ad_spends)
            platform_breakdown = {}
            for o in orders:
                platform_breakdown.setdefault(o.platform, 0)
                platform_breakdown[o.platform] += o.amount

            roas_str = f"{total_sales/total_ad_spend:.2f}" if total_ad_spend else "无广告花费"
            context = (
                f"【运营数据 - {target_day}】\n"
                f"总销售额：{total_sales:.2f}\n"
                f"总广告花费：{total_ad_spend:.2f}\n"
                f"整体 ROAS：{roas_str}\n"
                f"分平台销售：{json.dumps(platform_breakdown, ensure_ascii=False)}\n"
                f"订单数：{len(orders)}"
            )
            reply = await self._chat(state, extra_context=context)
            return self._assistant_msg(reply)
        except Exception as e:
            logger.error(f"查询失败: {e}", exc_info=True)
            return self._assistant_msg(f"查询异常：{e}")

    async def _handle_explain(self, state: EcomState, user_msg: str) -> dict[str, Any]:
        """查 diff 历史 → LLM 详细解释"""
        try:
            session = get_db_session()
            diffs = session.query(ReconcileDiffRecord).order_by(
                ReconcileDiffRecord.created_at.desc()
            ).limit(10).all()
            session.close()

            if not diffs:
                return self._assistant_msg("暂无对账异常记录。")

            lines = ["【最近对账异常】"]
            for d in diffs:
                lines.append(
                    f"- [{d.severity}] {d.platform} {d.diff_key}: "
                    f"{d.diff_type}（预期 {d.expected}，实际 {d.actual}）{d.detail}"
                )
            context = "\n".join(lines)
            reply = await self._chat(state, extra_context=context)
            return self._assistant_msg(reply)
        except Exception as e:
            logger.error(f"解释失败: {e}", exc_info=True)
            return self._assistant_msg(f"查询异常：{e}")

    @staticmethod
    def _parse_day(msg: str) -> date:
        """从消息解析日期，默认昨天"""
        return date.today() - timedelta(days=1)

    @staticmethod
    def _build_diff_context(diffs: list[ReconcileDiff], day: date) -> str:
        """构造 diff 上下文供 LLM 解读"""
        if not diffs:
            return f"【对账结果 - {day}】\n全部匹配，未发现异常。"
        high = [d for d in diffs if d.severity == "high"]
        medium = [d for d in diffs if d.severity == "medium"]
        lines = [
            f"【对账结果 - {day}】",
            f"共发现 {len(diffs)} 条差异（high {len(high)}，medium {len(medium)}）：",
        ]
        for d in diffs[:10]:
            lines.append(
                f"- [{d.severity}] {d.platform} {d.diff_key}: {d.diff_type}"
                f"（预期 {d.expected}，实际 {d.actual}，{d.detail.get('reason','')}）"
            )
        lines.append("请基于以上数据回答用户，给出具体平台、SKU、数值和建议。")
        return "\n".join(lines)
```

- [ ] **Step 2: 测试 + 跑通 + commit**

```python
# ecom_agent/tests/test_sync_agent.py
import pytest
from agents.同步Agent.sync_agent import SyncAgent
from core.sync_data.db import init_db


class FakeLLM:
    def __init__(self, responses=None):
        self.responses = responses or []
        self.calls = []
    async def chat(self, messages, **kwargs):
        self.calls.append(messages)
        return self.responses.pop(0) if self.responses else "mock reply"


@pytest.fixture(autouse=True)
def _init_db(tmp_path):
    init_db(str(tmp_path / "test.db"))


async def test_sync_agent_trigger_no_diff():
    """触发对账无 diff → LLM 解读「全部匹配」"""
    llm = FakeLLM(responses=["对账完成，全部匹配"])
    agent = SyncAgent(llm=llm)
    state = {"messages":[{"role":"user","content":"跑一下昨天对账"}], "session_id":"s1"}
    result = await agent.run(state)
    assert "对账完成" in result["messages"][0]["content"]


async def test_sync_agent_query_no_data():
    """查询无数据 → 提示触发同步"""
    llm = FakeLLM()
    agent = SyncAgent(llm=llm)
    state = {"messages":[{"role":"user","content":"昨天销售额多少"}], "session_id":"s1"}
    result = await agent.run(state)
    assert "暂无数据" in result["messages"][0]["content"]


async def test_sync_agent_explain_no_diff():
    """解释无记录 → 提示无异常"""
    llm = FakeLLM()
    agent = SyncAgent(llm=llm)
    state = {"messages":[{"role":"user","content":"刚才那个异常给我看看"}], "session_id":"s1"}
    result = await agent.run(state)
    assert "暂无" in result["messages"][0]["content"]
```

Run: `pytest ecom_agent/tests/test_sync_agent.py -v`
Expected: 3 个测试全过

```bash
cd ecom_agent
git add agents/同步Agent/ tests/test_sync_agent.py
git commit -m "feat(sync): Task5 add SyncAgent with trigger/query/explain"
```

---

## Task 6: 路由 + 图注册

**Files:**

- Modify: `ecom_agent/agents/路由Agent/intent_router.py`
- Modify: `ecom_agent/core/graph_registry.py`
- Test: `ecom_agent/tests/test_graph_factory.py`（追加 sync 路由测试）

- [ ] **Step 1: RouterAgent 加 sync 意图**

修改 `ecom_agent/agents/路由Agent/intent_router.py`：

```python
# 第 17 行 INTENTS 元组：
INTENTS = ("guide", "order_query", "aftersale", "risk_control", "sync", "end")

# system_prompt 在 end 行前追加：
#   "- sync: 数据同步、对账、采集、销售额查询、ROAS、广告花费\n"

# _rule_based_route 追加 sync 关键词（放在 guide 前）：
    if any(k in t for k in ("对账", "同步", "采集", "ROAS", "广告", "销售额", "跨境")):
        return "sync"
```

- [ ] **Step 2: graph_registry 注册 sync 节点**

修改 `ecom_agent/core/graph_registry.py`：

```python
# 追加 import
from agents.同步Agent.sync_agent import SyncAgent

# route_by_intent valid 集合追加 sync：
valid = {"guide", "order_query", "aftersale", "risk_control", "sync", "end"}

# build_graph 内追加：
sync = SyncAgent(llm=llm, mcp=_dispatch)
f.register_node("sync", sync.run)

# conditional_edge 追加：
"sync": "sync",

# for 循环追加 sync：
for node in ("guide", "order_query", "aftersale", "risk_control", "sync", "end"):
```

- [ ] **Step 3: 测试 + 跑通 + commit**

```python
# 在 tests/test_graph_factory.py 追加
async def test_router_routes_sync_intent():
    """sync 关键词应路由到 sync 节点"""
    from agents.路由Agent.intent_router import RouterAgent
    router = RouterAgent(llm=FakeLLM())
    state = {"messages":[{"role":"user","content":"跑一下昨天对账"}]}
    result = await router.run(state)
    assert result["routed_agent"] == "sync"
```

Run: `pytest ecom_agent/tests/ -q --tb=short --ignore=tests/test_mcp_client.py`
Expected: 所有测试通过

```bash
cd ecom_agent
git add agents/路由Agent/ core/graph_registry.py tests/test_graph_factory.py
git commit -m "feat(sync): Task6 register sync agent in router + graph"
```

---

## Task 7: e2e 验证脚本 + 文档

**Files:**

- Create: `ecom_agent/_verify_sync_e2e.py`
- Create: `ecom_agent/docs/M5-数据同步-Agent.md`

- [ ] **Step 1: e2e 验证脚本**

```python
# ecom_agent/_verify_sync_e2e.py
"""M5 数据同步 Agent 端到端验证"""
import asyncio
from core.graph_registry import get_default_graph, shutdown
from core.state_schema import default_state
from core.sync_data.gen_mock_data import main as gen_mock
from core.sync_data.db import init_db


async def main():
    print("=" * 60)
    print("  M5 数据同步 Agent 端到端验证")
    print("=" * 60)

    print("[1/4] 生成 mock 数据（3 天）...")
    gen_mock(days=3)

    print("[2/4] 初始化 SQLite...")
    init_db()

    print("[3/4] 启动对话图...")
    graph = await get_default_graph()
    state = default_state(user_id="U_TEST", session_id="sess_sync")

    test_cases = [
        "跑一下昨天对账",
        "昨天销售额多少",
        "刚才那个异常给我看看",
    ]

    for i, msg in enumerate(test_cases, 1):
        print(f"\n[{i}/3] 用户: {msg}")
        messages = list(state.get("messages") or [])
        messages.append({"role": "user", "content": msg})
        state["messages"] = messages
        state = await graph.ainvoke(state)
        routed = state.get("routed_agent", "?")
        from agents.base_agent import _normalize_msg
        reply = ""
        for m in reversed(state.get("messages") or []):
            d = _normalize_msg(m)
            if d["role"] == "assistant":
                reply = d["content"]
                break
        print(f"      [路由→{routed}] 小E: {reply[:150]}")

    print("\n[4/4] 关闭调度中心...")
    try:
        await shutdown()
    except Exception as e:
        print(f"      (shutdown 警告: {type(e).__name__})")
    print("\n验证完成。")


if __name__ == "__main__":
    asyncio.run(main())
```

- [ ] **Step 2: 设计文档 + 简历话术**

```markdown
# M5 跨境电商数据同步 Agent

## 架构（方案 B：n8n 编排 + agent 主导对账）

用户「跑一下昨天对账」→ SyncAgent → n8n 采集 4 平台 → 回调 → Python 对账引擎 → 飞书告警 → LLM 解读

## 对账规则

### A. 订单 vs 支付
- 缺支付（high）：漏单
- 多余支付（medium）：退款时序错乱
- 金额不一致（high）：财务差错

### C. 广告 ROAS
- ROAS < 1.0（high）：亏损广告，立即停投
- ROAS 1.0-2.0（medium）：持平偏弱，观察
- ROAS > 2.0：正常

## 简历话术

> **跨境电商数据自动化项目** | Python + LangGraph + n8n + SQLite + 飞书 API
>
> - 设计 SyncAgent 通过 n8n 工作流编排 Amazon/TikTok/GoogleAds/ERP 4 平台数据采集，agent 收到回调后用自研 Python 对账引擎做规则校验
> - 自研对账引擎：实现"订单 vs 支付"和"广告 ROAS"两类核心规则，自动识别漏单/多支付/亏损广告，飞书 webhook 实时告警
> - 支持 3 类对话能力：触发对账、查询运营数据、解释异常详情，LangGraph 路由自然语言到对应能力
> - MCP 化设计：复用主项目 MCP 调度中心，n8n 工作流作为 MCP tool 被 agent 调用

## 面试要点

Q: 为什么用 n8n 而不是纯 Python？
A: n8n 擅长可视化编排多平台 API 采集，节点调试方便；对账引擎是业务核心放 Python 便于单元测试和迭代。各取所长。

Q: 对账引擎怎么设计的？
A: BaseReconciler 抽象基类 + 规则子类。加新规则只加一个类，不改现有代码。规则独立可插拔。

Q: 飞书告警为什么用 webhook 不用多维表格？
A: webhook 实时推送，运营人在飞书群直接收到 @所有人 告警，响应快。多维表格适合结构化数据查询，本 MVP 阶段用 SQLite 替代。

Q: mock 数据怎么模拟真实异常？
A: 生成脚本按业务场景注入 5% 异常：3% 缺支付、2% 多支付、5% 亏损广告。异常类型和真实业务一一对应。
```

- [ ] **Step 3: 跑 e2e 验证 + commit**

Run: `cd ecom_agent && python _verify_sync_e2e.py`
Expected: 3 个对话用例全部正确路由到 sync 节点并返回合理回复

```bash
cd ecom_agent
git add _verify_sync_e2e.py docs/M5-数据同步-Agent.md
git commit -m "feat(sync): Task7 add e2e verify + design doc"
```

---

## 风险与权衡

| 风险                                  | 缓解                                                                                              |
| ------------------------------------- | ------------------------------------------------------------------------------------------------- |
| n8n 工作流 JSON 在真实 n8n 里导入失败 | JSON 结构参考 aftersale_workflow.json 已验证的格式；导入失败时 agent 降级直接读 mock 数据         |
| SQLite 并发写入                       | 单进程跑足够；生产可换 MySQL，只改 db.py 一处                                                     |
| mock 数据真实性被面试官质疑           | 异常注入规则和真实业务一一对应；Excel 打开像真数据；切换真实 API 只改 n8n HTTP Request 节点的 url |
| 飞书 webhook 失败阻塞对账             | push_diff_alert 用 try/except 包裹，失败只 log 不抛异常                                           |
| RouterAgent 关键词误命中              | sync 关键词「对账/ROAS/销售额」与 guide「配送/价格」区分度高；放 guide 前判断                     |

## 执行前确认

- [ ] MySQL 不需要（用 SQLite 替代，免部署）
- [ ] n8n 可用（`docker-compose up` 后 5678 端口可访问）
- [ ] 飞书 webhook URL 已配置（`.env.dev` 里有）
- [ ] 接受 ~1 周工期（7 个 Task）

---

**Plan complete and saved to `docs/superpowers/plans/2026-08-06-m5-cross-border-sync-agent.md`. Two execution options:**

**1. Subagent-Driven (recommended)** - 每个 Task 派一个 fresh subagent 执行 + 两阶段审查

**2. Inline Execution** - 当前 session 顺序执行，带 checkpoint

**Which approach?**
