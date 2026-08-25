"""
采购 Agent 数据模型
"""

from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class InventoryItem(BaseModel):
    sku: str
    name: str
    category: str = ""
    current_stock: int = 0
    safety_stock: int = 0
    warehouse: str = ""
    unit_cost: float = 0.0
    last_updated: str = ""


class InventoryCreate(BaseModel):
    sku: str
    name: str
    category: str = ""
    current_stock: int = 0
    safety_stock: int = 0
    warehouse: str = ""
    unit_cost: float = 0.0


class ProcurementSuggestion(BaseModel):
    suggestion_id: str
    sku: str
    sku_name: str = ""
    current_stock: int = 0
    safety_stock: int = 0
    suggested_quantity: int = 0
    reason: str = ""
    priority: str = "normal"
    status: str = "pending"
    created_by: str = ""
    created_at: str = ""


class ProcurementOrderItem(BaseModel):
    sku: str
    name: str = ""
    quantity: int = 0
    unit_price: float = 0.0


class ProcurementOrderCreate(BaseModel):
    supplier: str
    items: List[ProcurementOrderItem]
    remark: str = ""


class ProcurementOrder(BaseModel):
    order_id: str
    supplier: str
    items: List[ProcurementOrderItem]
    total_amount: float = 0.0
    status: str = "draft"
    remark: str = ""
    created_by: str = ""
    created_at: str = ""
    updated_at: str = ""
