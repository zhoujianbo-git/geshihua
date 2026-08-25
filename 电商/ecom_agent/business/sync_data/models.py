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
