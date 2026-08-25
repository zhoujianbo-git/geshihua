"""
知识库操作记录服务
记录所有对向量库的增删改操作
"""

import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict

from knowledge_agent.core.config import LOGS_DIR

OP_LOG_FILE = LOGS_DIR / "operation_log.json"
LOGS_DIR.mkdir(parents=True, exist_ok=True)

if not OP_LOG_FILE.exists():
    OP_LOG_FILE.write_text("[]", encoding="utf-8")


def _load_logs() -> List[Dict]:
    try:
        return json.loads(OP_LOG_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save_logs(logs: List[Dict]):
    OP_LOG_FILE.write_text(json.dumps(logs, ensure_ascii=False, indent=2), encoding="utf-8")


def log_operation(
    action: str,
    file_name: str = "",
    category: str = "",
    detail: str = "",
    operator: str = "system"
):
    """
    记录一条操作日志
    :param action: upload / sync / delete
    :param file_name: 文件名
    :param category: 分类
    :param detail: 详情描述
    :param operator: 操作人
    """
    logs = _load_logs()
    entry = {
        "id": len(logs) + 1,
        "action": action,
        "file_name": file_name,
        "category": category,
        "detail": detail,
        "operator": operator,
        "time": datetime.now().isoformat()
    }
    logs.append(entry)
    # 只保留最近 500 条
    if len(logs) > 500:
        logs = logs[-500:]
    _save_logs(logs)
    return entry


def get_operation_logs(limit: int = 50, offset: int = 0) -> Dict:
    """获取操作记录列表（倒序，最新的在前）"""
    logs = _load_logs()
    logs.reverse()
    total = len(logs)
    page = logs[offset: offset + limit]
    return {
        "total": total,
        "logs": page
    }
