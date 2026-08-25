"""
Playwright 浏览器管理核心
──────────────────────────────────────────
RPA 的底层基础设施，管理 Chromium 浏览器的完整生命周期：

核心能力：
  1. 启动/关闭 Playwright 浏览器（异步，不阻塞 FastAPI）
  2. 创建 BrowserContext（共享 Cookie/Storage 的会话容器）
  3. 集成 playwright-stealth 反检测（绕过 bot 识别）
  4. 提供 new_page() / screenshot() 等便捷方法

设计思路：
  - BrowserManager 是单例，整个应用只启动一个浏览器进程
  - BrowserContext 复用：所有 RPA 任务共享同一个上下文（Cookie 互通）
  - 延迟初始化：首次调用时才启动浏览器，节省启动时间
  - 有头模式用于调试（能看到浏览器操作过程），无头模式用于生产
"""

import logging
from pathlib import Path
from typing import Optional
from playwright.async_api import async_playwright, Browser, BrowserContext, Page, Playwright
from rpa.core.rpa_config import browser_config

logger = logging.getLogger("browser_core")


class BrowserManager:
    """
    Playwright 浏览器管理器（单例）

    职责：
    - 管理 Playwright 实例 + Chromium 浏览器进程
    - 创建带 stealth 反检测的 BrowserContext
    - 提供页面创建、截图、导航等基础操作
    """

    def __init__(self):
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._is_launched = False

    @property
    def is_running(self) -> bool:
        """浏览器是否在运行"""
        return self._is_launched and self._browser is not None and self._browser.is_connected()

    async def launch(self, headless: Optional[bool] = None, storage_state: Optional[str] = None):
        """
        启动浏览器

        流程：
          1. 启动 Playwright 运行时
          2. 启动 Chromium 浏览器进程
          3. 创建 BrowserContext（注入 stealth 脚本 + Cookie）
          4. 标记为已启动

        :param headless: 是否无头模式（None 则用配置文件默认值）
        :param storage_state: Cookie 持久化文件路径（传入则自动加载）
        """
        if self.is_running:
            logger.info("浏览器已在运行中，跳过重复启动")
            return

        use_headless = headless if headless is not None else browser_config.HEADLESS

        logger.info(f"启动 Playwright 浏览器（headless={use_headless}）")

        # ① 启动 Playwright
        self._playwright = await async_playwright().start()

        # ② 启动 Chromium
        self._browser = await self._playwright.chromium.launch(
            headless=use_headless,
            args=[
                "--disable-blink-features=AutomationControlled",  # 禁用自动化标识
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ]
        )

        # ③ 创建 BrowserContext
        context_opts = {
            "viewport": {
                "width": browser_config.VIEWPORT_WIDTH,
                "height": browser_config.VIEWPORT_HEIGHT,
            },
            "locale": browser_config.LOCALE,
            "timezone_id": browser_config.TIMEZONE,
            "user_agent": browser_config.USER_AGENT,
            # 注入 stealth JS（隐藏 webdriver 指纹）
            "java_script_enabled": True,
        }
        if storage_state and Path(storage_state).exists():
            context_opts["storage_state"] = storage_state
            logger.info(f"加载已保存的会话: {storage_state}")

        self._context = await self._browser.new_context(**context_opts)

        # ④ 注入反检测脚本（在每个页面加载前执行）
        await self._context.add_init_script("""
            // 隐藏 navigator.webdriver 标志
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            // 伪装 plugins（真实 Chrome 有 5 个默认插件）
            Object.defineProperty(navigator, 'plugins', {
                get: () => [1, 2, 3, 4, 5]
            });
            // 伪装 languages
            Object.defineProperty(navigator, 'languages', {
                get: () => ['zh-CN', 'zh', 'en-US', 'en']
            });
        """)

        # ⑤ 设置默认超时
        self._context.set_default_navigation_timeout(browser_config.NAVIGATION_TIMEOUT)
        self._context.set_default_timeout(browser_config.SELECTOR_TIMEOUT)

        self._is_launched = True
        logger.info("浏览器启动成功")

    async def new_page(self) -> Page:
        """
        创建新页面（Tab）

        所有 RPA 任务都通过此方法获取 Page 对象，
        用完记得调 page.close() 释放资源。
        """
        if not self.is_running:
            raise RuntimeError("浏览器未启动，请先调用 launch()")
        return await self._context.new_page()

    async def screenshot(self, name: str = "debug") -> Path:
        """
        全页面截图（调试/审计用）

        :param name: 截图文件名前缀
        :return: 截图文件路径
        """
        if not self.is_running:
            raise RuntimeError("浏览器未运行")

        screenshot_dir = browser_config.SCREENSHOT_DIR
        screenshot_dir.mkdir(parents=True, exist_ok=True)

        import time
        timestamp = int(time.time())
        filepath = screenshot_dir / f"{name}_{timestamp}.png"

        page = await self._context.new_page()
        await page.screenshot(path=str(filepath), full_page=True)
        await page.close()

        logger.info(f"截图已保存: {filepath}")
        return filepath

    async def save_storage_state(self, filepath: str):
        """
        保存当前会话状态（Cookie + localStorage）到 JSON 文件

        在用户手动登录 Amazon 后调用，保存 Cookie 供后续复用。
        """
        if not self.is_running:
            raise RuntimeError("浏览器未运行")

        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
        state = await self._context.storage_state(path=filepath)
        logger.info(f"会话状态已保存: {filepath}（{len(state.get('cookies', []))} 个 Cookie）")

    async def close(self):
        """关闭浏览器及 Playwright 运行时"""
        if self._context:
            await self._context.close()
            self._context = None
        if self._browser:
            await self._browser.close()
            self._browser = None
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None
        self._is_launched = False
        logger.info("浏览器已关闭")


# 全局单例
browser_manager = BrowserManager()
