from __future__ import annotations
import os
import time
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, Page

_EXPIRED_KEYWORDS = ["扫码登录", "请登录", "请完成验证", "滑动验证", "登录后查看"]


def is_login_expired(page_text: str) -> bool:
    return any(k in page_text for k in _EXPIRED_KEYWORDS)


def url_matches_pattern(url: str, pattern: str) -> bool:
    return bool(pattern) and pattern in url


class BrowserSession:
    """Playwright 持久化 context 封装。每平台独立 profile 子目录。"""

    def __init__(self, config: dict):
        self.config = config
        self._pw = None
        self._ctx = None

    def _profile_dir(self, platform: str) -> str:
        base = self.config.get("profile_dir", "profiles")
        p = os.path.join(base, platform)
        Path(p).mkdir(parents=True, exist_ok=True)
        return p

    def start(self, platform: str):
        self._pw = sync_playwright().start()
        self._ctx = self._pw.chromium.launch_persistent_context(
            user_data_dir=self._profile_dir(platform),
            headless=False,
            locale="zh-CN",
            viewport={"width": 1366, "height": 800},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            args=["--disable-blink-features=AutomationControlled"],
        )
        # 隐藏 navigator.webdriver 标志
        self._ctx.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined})")
        return self

    def new_page(self) -> Page:
        if self._ctx is None:
            raise RuntimeError("BrowserSession 未 start")
        return self._ctx.new_page()

    def login(self, platform_cfg: dict, timeout_ms: int = 300000):
        """打开站点，等待用户登录完成。
        若配置了 logged_out_selector：该元素存在=未登录，登录后被替换/消失 → 轮询其消失。
        否则回退到旧 URL 跳转判定。"""
        page = self.new_page()
        page.goto(platform_cfg["login_url"], wait_until="domcontentloaded")
        sel = platform_cfg.get("logged_out_selector")
        if sel:
            expected_host = urlparse(platform_cfg["login_url"]).hostname
            if page.locator(sel).count() > 0:
                print(f"请在浏览器中登录（扫码/手机号），登录成功后自动继续，最多等 {timeout_ms//1000}s...",
                      flush=True)
                end = time.time() + timeout_ms / 1000
                while time.time() < end:
                    try:
                        if urlparse(page.url).hostname == expected_host \
                                and page.locator(sel).count() == 0:
                            break
                    except Exception:
                        break
                    page.wait_for_timeout(2500)
                page.wait_for_timeout(2000)  # 让 cookie 落地
        else:
            origin = platform_cfg["login_url"]
            page.wait_for_url(lambda url: url != origin and "login" not in url, timeout=timeout_ms)

    def stop(self):
        if self._ctx:
            self._ctx.close()
        if self._pw:
            self._pw.stop()
