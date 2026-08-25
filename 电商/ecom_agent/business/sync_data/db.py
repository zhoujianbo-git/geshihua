# ecom_agent/business/sync_data/db.py
"""SQLite session 工厂（单例 engine，全局共享）"""
from __future__ import annotations
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from config.settings import get_settings
from business.sync_data.models import Base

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
