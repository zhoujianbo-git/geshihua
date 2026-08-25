"""签名工具

提供 HMAC-SHA256 / MD5 / SHA256 签名与验签，用于电商 API 鉴权。
参考 docs/大纲.md 阶段 2.4a。
"""

from __future__ import annotations

import hashlib
import hmac
from typing import Any, Mapping


def _normalize_params(params: Mapping[str, Any]) -> str:
    """规范化参数：剔除 None 值，按 key 字典序排序，拼接 key=value

    Example:
        {"b": 2, "a": 1, "c": None} -> "a=1&b=2"
    """
    items = []
    for k in sorted(params.keys()):
        v = params[k]
        if v is None:
            continue
        items.append(f"{k}={v}")
    return "&".join(items)


def md5_sign(text: str) -> str:
    """MD5 摘要（32 位小写十六进制）"""
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def sha256_sign(text: str) -> str:
    """SHA256 摘要"""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def hmac_sha256(secret: str, message: str) -> str:
    """HMAC-SHA256 签名"""
    return hmac.new(
        secret.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def sign_params(
    params: Mapping[str, Any],
    secret: str,
    *,
    method: str = "hmac_sha256",
) -> str:
    """对参数生成签名

    Args:
        params: 待签名参数（None 值会被剔除）
        secret: 密钥
        method: 签名算法（hmac_sha256 / md5 / sha256）

    Raises:
        ValueError: secret 为空 / 不支持的算法
    """
    if not secret:
        raise ValueError("secret 不能为空")
    message = _normalize_params(params)
    if method == "hmac_sha256":
        return hmac_sha256(secret, message)
    if method == "md5":
        # MD5 模式：secret + message + secret（电商常见做法）
        return md5_sign(f"{secret}{message}{secret}")
    if method == "sha256":
        return sha256_sign(f"{secret}{message}")
    raise ValueError(f"不支持的签名算法: {method}")


def verify_sign(
    params: Mapping[str, Any],
    secret: str,
    signature: str,
    *,
    method: str = "hmac_sha256",
) -> bool:
    """验签

    使用 hmac.compare_digest 进行恒定时间比较，防止时序攻击。
    """
    if not signature:
        return False
    expected = sign_params(params, secret, method=method)
    return hmac.compare_digest(expected, signature)
