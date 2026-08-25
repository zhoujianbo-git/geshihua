"""
问答反馈 API 路由
"""

from typing import Optional
from pydantic import BaseModel
from fastapi import APIRouter
from knowledge_agent.services.feedback_store import save_feedback, get_feedback_records, get_feedback_stats

router = APIRouter()


class FeedbackRequest(BaseModel):
    chunk_id: str
    user_id: str
    question: str
    rating: str  # useful / bad
    reason: Optional[str] = None


@router.post("/feedback")
async def submit_feedback(req: FeedbackRequest):
    """提交问答反馈"""
    result = save_feedback(
        chunk_id=req.chunk_id,
        user_id=req.user_id,
        question=req.question,
        rating=req.rating,
        reason=req.reason
    )
    return {
        "code": 200,
        "msg": "反馈已提交",
        "data": result
    }


@router.get("/feedback/records")
async def list_feedback(
    user_id: Optional[str] = None,
    rating: Optional[str] = None,
    limit: int = 100
):
    """查询反馈记录"""
    records = get_feedback_records(user_id, rating, limit)
    return {
        "code": 200,
        "msg": "查询成功",
        "data": records
    }


@router.get("/feedback/stats")
async def feedback_statistics():
    """获取反馈统计"""
    stats = get_feedback_stats()
    return {
        "code": 200,
        "msg": "统计成功",
        "data": stats
    }
