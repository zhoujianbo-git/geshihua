"""
n8n REST API 客户端
封装与 n8n 工作流引擎的所有 HTTP 交互

使用 n8n 内部 /rest/ API + 登录 cookie 认证，
不依赖 n8n 公共 API（需要 N8N_PUBLIC_API_ENABLED=true 才能开启）。
"""

import sys
from pathlib import Path

# 项目根目录加入 sys.path，确保 config 模块可导入
_project_root = str(Path(__file__).resolve().parent.parent.parent.parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

import httpx
import logging
import os
from typing import Optional, Dict, Any
from config.config import n8n_config

logger = logging.getLogger("n8n_client")

# n8n 登录凭据（从环境变量获取，默认使用初始设置的管理员账号）
_N8N_EMAIL = os.getenv("N8N_EMAIL", "admin@company.com")
_N8N_PASSWORD = os.getenv("N8N_PASSWORD", "Admin123!")


class N8nClient:
    """
    n8n 工作流引擎客户端（内部 REST API + Cookie 认证）
    
    职责：
    - 查询/管理 n8n 中的工作流定义
    - 触发工作流执行
    - 查询执行历史和日志
    - 激活/停用工作流
    """

    def __init__(self):
        self.base_url = n8n_config.base_url  # e.g. http://localhost:5678
        self._rest_base = f"{self.base_url}/rest"
        self._client: Optional[httpx.AsyncClient] = None
        self._logged_in = False
        self._cookies: Dict[str, str] = {}  # 保存登录 cookie

    async def _get_client(self) -> httpx.AsyncClient:
        """延迟初始化 HTTP 客户端，自动登录获取 cookie"""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self._rest_base,
                timeout=30.0,
                follow_redirects=True,
                trust_env=False,
            )
            self._logged_in = False

        if not self._logged_in:
            await self._login()

        return self._client

    async def _login(self):
        """通过 /rest/login 获取 session cookie"""
        if self._client is None:
            return
        try:
            resp = await self._client.post("/login", json={
                "email": _N8N_EMAIL,
                "password": _N8N_PASSWORD,
            })
            if resp.status_code == 200:
                # 从响应中提取 cookie
                for name, value in resp.cookies.items():
                    self._cookies[name] = value
                self._logged_in = True
                logger.info(f"n8n 登录成功，cookie: {list(self._cookies.keys())}")
            else:
                logger.warning(f"n8n 登录失败: {resp.status_code}")
        except Exception as e:
            logger.warning(f"n8n 登录异常: {e}")

    async def _request(self, method: str, path: str, **kwargs) -> Optional[httpx.Response]:
        """
        发送请求，如果收到 401/302 则重新登录后重试一次
        """
        client = await self._get_client()
        try:
            # 手动注入 cookie
            if self._cookies:
                existing = kwargs.get("cookies", {})
                existing.update(self._cookies)
                kwargs["cookies"] = existing
            resp = await client.request(method, path, **kwargs)
            # session 过期，重新登录
            if resp.status_code in (401, 302):
                self._logged_in = False
                await self._login()
                if self._cookies:
                    kwargs["cookies"] = dict(self._cookies)
                resp = await client.request(method, path, **kwargs)
            return resp
        except httpx.ConnectError:
            logger.warning("n8n 服务不可达")
            return None

    async def close(self):
        """关闭 HTTP 连接池"""
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    # ── 工作流管理 ────────────────────────────────────

    async def list_workflows(
        self,
        active: Optional[bool] = None,
        limit: int = 50,
        cursor: Optional[str] = None
    ) -> Dict[str, Any]:
        """获取 n8n 中所有工作流列表"""
        params: Dict[str, Any] = {"limit": limit}
        if active is not None:
            params["active"] = str(active).lower()

        resp = await self._request("GET", "/workflows", params=params)
        if resp is None:
            return {"data": [], "nextCursor": None}
        if resp.status_code == 200:
            return resp.json()
        logger.error(f"n8n 获取工作流列表失败: {resp.status_code}")
        return {"data": [], "nextCursor": None}

    async def get_workflow(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        """获取单个工作流详情"""
        resp = await self._request("GET", f"/workflows/{workflow_id}")
        if resp and resp.status_code == 200:
            return resp.json()
        if resp and resp.status_code == 404:
            logger.warning(f"n8n 工作流 {workflow_id} 不存在")
        return None

    async def activate_workflow(self, workflow_id: str) -> bool:
        """激活工作流"""
        resp = await self._request("POST", f"/workflows/{workflow_id}/activate")
        if resp and resp.status_code == 200:
            logger.info(f"n8n 工作流 {workflow_id} 已激活")
            return True
        return False

    async def deactivate_workflow(self, workflow_id: str) -> bool:
        """停用工作流"""
        resp = await self._request("POST", f"/workflows/{workflow_id}/deactivate")
        if resp and resp.status_code == 200:
            logger.info(f"n8n 工作流 {workflow_id} 已停用")
            return True
        return False

    # ── 执行历史 ──────────────────────────────────────

    async def get_executions(
        self,
        workflow_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50,
        cursor: Optional[str] = None
    ) -> Dict[str, Any]:
        """获取工作流执行历史"""
        params: Dict[str, Any] = {"limit": limit}
        if workflow_id:
            params["workflowId"] = workflow_id
        if status:
            params["status"] = status
        if cursor:
            params["cursor"] = cursor

        resp = await self._request("GET", "/executions", params=params)
        if resp is None:
            return {"data": [], "nextCursor": None}
        if resp.status_code == 200:
            body = resp.json()
            # n8n 内部 API 返回 { data: { results: [...], count: N } }
            # 统一转换为 { data: [...], nextCursor: ... }
            if isinstance(body.get("data"), dict):
                results = body["data"].get("results", [])
                return {"data": results, "nextCursor": body.get("nextCursor")}
            return body
        logger.error(f"n8n 获取执行历史失败: {resp.status_code}")
        return {"data": [], "nextCursor": None}

    async def get_execution(self, execution_id: str) -> Optional[Dict[str, Any]]:
        """获取单次执行的详细结果"""
        resp = await self._request("GET", f"/executions/{execution_id}")
        if resp and resp.status_code == 200:
            return resp.json()
        return None

    # ── 工作流触发 ────────────────────────────────────

    async def trigger_workflow_webhook(
        self,
        webhook_path: str,
        payload: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """通过 Webhook 手动触发工作流"""
        url = f"{self.base_url}/webhook/{webhook_path}"
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(url, json=payload)
                resp.raise_for_status()
                return resp.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"n8n Webhook 触发失败: {e.response.status_code} - {e.response.text}")
            return None
        except httpx.ConnectError:
            logger.warning("n8n 服务不可达，无法触发工作流")
            return None

    # ── 健康检查 ──────────────────────────────────────

    async def health_check(self) -> bool:
        """检查 n8n 服务是否在线"""
        try:
            async with httpx.AsyncClient(timeout=5.0, trust_env=False) as client:
                resp = await client.get(f"{self.base_url}/healthz")
                return resp.status_code == 200
        except Exception:
            return False

    # ── 导入工作流 ────────────────────────────────────

    async def import_workflow(self, workflow_json: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """导入预置的工作流定义"""
        resp = await self._request("POST", "/workflows", json=workflow_json)
        if resp and resp.status_code in (200, 201):
            result = resp.json()
            logger.info(f"n8n 工作流导入成功: id={result.get('id')}, name={result.get('name')}")
            return result
        return None


# 全局单例，供路由层直接调用
n8n_client = N8nClient()
