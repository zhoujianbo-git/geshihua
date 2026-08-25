"""
供应商管理 API 路由
- 供应商列表
- 供应商评估
- 供应商比价
- 供应商交期跟踪
"""

from fastapi import APIRouter

router = APIRouter()


@router.get("/suppliers")
async def list_suppliers():
    """获取供应商列表"""
    pass


@router.get("/suppliers/{supplier_id}/evaluate")
async def evaluate_supplier(supplier_id: str):
    """评估供应商（质量、交期、价格）"""
    pass


@router.post("/suppliers/compare")
async def compare_suppliers():
    """供应商比价"""
    pass


@router.get("/suppliers/{supplier_id}/lead-time")
async def track_lead_time(supplier_id: str):
    """跟踪供应商交期"""
    pass
