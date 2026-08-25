import pytest
import json
from datetime import date
from business.sync_data.db import init_db, get_db_session
from business.sync_data.models import SyncOrder
from business.sync_data.loader import MockDataLoader
from business.sync_data.gen_mock_data import _gen_one_day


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
