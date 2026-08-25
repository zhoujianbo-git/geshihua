"""
权限管理服务
实现跨部门临时权限申请、审批、过期清理
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional
from knowledge_agent.core.config import PERMISSIONS_FILE, LOGS_DIR

LOGS_DIR.mkdir(parents=True, exist_ok=True)
if not PERMISSIONS_FILE.exists():
    with open(PERMISSIONS_FILE, "w", encoding="utf-8") as f:
        json.dump([], f, ensure_ascii=False, indent=2)


def _load_permissions() -> List[Dict]:
    try:
        return json.loads(PERMISSIONS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save_permissions(perms: List[Dict]):
    PERMISSIONS_FILE.write_text(json.dumps(perms, ensure_ascii=False, indent=2), encoding="utf-8")


def submit_permission_request(
    user_id: str,
    target_category: str,
    data_scope: str,
    reason: str,
    expire_hours: int = 24
) -> Dict:
    """
    提交跨板块临时权限申请
    :param user_id: 申请人用户ID
    :param target_category: 目标板块
    :param data_scope: 可查看范围 (public/secret)
    :param reason: 申请原因
    :param expire_hours: 有效时长（小时）
    :return: 申请记录
    """
    perms = _load_permissions()
    
    request_id = f"perm_{int(datetime.now().timestamp())}_{user_id}"
    request = {
        "request_id": request_id,
        "user_id": user_id,
        "target_category": target_category,
        "data_scope": data_scope,
        "reason": reason,
        "status": "pending",
        "created_at": datetime.now().isoformat(),
        "expire_at": (datetime.now() + timedelta(hours=expire_hours)).isoformat(),
        "approved_by": None,
        "approved_at": None
    }
    
    perms.append(request)
    _save_permissions(perms)
    
    return request


def approve_permission_request(
    request_id: str,
    admin_user_id: str
) -> Optional[Dict]:
    """
    管理员审批通过权限申请
    :param request_id: 申请ID
    :param admin_user_id: 审批管理员ID
    :return: 更新后的申请记录，未找到返回None
    """
    perms = _load_permissions()
    
    for p in perms:
        if p["request_id"] == request_id and p["status"] == "pending":
            p["status"] = "approved"
            p["approved_by"] = admin_user_id
            p["approved_at"] = datetime.now().isoformat()
            _save_permissions(perms)
            return p
    
    return None


def reject_permission_request(
    request_id: str,
    admin_user_id: str
) -> Optional[Dict]:
    """
    管理员拒绝权限申请
    """
    perms = _load_permissions()
    
    for p in perms:
        if p["request_id"] == request_id and p["status"] == "pending":
            p["status"] = "rejected"
            p["approved_by"] = admin_user_id
            p["approved_at"] = datetime.now().isoformat()
            _save_permissions(perms)
            return p
    
    return None


def get_user_approved_categories(user_id: str) -> List[Dict]:
    """
    获取用户当前有效的审批权限（未过期）
    :return: 审批权限列表
    """
    perms = _load_permissions()
    now = datetime.now()
    
    valid_perms = []
    for p in perms:
        if p["user_id"] == user_id and p["status"] == "approved":
            expire_at = datetime.fromisoformat(p["expire_at"])
            if expire_at > now:
                valid_perms.append(p)
    
    return valid_perms


def get_user_all_categories(user_id: str, base_categories: List[str]) -> Dict:
    """
    获取用户完整权限：本职分类 + 审批通过的临时权限
    :param user_id: 用户ID
    :param base_categories: 用户本职分类
    :return: 权限字典
    """
    approved_perms = get_user_approved_categories(user_id)
    
    approved_categories = []
    data_scope_map = {}
    
    for perm in approved_perms:
        cat = perm["target_category"]
        if cat not in approved_categories:
            approved_categories.append(cat)
        data_scope_map[cat] = perm["data_scope"]
    
    return {
        "base_categories": base_categories,
        "approved_categories": approved_categories,
        "all_categories": list(set(base_categories + approved_categories)),
        "data_scope": data_scope_map
    }


def get_pending_requests() -> List[Dict]:
    """获取所有待审批的申请"""
    perms = _load_permissions()
    return [p for p in perms if p["status"] == "pending"]


def get_user_requests(user_id: str) -> List[Dict]:
    """获取用户的所有申请记录"""
    perms = _load_permissions()
    return [p for p in perms if p["user_id"] == user_id]


def clean_expired_permissions():
    """清理已过期的权限记录"""
    perms = _load_permissions()
    now = datetime.now()
    
    cleaned = []
    for p in perms:
        if p["status"] == "approved":
            expire_at = datetime.fromisoformat(p["expire_at"])
            if expire_at > now:
                cleaned.append(p)
        else:
            cleaned.append(p)
    
    _save_permissions(cleaned)
    return len(perms) - len(cleaned)
