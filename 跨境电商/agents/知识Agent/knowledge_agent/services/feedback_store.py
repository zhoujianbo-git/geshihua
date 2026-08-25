"""
问答反馈存储模块
记录用户对 AI 回答的评分反馈，用于后续优化 RAG 召回和重排效果
"""

import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional
from knowledge_agent.core.config import LOGS_DIR

# 反馈记录文件路径
FEEDBACK_FILE = LOGS_DIR / "feedback_records.json"


def save_feedback(
    chunk_id: str,
    user_id: str,
    question: str,
    rating: str,
    reason: Optional[str] = None
) -> Dict:
    """
    保存用户反馈记录
    :param chunk_id: 知识库文档 chunk ID
    :param user_id: 用户 ID
    :param question: 用户提问
    :param rating: 评分（useful / bad）
    :param reason: 点踩原因（版本规则冲突 / 检索内容无关 / 数据无权限 / 答案错误）
    :return: 反馈记录
    """
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    feedback_record = {
        "feedback_id": f"fb_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{user_id}",
        "chunk_id": chunk_id,
        "user_id": user_id,
        "question": question,
        "rating": rating,
        "reason": reason,
        "timestamp": datetime.now().isoformat()
    }

    # 读取现有记录
    records = []
    if FEEDBACK_FILE.exists():
        try:
            records = json.loads(FEEDBACK_FILE.read_text(encoding="utf-8"))
        except Exception:
            records = []

    # 添加新记录
    records.append(feedback_record)

    # 写入文件
    FEEDBACK_FILE.write_text(
        json.dumps(records, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(f"反馈已保存：{feedback_record['feedback_id']}")
    return feedback_record


def get_feedback_records(
    user_id: Optional[str] = None,
    rating: Optional[str] = None,
    limit: int = 100
) -> List[Dict]:
    """
    查询反馈记录
    :param user_id: 可选，按用户筛选
    :param rating: 可选，按评分筛选
    :param limit: 返回条数限制
    :return: 反馈记录列表
    """
    if not FEEDBACK_FILE.exists():
        return []

    try:
        records = json.loads(FEEDBACK_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []

    # 筛选条件
    if user_id:
        records = [r for r in records if r.get("user_id") == user_id]
    if rating:
        records = [r for r in records if r.get("rating") == rating]

    # 按时间倒序
    records.sort(key=lambda x: x.get("timestamp", ""), reverse=True)

    return records[:limit]


def get_feedback_stats() -> Dict:
    """
    获取反馈统计
    :return: 统计数据
    """
    if not FEEDBACK_FILE.exists():
        return {"total": 0, "useful": 0, "bad": 0, "reasons": {}}

    try:
        records = json.loads(FEEDBACK_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"total": 0, "useful": 0, "bad": 0, "reasons": {}}

    stats = {
        "total": len(records),
        "useful": sum(1 for r in records if r.get("rating") == "useful"),
        "bad": sum(1 for r in records if r.get("rating") == "bad"),
        "reasons": {}
    }

    # 统计点踩原因
    for r in records:
        if r.get("rating") == "bad" and r.get("reason"):
            reason = r["reason"]
            stats["reasons"][reason] = stats["reasons"].get(reason, 0) + 1

    return stats
