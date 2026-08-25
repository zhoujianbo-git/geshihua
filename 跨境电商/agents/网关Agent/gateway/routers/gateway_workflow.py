"""
工作流网关路由 — n8n 操作统一入口
──────────────────────────────────────────
前端所有 n8n 相关操作都通过此路由：
  - n8n 状态检测（替代之前直接调采购Agent的 /n8n-status）
  - n8n 登录（替代之前 vite proxy 的 /n8n/rest/login）
  - n8n iframe 代理（替代之前 vite proxy 的 /n8n/ 路径）
  - 工作流列表 / 执行历史 / 触发 / 激活停用

设计思路：
  之前前端通过 vite proxy 直连 n8n（/n8n/rest/login + /n8n/ iframe）
  现在全部收归网关，前端只调网关 API，网关统一转 n8n
  
  好处：
  1. 生产环境也能用（不依赖 vite dev proxy）
  2. Cookie 管理集中化
  3. 可以在网关层加限流、日志、权限校验
"""

import sys
from pathlib import Path

_project_root = str(Path(__file__).resolve().parent.parent.parent.parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse, HTMLResponse
from typing import Optional, Dict, Any
import logging
import httpx

from gateway.services.n8n_session import n8n_session
from gateway.core.gateway_config import n8n_gw_config

logger = logging.getLogger("gateway_workflow")

router = APIRouter(prefix="/gateway", tags=["网关 - 工作流管理"])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  n8n 连接状态（前端启动时检测）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get("/n8n-status")
async def get_n8n_status():
    """
    检查 n8n 工作流引擎连接状态
    
    前端启动时调用，判断 n8n 是否可用：
      - 可用 → 显示 iframe 嵌入 n8n 编辑器
      - 不可用 → 显示"n8n 未启动"提示
    
    返回的数据结构与之前采购Agent的 /n8n-status 一致，
    前端无需大改，只需换调用地址。
    """
    is_online = await n8n_session.health_check()

    workflow_id = ""
    if is_online:
        workflow_id = await n8n_session.get_workflow_id()

    return {
        "code": 200,
        "data": {
            "online": is_online,
            "n8n_url": n8n_gw_config.base_url,
            "editor_url": f"{n8n_gw_config.base_url}/workflow",
            "workflow_id": workflow_id,
            "workflow_editor_url": f"{n8n_gw_config.base_url}/workflow/{workflow_id}" if workflow_id else "",
        },
        "message": "n8n 在线" if is_online else "n8n 服务不可达"
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  n8n 登录（前端调用后网关自动管理 Cookie）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.post("/n8n-login")
async def n8n_login():
    """
    触发网关对 n8n 的登录
    
    前端调用此接口让网关主动登录 n8n，
    后续所有 n8n 操作由网关自动携带 Cookie。
    
    替代之前前端直接调 /n8n/rest/login 的方式。
    """
    # 强制重新登录
    n8n_session._logged_in = False
    await n8n_session._ensure_client()

    if n8n_session._logged_in:
        return {"code": 200, "message": "n8n 登录成功", "data": {"cookies": list(n8n_session._cookies.keys())}}
    return {"code": 500, "message": "n8n 登录失败，请检查 n8n 服务"}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  n8n iframe 代理（HTML + 静态资源）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.api_route("/n8n-proxy/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def n8n_proxy(request: Request, path: str):
    """
    n8n 全路径代理（替代 vite proxy 的 /n8n/ 规则）
    
    功能：
    - 透传所有 n8n 请求（HTML 页面、JS/CSS 静态资源、REST API）
    - 自动注入 Cookie 维持认证
    - HTML 响应改写：将资源路径 /assets/ → /gateway/n8n-proxy/assets/
    
    为什么不用 n8n_session：
    - iframe 内的请求是浏览器直接发起的，需要完整透传
    - 包括 Cookie、Content-Type 等所有头信息
    """
    target_path = f"/{path}"
    method = request.method

    # 读取请求体
    body = await request.body() if method in ("POST", "PUT", "PATCH") else None

    # 构建请求头（注入 n8n cookie）
    headers = {
        "Accept-Encoding": "identity",  # 禁止压缩，方便改写 HTML
    }
    if n8n_session._cookies:
        cookie_str = "; ".join(f"{k}={v}" for k, v in n8n_session._cookies.items())
        headers["Cookie"] = cookie_str

    # 透传 content-type
    ct = request.headers.get("content-type")
    if ct:
        headers["Content-Type"] = ct

    try:
        resp = await n8n_session.proxy_raw(method, target_path, headers=headers, content=body)
    except Exception as e:
        logger.error(f"n8n 代理失败: {method} {target_path} - {e}")
        return JSONResponse(status_code=502, content={"code": 502, "message": "n8n 代理失败"})

    if resp is None:
        return JSONResponse(status_code=502, content={"code": 502, "message": "n8n 不可达"})

    # 捕获 n8n 返回的 cookie（session 续期）
    for name, value in resp.cookies.items():
        n8n_session._cookies[name] = value

    # 构建响应头
    resp_headers = {}
    for k, v in resp.headers.items():
        lower = k.lower()
        if lower in ("set-cookie", "x-frame-options", "content-security-policy",
                      "content-encoding", "transfer-encoding", "content-length"):
            continue
        resp_headers[k] = v

    content_type = resp.headers.get("content-type", "")
    is_html = "text/html" in content_type

    if is_html:
        # HTML 响应：改写资源路径 + 注入 base href
        html = resp.text
        # 改写绝对路径资源引用
        html = html.replace('src="/', 'src="/gateway/n8n-proxy/')
        html = html.replace('href="/', 'href="/gateway/n8n-proxy/')
        # 注入 base href 让 n8n SPA 路由基于 /gateway/n8n-proxy/
        html = html.replace("<head>", '<head><base href="/gateway/n8n-proxy/">')
        # 改写 BASE_PATH
        html = html.replace("window.BASE_PATH = '/';", "window.BASE_PATH = '/gateway/n8n-proxy/';")
        html = html.replace('window.BASE_PATH = "/";', 'window.BASE_PATH = "/gateway/n8n-proxy/";')
        # 注入 fetch/XHR 拦截器：把 n8n SPA 发的 /rest/... 绝对路径改写为 /gateway/n8n-proxy/rest/...
        # 这样 iframe 内的 API 请求也走网关代理（网关已持有 n8n cookie）
        interceptor = """
<script>
(function(){
  // 拦截 fetch
  var origFetch = window.fetch;
  window.fetch = function(url, opts) {
    if (typeof url === 'string' && url.startsWith('/rest')) {
      url = '/gateway/n8n-proxy' + url;
    }
    return origFetch.call(this, url, opts);
  };
  // 拦截 XMLHttpRequest
  var origOpen = XMLHttpRequest.prototype.open;
  XMLHttpRequest.prototype.open = function(method, url) {
    if (typeof url === 'string' && url.startsWith('/rest')) {
      arguments[1] = '/gateway/n8n-proxy' + url;
    }
    return origOpen.apply(this, arguments);
  };
})();
</script>
"""
        html = html.replace("<head>", "<head>" + interceptor)
        return HTMLResponse(content=html, status_code=resp.status_code, headers=resp_headers)

    # 非 HTML：直接透传
    return Response(
        content=resp.content,
        status_code=resp.status_code,
        headers=resp_headers,
        media_type=content_type or None,
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  工作流操作代理（列表 / 详情 / 激活 / 触发 / 执行历史）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get("/workflow/list")
async def list_workflows(active: Optional[bool] = None, limit: int = 50):
    """获取 n8n 中所有工作流列表"""
    params: Dict[str, Any] = {"limit": limit}
    if active is not None:
        params["active"] = str(active).lower()

    resp = await n8n_session.request("GET", "/workflows", params=params)
    if resp and resp.status_code == 200:
        data = resp.json()
        return {"code": 200, "data": data.get("data", []), "total": len(data.get("data", []))}
    return {"code": 500, "data": [], "message": "获取工作流列表失败"}


@router.get("/workflow/{workflow_id}")
async def get_workflow(workflow_id: str):
    """获取单个工作流详情"""
    resp = await n8n_session.request("GET", f"/workflows/{workflow_id}")
    if resp and resp.status_code == 200:
        return {"code": 200, "data": resp.json()}
    return {"code": 404, "data": None, "message": "工作流不存在"}


@router.post("/workflow/{workflow_id}/activate")
async def activate_workflow(workflow_id: str):
    """激活工作流"""
    resp = await n8n_session.request("POST", f"/workflows/{workflow_id}/activate")
    if resp and resp.status_code == 200:
        return {"code": 200, "message": "工作流已激活"}
    return {"code": 500, "message": "激活失败"}


@router.post("/workflow/{workflow_id}/deactivate")
async def deactivate_workflow(workflow_id: str):
    """停用工作流"""
    resp = await n8n_session.request("POST", f"/workflows/{workflow_id}/deactivate")
    if resp and resp.status_code == 200:
        return {"code": 200, "message": "工作流已停用"}
    return {"code": 500, "message": "停用失败"}


@router.post("/workflow/{workflow_id}/run")
async def run_workflow(workflow_id: str, payload: Optional[Dict[str, Any]] = None):
    """手动触发工作流执行（通过 Webhook）"""
    logger.info(f"网关触发工作流: {workflow_id}")
    resp = await n8n_session.proxy_raw(
        "POST",
        f"/webhook/procurement/{workflow_id}",
        json=payload or {},
        headers={"Content-Type": "application/json"},
    )
    if resp and resp.status_code in (200, 201):
        return {"code": 200, "data": resp.json(), "message": "工作流已触发"}
    return {"code": 500, "data": None, "message": "触发失败"}


@router.get("/workflow/{workflow_id}/executions")
async def get_executions(
    workflow_id: str,
    status: Optional[str] = None,
    limit: int = 50,
    cursor: Optional[str] = None
):
    """获取工作流执行历史"""
    params: Dict[str, Any] = {"limit": limit, "workflowId": workflow_id}
    if status:
        params["status"] = status
    if cursor:
        params["cursor"] = cursor

    resp = await n8n_session.request("GET", "/executions", params=params)
    if resp and resp.status_code == 200:
        body = resp.json()
        if isinstance(body.get("data"), dict):
            results = body["data"].get("results", [])
            return {"code": 200, "data": results, "next_cursor": body.get("nextCursor")}
        return {"code": 200, "data": body.get("data", [])}
    return {"code": 500, "data": [], "message": "获取执行历史失败"}


@router.get("/executions/{execution_id}")
async def get_execution_detail(execution_id: str):
    """获取单次执行详情"""
    resp = await n8n_session.request("GET", f"/executions/{execution_id}")
    if resp and resp.status_code == 200:
        return {"code": 200, "data": resp.json()}
    return {"code": 404, "data": None, "message": "执行记录不存在"}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  服务健康聚合（前端一次获取所有后端状态）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get("/services-status")
async def services_status():
    """
    聚合所有后端服务 + n8n 的健康状态
    
    前端 Dashboard 调用一次就能看到所有服务的在线状态。
    """
    from gateway.services.gateway_proxy import check_all_services

    services = await check_all_services()
    n8n_online = await n8n_session.health_check()
    services["n8n"] = {
        "online": n8n_online,
        "url": n8n_gw_config.base_url,
    }
    return {"code": 200, "data": services}
