from typing import Optional
from fastapi import APIRouter, Query
from knowledge_agent.services.vector_db import search_knowledge

router = APIRouter()


@router.get("/search")
async def search(
    q: str = Query(..., description="查询内容"),
    top_k: int = Query(4, ge=1, le=20),
    filter_filename: Optional[str] = Query(None, description="限定检索指定文件"),
    min_score: float = Query(0.0, description="相似度阈值，归一化后范围 0~1，越高越严格")
):
    """向量检索知识库"""
    results = search_knowledge(q, top_k, filter_filename, min_score)
    return {
        "code": 200,
        "msg": "检索成功",
        "data": results
    }