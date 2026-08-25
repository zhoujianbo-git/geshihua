"""
Amazon Seller Central 订单自动抓取
──────────────────────────────────────────
RPA 核心业务模块，实现：
  1. 导航到 Amazon Seller Central 订单列表页
  2. 自动翻页提取订单数据
  3. 结构化输出（订单号/ASIN/商品名/数量/价格/状态/日期）
  4. Cookie 失效检测 → 自动标记 + 提醒重新登录

开发重点知识：
  - page.wait_for_selector() 等待元素出现，比 time.sleep() 可靠
  - page.locator(css).all() 批量提取同类元素
  - page.evaluate(js) 执行 JavaScript 获取动态渲染内容
  - Amazon 页面结构经常改版，选择器写在 rpa_config.AmazonSelectors 里统一管理
  - try/except + 截图 = RPA 最佳调试实践（出错时能看到当时页面长什么样）

数据流向：
  Amazon 订单页 → Playwright 抓取 → List[Dict] → 推送给采购Agent / 存本地 JSON
"""

import json
import time
import logging
from typing import List, Dict, Optional
from pathlib import Path
from playwright.async_api import Page, TimeoutError as PlaywrightTimeout

from rpa.core.browser_core import browser_manager
from rpa.core.session_store import session_store
from rpa.core.rpa_config import amazon_config, selectors

logger = logging.getLogger("amazon_orders")


class AmazonOrderScraper:
    """
    Amazon 订单抓取器

    使用流程：
      1. 确保浏览器已启动（browser_manager.launch）且 Cookie 有效
      2. 调用 scrape_orders() 开始抓取
      3. 返回结构化订单数据列表
    """

    def __init__(self):
        self._config = amazon_config
        # 最近一次抓取的订单数据（内存缓存）
        self._last_orders: List[Dict] = []
        self._last_scrape_time: Optional[float] = None

    @property
    def last_orders(self) -> List[Dict]:
        """获取最近一次抓取的订单数据"""
        return self._last_orders

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  核心方法：抓取订单
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def scrape_orders(self, max_pages: int = 3) -> Dict:
        """
        抓取 Amazon 订单列表

        流程：
          1. 创建新页面（Tab）
          2. 导航到订单列表页
          3. 检查是否被重定向到登录页（Cookie 失效）
          4. 循环：提取当前页订单 → 点击下一页 → 直到最后一页或达到 max_pages
          5. 关闭页面，返回数据

        :param max_pages: 最多抓取几页（防止无限翻页）
        :return: {"success": bool, "orders": [...], "total": int, "pages_scraped": int}
        """
        if not browser_manager.is_running:
            return {"success": False, "error": "浏览器未启动", "orders": []}

        page = await browser_manager.new_page()
        all_orders = []
        pages_scraped = 0

        try:
            # ① 导航到订单列表页
            logger.info(f"导航到订单页: {self._config.orders_url}")
            await page.goto(self._config.orders_url, wait_until="domcontentloaded")

            # ② 检查是否被重定向到登录页
            if await self._is_login_page(page):
                logger.warning("Cookie 已失效，被重定向到登录页")
                session_store.invalidate()
                await page.close()
                return {
                    "success": False,
                    "error": "Cookie 已过期，请重新登录 Amazon",
                    "orders": [],
                }

            # ③ 等待订单表格加载
            # wait_for_selector 会一直等直到元素出现或超时
            try:
                await page.wait_for_selector(selectors.ORDERS_TABLE, timeout=15000)
            except PlaywrightTimeout:
                # 可能当前没有任何订单（新店铺），不算错误
                logger.warning("订单表格未找到，可能没有订单数据")
                await browser_manager.screenshot("orders_no_table")
                await page.close()
                return {"success": True, "orders": [], "total": 0, "pages_scraped": 0}

            # ④ 循环翻页抓取
            for page_num in range(1, max_pages + 1):
                logger.info(f"正在抓取第 {page_num} 页...")

                # 提取当前页的订单
                orders = await self._extract_orders_from_page(page)
                all_orders.extend(orders)
                pages_scraped += 1
                logger.info(f"第 {page_num} 页提取了 {len(orders)} 条订单")

                # 尝试翻到下一页
                has_next = await self._go_to_next_page(page)
                if not has_next:
                    logger.info("已到最后一页")
                    break

            # ⑤ 保存结果
            self._last_orders = all_orders
            self._last_scrape_time = time.time()
            self._save_to_file(all_orders)

            await page.close()
            return {
                "success": True,
                "orders": all_orders,
                "total": len(all_orders),
                "pages_scraped": pages_scraped,
            }

        except PlaywrightTimeout as e:
            logger.error(f"页面操作超时: {e}")
            await browser_manager.screenshot("orders_timeout")
            await page.close()
            return {"success": False, "error": f"操作超时: {e}", "orders": []}

        except Exception as e:
            logger.error(f"抓取订单异常: {e}")
            await browser_manager.screenshot("orders_error")
            await page.close()
            return {"success": False, "error": str(e), "orders": []}

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  页面数据提取
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def _extract_orders_from_page(self, page: Page) -> List[Dict]:
        """
        从当前页面提取订单数据

        核心知识点：
        - page.locator(css_selector).all() 返回所有匹配的元素列表
        - element.inner_text() 获取元素文本内容（包含子元素）
        - element.get_attribute("href") 获取属性值
        - 使用 try/except 包裹每个字段的提取，某个字段失败不影响整条记录

        :param page: Playwright Page 对象
        :return: 订单字典列表
        """
        orders = []

        # 找到所有订单行
        rows = await page.locator(selectors.ORDER_ROW).all()

        for row in rows:
            try:
                order = {}

                # 提取订单号
                order_id_el = row.locator(selectors.ORDER_ID).first
                if await order_id_el.count() > 0:
                    order["order_id"] = (await order_id_el.inner_text()).strip()

                # 提取订单状态
                status_el = row.locator(selectors.ORDER_STATUS).first
                if await status_el.count() > 0:
                    order["status"] = (await status_el.inner_text()).strip()

                # 提取订单日期
                date_el = row.locator(selectors.ORDER_DATE).first
                if await date_el.count() > 0:
                    order["date"] = (await date_el.inner_text()).strip()

                # 提取订单金额
                total_el = row.locator(selectors.ORDER_TOTAL).first
                if await total_el.count() > 0:
                    order["total"] = (await total_el.inner_text()).strip()

                # 提取商品详情（用 JS 提取更灵活）
                # evaluate() 在浏览器里执行 JavaScript，返回结果
                order["items"] = await row.evaluate("""
                    (row) => {
                        const items = [];
                        // Amazon 订单行内通常有商品链接
                        const links = row.querySelectorAll('a[href*="/dp/"]');
                        links.forEach(link => {
                            items.push({
                                name: link.innerText.trim(),
                                url: link.href,
                                // 从 URL 提取 ASIN（Amazon 标准识别号）
                                asin: (link.href.match(/\\/dp\\/([A-Z0-9]{10})/) || [])[1] || ''
                            });
                        });
                        return items;
                    }
                """)

                # 只保留有订单号的记录
                if order.get("order_id"):
                    orders.append(order)

            except Exception as e:
                logger.debug(f"提取单条订单失败（跳过）: {e}")
                continue

        return orders

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  翻页逻辑
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def _go_to_next_page(self, page: Page) -> bool:
        """
        尝试点击"下一页"按钮

        逻辑：
          1. 找到分页区域的"下一页"按钮
          2. 如果按钮存在且可点击 → 点击 → 等待页面加载 → 返回 True
          3. 如果按钮被禁用或不存在 → 返回 False（已到最后一页）

        知识点：
        - locator.is_disabled() 检查按钮是否被禁用
        - page.wait_for_load_state("networkidle") 等待网络请求完成
        - Amazon 的分页按钮在 .a-pagination 里，最后一页时 li 会加 .a-disabled 类

        :return: 是否成功翻到下一页
        """
        try:
            # 检查"下一页"按钮是否被禁用
            disabled = await page.locator(selectors.PAGINATION_DISABLED).count()
            if disabled > 0:
                return False

            # 找到"下一页"链接
            next_btn = page.locator(selectors.PAGINATION_NEXT).first
            if await next_btn.count() == 0:
                return False

            # 点击下一页并等待加载
            await next_btn.click()
            await page.wait_for_load_state("networkidle")

            # 等待新页面的订单表格加载
            await page.wait_for_selector(selectors.ORDERS_TABLE, timeout=10000)
            return True

        except PlaywrightTimeout:
            logger.debug("翻页超时，可能已到最后一页")
            return False
        except Exception as e:
            logger.debug(f"翻页失败: {e}")
            return False

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  辅助方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def _is_login_page(self, page: Page) -> bool:
        """
        检测当前页面是否是 Amazon 登录页

        原理：登录页有 #ap_email 输入框，正常业务页没有
        """
        try:
            email_input = page.locator(selectors.LOGIN_EMAIL_INPUT)
            return await email_input.count() > 0
        except Exception:
            return False

    def _save_to_file(self, orders: List[Dict]):
        """
        将抓取的订单保存到本地 JSON 文件（简单持久化）

        文件路径：data/rpa/orders_<timestamp>.json
        后续可改为直接写入数据库或调用采购Agent API
        """
        if not orders:
            return

        save_dir = Path(__file__).resolve().parent.parent.parent.parent / "data" / "rpa"
        save_dir.mkdir(parents=True, exist_ok=True)

        filename = f"orders_{int(time.time())}.json"
        filepath = save_dir / filename

        filepath.write_text(
            json.dumps(orders, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info(f"订单数据已保存: {filepath}（{len(orders)} 条）")


# 全局单例
order_scraper = AmazonOrderScraper()
