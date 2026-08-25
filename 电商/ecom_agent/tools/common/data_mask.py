"""数据脱敏工具

对手机号、身份证、邮箱、姓名、银行卡、地址等敏感字段进行脱敏。
参考 docs/大纲.md 阶段 2.4a。
"""

from __future__ import annotations

from typing import Any


def mask_phone(phone: str) -> str:
    """手机号脱敏：保留前 3 后 4，中间 4 位 *"""
    if not phone:
        return ""
    if len(phone) < 7:
        return phone
    return phone[:3] + "****" + phone[-4:]


def mask_id_card(id_card: str) -> str:
    """身份证脱敏：保留前 6 后 4，中间用 *"""
    if not id_card:
        return ""
    if len(id_card) < 10:
        return id_card
    return id_card[:6] + "*" * (len(id_card) - 10) + id_card[-4:]


def mask_email(email: str) -> str:
    """邮箱脱敏：用户名保留首字符，域名保留"""
    if not email or "@" not in email:
        return email or ""
    name, domain = email.split("@", 1)
    if len(name) <= 1:
        masked_name = name
    else:
        masked_name = name[0] + "*" * (len(name) - 1)
    return f"{masked_name}@{domain}"


def mask_name(name: str) -> str:
    """姓名脱敏：保留首字，其余 *"""
    if not name:
        return ""
    if len(name) == 1:
        return name
    return name[0] + "*" * (len(name) - 1)


def mask_bank_card(card: str) -> str:
    """银行卡脱敏：保留前 4 后 4，中间 *"""
    if not card:
        return ""
    if len(card) < 8:
        return card
    return card[:4] + "*" * (len(card) - 8) + card[-4:]


def mask_address(addr: str) -> str:
    """地址脱敏：保留前 6 字符，其余 *"""
    if not addr:
        return ""
    if len(addr) <= 6:
        return addr
    return addr[:6] + "*" * (len(addr) - 6)


# 字段类型 -> 处理函数映射
_MASK_HANDLERS = {
    "phone": mask_phone,
    "id_card": mask_id_card,
    "email": mask_email,
    "name": mask_name,
    "bank_card": mask_bank_card,
    "address": mask_address,
}


def mask_field(value: str, field_type: str) -> str:
    """根据字段类型脱敏

    Args:
        value: 原始值
        field_type: phone / id_card / email / name / bank_card / address

    Raises:
        ValueError: 不支持的字段类型
    """
    handler = _MASK_HANDLERS.get(field_type)
    if handler is None:
        raise ValueError(f"不支持的脱敏字段类型: {field_type}")
    return handler(value)


def mask_dict(data: dict[str, Any], mapping: dict[str, str]) -> dict[str, Any]:
    """批量脱敏 dict 中指定字段

    Args:
        data: 原始 dict
        mapping: {字段名: 字段类型}，仅对一层字段处理

    Returns:
        脱敏后的 dict（深拷贝，不改原数据）
    """
    import copy
    result = copy.deepcopy(data)
    for field, field_type in mapping.items():
        if field in result and result[field] is not None:
            result[field] = mask_field(str(result[field]), field_type)
    return result
