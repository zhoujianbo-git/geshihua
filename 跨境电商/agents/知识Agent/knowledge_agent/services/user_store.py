"""
用户管理服务
实现用户注册、登录、JWT token 生成与验证
"""

import json
import hashlib
import secrets
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from knowledge_agent.core.config import USERS_FILE, LOGS_DIR, JWT_SECRET, JWT_EXPIRE_HOURS

LOGS_DIR.mkdir(parents=True, exist_ok=True)
if not USERS_FILE.exists():
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump([], f, ensure_ascii=False, indent=2)

DEFAULT_ADMIN = {
    "user_id": "admin",
    "username": "admin",
    "password_hash": hashlib.sha256("admin123".encode()).hexdigest(),
    "display_name": "系统管理员",
    "role": "管理员",
    "base_category": [
        "platform_rules", "compliance_docs", "product_selection",
        "marketing_strategy", "pricing_strategy", "logistics_rules",
        "customer_service_faq", "procurement_inventory", "operation_sop",
        "packaging_design", "brand_strategy"
    ],
    "created_at": datetime.now().isoformat()
}

DEFAULT_EMPLOYEE = {
    "user_id": "employee",
    "username": "employee",
    "password_hash": hashlib.sha256("employee123".encode()).hexdigest(),
    "display_name": "运营专员",
    "role": "运营专员",
    "base_category": ["platform_rules", "operation_sop", "marketing_strategy", "product_selection"],
    "created_at": datetime.now().isoformat()
}

DEFAULT_PROCUREMENT = {
    "user_id": "procurement",
    "username": "procurement",
    "password_hash": hashlib.sha256("procurement123".encode()).hexdigest(),
    "display_name": "采购专员",
    "role": "采购专员",
    "base_category": ["procurement_inventory", "operation_sop", "platform_rules"],
    "created_at": datetime.now().isoformat()
}

DEFAULT_FINANCE = {
    "user_id": "finance",
    "username": "finance",
    "password_hash": hashlib.sha256("finance123".encode()).hexdigest(),
    "display_name": "财务主管",
    "role": "财务主管",
    "base_category": ["finance", "platform_rules", "compliance_docs"],
    "created_at": datetime.now().isoformat()
}


def _load_users() -> List[Dict]:
    try:
        return json.loads(USERS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save_users(users: List[Dict]):
    USERS_FILE.write_text(json.dumps(users, ensure_ascii=False, indent=2), encoding="utf-8")


def _ensure_defaults():
    users = _load_users()
    ids = {u["user_id"] for u in users}
    if "admin" not in ids:
        users.append(DEFAULT_ADMIN.copy())
    if "employee" not in ids:
        users.append(DEFAULT_EMPLOYEE.copy())
    if "procurement" not in ids:
        users.append(DEFAULT_PROCUREMENT.copy())
    if "finance" not in ids:
        users.append(DEFAULT_FINANCE.copy())
    _save_users(users)


_ensure_defaults()


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def generate_token(user_id: str) -> str:
    token = secrets.token_hex(32)
    return token


def register_user(
    username: str,
    password: str,
    display_name: str,
    role: str = "员工",
    base_category: Optional[List[str]] = None
) -> Tuple[bool, str, Optional[Dict]]:
    users = _load_users()
    if any(u["username"] == username for u in users):
        return False, "用户名已存在", None

    VALID_ROLES = ("管理员", "运营专员", "采购专员", "客服专员", "物流专员", "财务专员")
    if role not in VALID_ROLES:
        return False, f"角色只能是: {', '.join(VALID_ROLES)}", None

    ROLE_CATEGORIES = {
        "管理员": [
            "platform_rules", "compliance_docs", "product_selection",
            "marketing_strategy", "pricing_strategy", "logistics_rules",
            "customer_service_faq", "procurement_inventory", "operation_sop",
            "packaging_design", "brand_strategy"
        ],
        "运营专员": ["platform_rules", "operation_sop", "marketing_strategy", "product_selection"],
        "采购专员": ["procurement_inventory", "operation_sop", "platform_rules"],
        "客服专员": ["customer_service_faq", "operation_sop", "platform_rules"],
        "物流专员": ["logistics_rules", "operation_sop", "platform_rules"],
        "财务专员": ["pricing_strategy", "operation_sop", "platform_rules"],
    }

    if base_category is None:
        base_category = ROLE_CATEGORIES.get(role, ["platform_rules"])

    user_id = f"u_{int(time.time())}_{secrets.token_hex(4)}"
    user = {
        "user_id": user_id,
        "username": username,
        "password_hash": hash_password(password),
        "display_name": display_name,
        "role": role,
        "base_category": base_category,
        "created_at": datetime.now().isoformat()
    }
    users.append(user)
    _save_users(users)

    token = generate_token(user_id)
    user_copy = {k: v for k, v in user.items() if k != "password_hash"}
    user_copy["token"] = token
    user_copy["token_expires_at"] = (datetime.now() + timedelta(hours=JWT_EXPIRE_HOURS)).isoformat()
    return True, "注册成功", user_copy


def login_user(username: str, password: str) -> Tuple[bool, str, Optional[Dict]]:
    users = _load_users()
    pw_hash = hash_password(password)
    user = next((u for u in users if u["username"] == username and u["password_hash"] == pw_hash), None)
    if not user:
        return False, "用户名或密码错误", None

    token = generate_token(user["user_id"])
    save_user_token(user["user_id"], token)
    user_copy = {k: v for k, v in user.items() if k != "password_hash"}
    user_copy["token"] = token
    user_copy["token_expires_at"] = (datetime.now() + timedelta(hours=JWT_EXPIRE_HOURS)).isoformat()
    return True, "登录成功", user_copy


def verify_token(token: str) -> Optional[Dict]:
    if not token:
        return None
    users = _load_users()
    for u in users:
        if u.get("current_token") == token:
            return {k: v for k, v in u.items() if k != "password_hash"}
    return None


def save_user_token(user_id: str, token: str):
    users = _load_users()
    for u in users:
        if u["user_id"] == user_id:
            u["current_token"] = token
            u["token_expires_at"] = (datetime.now() + timedelta(hours=JWT_EXPIRE_HOURS)).isoformat()
            _save_users(users)
            return
    _save_users(users)


def get_user_by_id(user_id: str) -> Optional[Dict]:
    users = _load_users()
    user = next((u for u in users if u["user_id"] == user_id), None)
    if user:
        return {k: v for k, v in user.items() if k != "password_hash"}
    return None


def get_user_categories(user_id: str) -> Optional[List[str]]:
    users = _load_users()
    user = next((u for u in users if u["user_id"] == user_id), None)
    if user:
        return user.get("base_category", [])
    return None
