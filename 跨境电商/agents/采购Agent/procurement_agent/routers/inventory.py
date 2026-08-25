"""
库存 API 路由
"""

from typing import Optional
from fastapi import APIRouter, Header
from pydantic import BaseModel

from procurement_agent.services.inventory_service import (
    list_inventory, add_inventory, update_inventory, delete_inventory,
    batch_import_inventory, generate_suggestions, list_suggestions,
    update_suggestion_status
)
from procurement_agent.core.models import InventoryCreate

router = APIRouter()


def _get_user(authorization: Optional[str] = Header(None)) -> dict:
    """简化版：从 token 获取用户（后续对接知识 Agent 的认证）"""
    return {"user_id": "procurement", "role": "采购专员"}


@router.get("/inventory")
async def api_list_inventory(sku: str = ""):
    items = list_inventory(sku_filter=sku)
    return {"code": 200, "data": items}


@router.post("/inventory")
async def api_add_inventory(item: InventoryCreate):
    ok, msg, data = add_inventory(item)
    return {"code": 200 if ok else 400, "msg": msg, "data": data}


@router.put("/inventory/{sku}")
async def api_update_inventory(sku: str, item: InventoryCreate):
    ok, msg, data = update_inventory(sku, item)
    return {"code": 200 if ok else 400, "msg": msg, "data": data}


@router.delete("/inventory/{sku}")
async def api_delete_inventory(sku: str):
    ok, msg = delete_inventory(sku)
    return {"code": 200 if ok else 400, "msg": msg}


@router.post("/inventory/import")
async def api_batch_import(records: list):
    added, errors = batch_import_inventory(records)
    return {"code": 200, "data": {"added": added, "errors": errors}}


@router.post("/inventory/generate-suggestions")
async def api_generate_suggestions(authorization: Optional[str] = Header(None)):
    user = _get_user(authorization)
    suggestions = generate_suggestions(created_by=user.get("user_id", ""))
    return {"code": 200, "data": suggestions}


@router.get("/suggestions")
async def api_list_suggestions(status: str = ""):
    suggestions = list_suggestions(status_filter=status)
    return {"code": 200, "data": suggestions}


@router.put("/suggestions/{suggestion_id}")
async def api_update_suggestion(suggestion_id: str, status: str = ""):
    ok, msg = update_suggestion_status(suggestion_id, status)
    return {"code": 200 if ok else 400, "msg": msg}
