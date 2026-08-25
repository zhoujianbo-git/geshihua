"""
n8n 会话管理器 — Cookie 自动获取 + 续期
──────────────────────────────────────────
解决的核心问题：
  n8n 使用内部 /rest/ API + Cookie 认证，
  之前由 vite proxy 在前端层捕获 Cookie，
  现在由网关层统一管理，前端无需关心 n8n 认证细节。

工作流程：
  1. 网关启动时延迟登录 n8n（POST /rest/login → 获取 session cookie）
  2. 后续所有 n8n 请求自动携带 cookie
  3. 收到 401/302 时自动重新登录并重试
  4. 提供健康检查接口给前端判断 n8n 状态
"""

import json
from pathlib import Path

import httpx
import logging
from typing import Optional, Dict
from gateway.core.gateway_config import n8n_gw_config

logger = logging.getLogger("n8n_session")


class N8nSession:
    """
    n8n 会话管理器（单例）
    
    职责：
    - 管理 n8n session cookie 的生命周期
    - 提供带自动认证的 HTTP 请求方法
    - 健康检查（供前端判断 n8n 在线状态）
    """

    def __init__(self):
        self._config = n8n_gw_config
        # /rest/ API 专用客户端（带 base_url，自动拼接路径）
        self._client: Optional[httpx.AsyncClient] = None
        # 通用客户端（用于健康检查、iframe 代理等非 /rest/ 路径）
        self._raw_client: Optional[httpx.AsyncClient] = None
        self._logged_in = False
        self._cookies: Dict[str, str] = {}

    async def _ensure_client(self) -> httpx.AsyncClient:
        """延迟初始化 HTTP 客户端 + 自动登录"""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self._config.rest_url,
                timeout=30.0,
                follow_redirects=True,
                trust_env=False,
            )
            self._logged_in = False

        if not self._logged_in:
            await self._login()

        return self._client

    async def _login(self):
        """POST /rest/login 获取 session cookie"""
        if self._client is None:
            return
        try:
            resp = await self._client.post("/login", json={
                "email": self._config.EMAIL,
                "password": self._config.PASSWORD,
            })
            if resp.status_code == 200:
                for name, value in resp.cookies.items():
                    self._cookies[name] = value
                self._logged_in = True
                logger.info(f"n8n 登录成功，cookie: {list(self._cookies.keys())}")
            else:
                logger.warning(f"n8n 登录失败: HTTP {resp.status_code}")
        except Exception as e:
            logger.warning(f"n8n 登录异常: {e}")

    async def request(self, method: str, path: str, **kwargs) -> Optional[httpx.Response]:
        """
        发送带自动认证的请求
        
        流程：注入 cookie → 发送请求 → 如果 401 则重新登录重试
        """
        client = await self._ensure_client()
        try:
            # 注入 cookie
            if self._cookies:
                existing = kwargs.get("cookies", {})
                existing.update(self._cookies)
                kwargs["cookies"] = existing

            resp = await client.request(method, path, **kwargs)

            # session 过期 → 重新登录 + 重试一次
            if resp.status_code in (401, 302):
                logger.info("n8n session 过期，重新登录...")
                self._logged_in = False
                await self._login()
                if self._cookies:
                    kwargs["cookies"] = dict(self._cookies)
                resp = await client.request(method, path, **kwargs)

            return resp
        except httpx.ConnectError:
            logger.warning("n8n 服务不可达")
            return None

    def _ensure_raw_client(self) -> httpx.AsyncClient:
        """获取通用客户端（复用连接池）"""
        if self._raw_client is None or self._raw_client.is_closed:
            self._raw_client = httpx.AsyncClient(
                base_url=self._config.base_url,
                timeout=60.0,
                follow_redirects=True,
                trust_env=False,
            )
        return self._raw_client

    async def health_check(self) -> bool:
        """检测 n8n 是否在线。

        不同 n8n 版本/启动模式对 /healthz 的支持不完全一致。
        前端只需要判断工作流引擎是否可访问，因此先检查 /healthz，
        如果该接口不存在，再回退检查首页是否能正常响应。
        """
        try:
            client = self._ensure_raw_client()
            resp = await client.get("/healthz", timeout=5.0)
            if resp.status_code in (200, 204):
                return True

            fallback = await client.get("/", timeout=5.0)
            return fallback.status_code < 500
        except Exception as e:
            logger.warning(f"n8n 健康检查失败: {e}")
            return False

    async def proxy_raw(self, method: str, path: str, **kwargs) -> Optional[httpx.Response]:
        """
        透传请求到 n8n（不经过 /rest/ 前缀）
        
        用于代理 n8n 的 Webhook、静态资源等非 /rest/ 路径。
        仍然自动注入 cookie 以维持认证。
        复用 _raw_client 连接池。
        """
        try:
            client = self._ensure_raw_client()
            if self._cookies:
                existing = kwargs.get("cookies", {})
                existing.update(self._cookies)
                kwargs["cookies"] = existing
            resp = await client.request(method, path, **kwargs)
            return resp
        except httpx.ConnectError:
            logger.warning(f"n8n 不可达: {method} {path}")
            return None

    async def get_workflow_id(self) -> str:
        """获取第一个工作流 ID（用于前端 iframe 跳转）。

        如果 n8n 使用了新的 N8N_USER_FOLDER，库里可能暂时没有工作流。
        这里自动导入项目内置的采购补货工作流，避免前端打开空白画布。
        """
        try:
            resp = await self.request("GET", "/workflows", params={"limit": 1})
            if resp and resp.status_code == 200:
                data = resp.json().get("data", [])
                if data:
                    return data[0].get("id", "")

            root_dir = Path(__file__).resolve().parents[4]
            template_path = root_dir / "n8n-workflows" / "采购补货工作流.json"
            if template_path.exists():
                workflow_json = json.loads(template_path.read_text(encoding="utf-8"))
                import_resp = await self.request("POST", "/workflows", json=workflow_json)
                if import_resp and import_resp.status_code in (200, 201):
                    result = import_resp.json()
                    logger.info(f"自动导入默认 n8n 工作流: {result.get('name')} / {result.get('id')}")
                    return result.get("id", "")
        except Exception:
            logger.exception("获取或自动导入 n8n 工作流失败")
        return ""

    async def close(self):
        """关闭所有连接池"""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
        if self._raw_client and not self._raw_client.is_closed:
            await self._raw_client.aclose()


# 全局单例
n8n_session = N8nSession()
