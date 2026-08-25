"""
网关配置 — 服务注册表 + 路由映射
──────────────────────────────────────────
网关层的核心配置：
  1. 网关自身端口 / 鉴权密钥
  2. 后端各 Agent 的地址注册表
  3. n8n 引擎的连接信息
  4. 路由前缀 → 后端服务的映射关系

设计思路：
  - 所有后端服务地址集中管理，前端只认识网关一个入口
  - 路由表用前缀匹配，网关根据请求路径自动转发到对应后端
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# 加载项目根目录 .env
_project_root = Path(__file__).resolve().parent.parent.parent.parent
load_dotenv(_project_root / ".env", override=True)


class GatewayConfig:
    """网关自身配置"""
    PORT: int = int(os.getenv("GATEWAY_PORT", 9004))
    HOST: str = os.getenv("GATEWAY_HOST", "0.0.0.0")
    SECRET: str = os.getenv("GATEWAY_SECRET", "GW-2026-cross-border-secret")


class ServiceRegistry:
    """
    后端服务注册表
    
    每个 Agent 是一个独立 FastAPI 进程，网关根据路由前缀转发请求。
    key = 服务名称（日志用）
    value = 服务基地址
    """
    SERVICES = {
        "knowledge":    "http://127.0.0.1:9000",
        "procurement":  "http://127.0.0.1:9002",
        "finance":      "http://127.0.0.1:9003",
    }

    # 路由前缀 → 服务名称的映射（按前缀长度降序，优先匹配更精确的路径）
    ROUTE_MAP = [
        ("/api/v1/knowledge",      "knowledge"),
        ("/api/v1/custom-trade",   "procurement"),   # 非标定制项目走采购Agent
        ("/api/v1/procurement",    "procurement"),
        ("/api/v1/n8n",            "procurement"),    # n8n webhook 回调走采购Agent
        ("/api/v1/finance",        "finance"),
    ]

    @classmethod
    def resolve(cls, path: str) -> tuple:
        """
        根据请求路径匹配后端服务
        
        Returns:
            (service_name, base_url) 或 (None, None) 表示无匹配
        """
        for prefix, service_name in cls.ROUTE_MAP:
            if path.startswith(prefix):
                return service_name, cls.SERVICES.get(service_name)
        return None, None


class N8nGatewayConfig:
    """
    n8n 引擎连接配置（网关统一管理 Cookie 会话）
    
    之前：前端 vite proxy 直接代理 n8n 登录 + Cookie 注入
    现在：网关层统一管理 n8n 会话，前端通过网关 API 操作 n8n
    """
    HOST: str = os.getenv("N8N_HOST", "127.0.0.1")
    PORT: int = int(os.getenv("N8N_PORT", 5678))
    EMAIL: str = os.getenv("N8N_EMAIL", "admin@company.com")
    PASSWORD: str = os.getenv("N8N_PASSWORD", "Admin123!")

    @property
    def base_url(self) -> str:
        return f"http://{self.HOST}:{self.PORT}"

    @property
    def rest_url(self) -> str:
        return f"{self.base_url}/rest"


# 全局单例
gateway_config = GatewayConfig()
service_registry = ServiceRegistry()
n8n_gw_config = N8nGatewayConfig()
