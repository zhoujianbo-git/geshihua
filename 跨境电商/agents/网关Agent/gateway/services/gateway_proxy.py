"""
网关请求转发核心
──────────────────────────────────────────
职责：
  1. 接收前端请求 → 根据路由表匹配后端服务 → 转发
  2. 透传请求头 / Body / Query 参数，不修改业务数据
  3. 统一错误处理（后端不可达时返回友好错误）

与 vite proxy 的区别：
  - vite proxy 是开发服务器功能，生产环境不可用
  - 网关是独立 FastAPI 进程，开发/生产通用
  - 网关可以在转发前后加入鉴权、日志、限流等中间逻辑
"""

import httpx
import logging
from typing import Optional
from fastapi import Request
from fastapi.responses import JSONResponse, Response
from gateway.core.gateway_config import service_registry

logger = logging.getLogger("gateway_proxy")

# ━━━ 全局复用客户端 ━━━
# 启动时创建，关停时关闭，所有转发请求共享连接池
_proxy_client: Optional[httpx.AsyncClient] = None


def get_proxy_client() -> httpx.AsyncClient:
    """获取全局复用客户端（懒初始化 + 自动重建）"""
    global _proxy_client
    if _proxy_client is None or _proxy_client.is_closed:
        _proxy_client = httpx.AsyncClient(
            timeout=60.0,
            follow_redirects=False,
            limits=httpx.Limits(
                max_connections=100,
                max_keepalive_connections=20,
                keepalive_expiry=30,
            ),
        )
        logger.info("网关代理客户端已初始化（连接池上限 100）")
    return _proxy_client


async def close_proxy_client():
    """关闭全局客户端（app lifespan 关停时调用）"""
    global _proxy_client
    if _proxy_client and not _proxy_client.is_closed:
        await _proxy_client.aclose()
        _proxy_client = None
        logger.info("网关代理客户端已关闭")


# 不复用的请求头（hop-by-hop headers）
_HOP_HEADERS = {
    "host", "connection", "keep-alive", "transfer-encoding",
    "te", "trailer", "upgrade", "proxy-authorization",
    "proxy-authenticate",
}


def _clean_headers(headers: dict) -> dict:
    """
    清理不适合转发的请求头
    
    保留：content-type, authorization, cookie, accept 等业务头
    移除：host, connection 等 hop-by-hop 头
    """
    return {
        k: v for k, v in headers.items()
        if k.lower() not in _HOP_HEADERS
    }


async def proxy_request(request: Request, target_path: str = None) -> Response:
    """
    通用请求转发
    
    流程：
      1. 从 request.url.path 提取路径
      2. 查路由表匹配后端服务地址
      3. 拼接完整目标 URL（后端基地址 + 原始路径）
      4. 转发请求（方法、头、Body、Query 全部透传）
      5. 将后端响应原样返回前端
    
    :param request: FastAPI 原始请求对象
    :param target_path: 可选，指定转发路径（默认用原始路径）
    """
    path = target_path or request.url.path
    method = request.method

    # ① 路由匹配
    service_name, base_url = service_registry.resolve(path)
    if not base_url:
        logger.warning(f"无匹配路由: {method} {path}")
        return JSONResponse(
            status_code=404,
            content={"code": 404, "message": f"网关未找到路由: {path}"}
        )

    # ② 构建目标 URL
    target_url = f"{base_url}{path}"
    if request.url.query:
        target_url += f"?{request.url.query}"

    # ③ 读取请求体
    body = await request.body() if method in ("POST", "PUT", "PATCH") else None

    # ④ 清理并转发请求头
    headers = _clean_headers(dict(request.headers))

    # ⑤ 发送请求（复用全局连接池）
    logger.info(f"[{service_name}] {method} {path}")
    try:
        client = get_proxy_client()
        resp = await client.request(
            method=method,
            url=target_url,
            headers=headers,
            content=body,
        )
    except httpx.ConnectError:
        logger.error(f"[{service_name}] 服务不可达: {target_url}")
        return JSONResponse(
            status_code=502,
            content={"code": 502, "message": f"{service_name} 服务不可达"}
        )
    except httpx.TimeoutException:
        logger.error(f"[{service_name}] 请求超时: {target_url}")
        return JSONResponse(
            status_code=504,
            content={"code": 504, "message": f"{service_name} 请求超时"}
        )

    # ⑥ 构建响应（透传状态码 + 清理 hop headers）
    resp_headers = _clean_headers(dict(resp.headers))
    # 移除 content-encoding 防止双重解压
    resp_headers.pop("content-encoding", None)
    resp_headers.pop("content-length", None)

    return Response(
        content=resp.content,
        status_code=resp.status_code,
        headers=resp_headers,
        media_type=resp.headers.get("content-type"),
    )


async def check_all_services() -> dict:
    """
    检查所有后端服务的健康状态
    
    前端启动时调用，一次性获取所有服务状态，
    避免前端分别调用各 Agent 的 /health 接口。
    
    Returns:
        {
            "knowledge":  {"online": True,  "url": "http://..."},
            "procurement": {"online": True,  "url": "http://..."},
            "finance":    {"online": False, "url": "http://..."},
        }
    """
    results = {}
    client = get_proxy_client()
    for name, base_url in service_registry.SERVICES.items():
        try:
            resp = await client.get(f"{base_url}/health", timeout=5.0)
            results[name] = {
                "online": resp.status_code == 200,
                "url": base_url,
            }
        except Exception:
            results[name] = {
                "online": False,
                "url": base_url,
            }
    return results
