"""
RPA 配置管理
──────────────────────────────────────────
集中管理 RPA 相关的所有配置项：
  - 运营Agent 端口
  - Amazon Seller Central 账号信息
  - Playwright 浏览器参数
  - 定时任务调度间隔

设计思路：
  - 敏感信息（密码）从 .env 读取，不硬编码
  - 浏览器参数集中配置，方便调试切换有头/无头
  - Amazon 页面选择器写成可配置项（Amazon 前端经常改版）
"""

import os
from pathlib import Path
from dotenv import load_dotenv

_project_root = Path(__file__).resolve().parent.parent.parent.parent
load_dotenv(_project_root / ".env", override=True)


class RpaConfig:
    """运营Agent 服务配置"""
    PORT: int = int(os.getenv("RPA_PORT", 9010))
    HOST: str = "0.0.0.0"


class AmazonConfig:
    """Amazon Seller Central 账号与目标配置"""
    EMAIL: str = os.getenv("AMAZON_SELLER_EMAIL", "")
    PASSWORD: str = os.getenv("AMAZON_SELLER_PASSWORD", "")
    MARKETPLACE: str = os.getenv("AMAZON_MARKETPLACE", "amazon.com")

    @property
    def seller_central_url(self) -> str:
        return f"https://sellercentral.{self.MARKETPLACE}"

    @property
    def orders_url(self) -> str:
        return f"{self.seller_central_url}/orders-v3/list"

    @property
    def inventory_url(self) -> str:
        return f"{self.seller_central_url}/hzo/fba/inventory"


class BrowserConfig:
    """Playwright 浏览器配置"""
    HEADLESS: bool = os.getenv("RPA_HEADLESS", "true").lower() == "true"
    VIEWPORT_WIDTH: int = 1920
    VIEWPORT_HEIGHT: int = 1080
    LOCALE: str = "zh-CN"
    TIMEZONE: str = "Asia/Shanghai"
    USER_AGENT: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    )
    # 页面加载超时（毫秒）
    NAVIGATION_TIMEOUT: int = 30000
    # 元素等待超时（毫秒）
    SELECTOR_TIMEOUT: int = 15000
    # 截图保存目录
    SCREENSHOT_DIR: Path = _project_root / "data" / "rpa" / "screenshots"


class SessionConfig:
    """Cookie 会话持久化配置"""
    SESSION_FILE: Path = _project_root / os.getenv(
        "RPA_SESSION_PATH", "./data/rpa/amazon_session.json"
    )
    # Cookie 最大有效期（秒），超过则标记为过期
    MAX_AGE_SECONDS: int = 30 * 24 * 3600  # 30 天


class ScheduleConfig:
    """定时任务调度配置"""
    # 订单同步间隔（分钟）
    ORDERS_SYNC_INTERVAL: int = int(os.getenv("RPA_ORDERS_INTERVAL", 60))
    # 库存监控间隔（分钟）
    INVENTORY_SYNC_INTERVAL: int = int(os.getenv("RPA_INVENTORY_INTERVAL", 30))


# Amazon 页面选择器（Amazon 前端改版时只需改这里）
class AmazonSelectors:
    """
    Amazon Seller Central 页面元素选择器

    重要知识点：
    - Amazon 页面结构经常改版，选择器集中管理方便统一更新
    - 使用 CSS 选择器语法（Playwright 默认支持）
    - 多备选选择器用逗号分隔，按优先级尝试
    """
    # 订单页面
    ORDERS_TABLE = "#myo-table, table.a-normal"
    ORDER_ROW = "tr.order, tr.a-align-center"
    ORDER_ID = "td.order-id, .order-id-cell"
    ORDER_STATUS = ".order-status, td.order-status"
    ORDER_DATE = ".order-date, td.order-date"
    ORDER_TOTAL = ".order-total, td.a-text-right"
    PAGINATION_NEXT = "li.a-last a, .a-pagination .a-last a"
    PAGINATION_DISABLED = "li.a-disabled.a-last, .a-last.a-disabled"

    # 库存页面
    INVENTORY_TABLE = "#myfba-table, table.fba-inventory-table"
    INVENTORY_ROW = "tr.fba-row, tr.inventory-row"
    INVENTORY_SKU = "td.sku-cell, .merchant-sku"
    INVENTORY_QTY = "td.available-qty, .afn-quantity"
    INVENTORY_INBOUND = "td.inbound-qty, .afn-inbound"

    # 通用
    LOGIN_EMAIL_INPUT = "#ap_email"
    LOGIN_PASSWORD_INPUT = "#ap_password"
    LOGIN_SUBMIT = "#signInSubmit"
    CAPTCHA_INPUT = "#auth-captcha-guess"


# 全局单例
rpa_config = RpaConfig()
amazon_config = AmazonConfig()
browser_config = BrowserConfig()
session_config = SessionConfig()
schedule_config = ScheduleConfig()
selectors = AmazonSelectors()
