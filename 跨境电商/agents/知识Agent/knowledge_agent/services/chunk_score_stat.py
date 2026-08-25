"""
Chunk 评分统计服务
记录每个 chunk 的差评率，用于 RAG 检索时的 rerank 权重调整
"""

import json
from pathlib import Path
from typing import Dict, Optional
from knowledge_agent.core.config import CHUNK_SCORE_FILE, LOGS_DIR

LOGS_DIR.mkdir(parents=True, exist_ok=True)
if not CHUNK_SCORE_FILE.exists():
    with open(CHUNK_SCORE_FILE, "w", encoding="utf-8") as f:
        json.dump({}, f, ensure_ascii=False, indent=2)


def _load_stats() -> Dict:
    try:
        return json.loads(CHUNK_SCORE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_stats(stats: Dict):
    CHUNK_SCORE_FILE.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")


def record_feedback(chunk_id: str, rating: str):
    """记录一次反馈到 chunk 评分"""
    stats = _load_stats()
    
    if chunk_id not in stats:
        stats[chunk_id] = {"total": 0, "useful": 0, "bad": 0}
    
    stats[chunk_id]["total"] += 1
    if rating == "useful":
        stats[chunk_id]["useful"] += 1
    elif rating == "bad":
        stats[chunk_id]["bad"] += 1
    
    _save_stats(stats)


def get_bad_rate(chunk_id: str) -> float:
    """获取 chunk 的差评率 (0.0 ~ 1.0)"""
    stats = _load_stats()
    if chunk_id not in stats or stats[chunk_id]["total"] == 0:
        return 0.0
    return stats[chunk_id]["bad"] / stats[chunk_id]["total"]


def get_chunk_score(chunk_id: str) -> float:
    """
    获取 chunk 的质量评分 (0.0 ~ 1.0)
    好评率越高，分数越高，用于 rerank 加权
    """
    stats = _load_stats()
    if chunk_id not in stats or stats[chunk_id]["total"] == 0:
        return 0.5
    return stats[chunk_id]["useful"] / stats[chunk_id]["total"]
