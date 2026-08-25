"""
Amazon FBA 库存自动监控
──────────────────────────────────────────
RPA 业务模块，实现：
  1. 导航到 Amazon Seller Central → FBA Inventory 页面
  2. 提取每个 SKU 的库存数据（可售/入库中/不可售）
  3. 与本地库存数据比对，发现差异
  4. 低库存预警 → 自动调用采购Agent API 触发补货

开发重点知识：
  - FBA（Fulfillment by Amazon）= Amazon 仓库代发货模式
  - 库存页面是动态加载的（React SPA），需要 wait_for_selector 等渲染完成
  - 表格可能有分页，逻辑和订单翻页类似
  - page.evaluate() 提取表格数据比逐行 locator 更高效

数据流向：
  Amazon FBA Inventory 页 → Playwright 抓取 → 库存数据
    → 与采购Agent inventory.json 比对
    → 低库存自动触发补货工作流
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

logger = logging.getLogger("amazon_inventory")


class AmazonInventoryMonitor:
    """
    Amazon FBA 库存监控器

    使用流程：
      1. 确保浏览器已启动且 Cookie 有效
      2. 调用 scrape_inventory() 抓取 FBA 库存
      3. 调用 compare_with_local() 与本地库存比对
      4. 低库存自动预警
    """

    def __init__(self):
        self._config = amazon_config
        self._last_inventory: List[Dict] = []
        self._last_check_time: Optional[float] = None
        # 低库存阈值（可售天数少于此值则预警）
        self._low_stock_days_threshold = 14

    @property
    def last_inventory(self) -> List[Dict]:
        return self._last_inventory

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  核心方法：抓取库存
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def scrape_inventory(self, max_pages: int = 5) -> Dict:
        """
        抓取 Amazon FBA 库存数据

        流程：
          1. 创建新页面
          2. 导航到 FBA Inventory 页面
          3. 检查 Cookie 有效性
          4. 提取库存表格数据（SKU/ASIN/商品名/可售量/入库量/不可售量）
          5. 翻页采集所有库存数据

        :param max_pages: 最多抓取几页
        :return: {"success": bool, "inventory": [...], "total": int, "alerts": [...]}
        """
        if not browser_manager.is_running:
            return {"success": False, "error": "浏览器未启动", "inventory": []}

        page = await browser_manager.new_page()
        all_items = []

        try:
            # ① 导航到库存页面
            logger.info(f"导航到库存页: {self._config.inventory_url}")
            await page.goto(self._config.inventory_url, wait_until="domcontentloaded")

            # ② 检查 Cookie
            if await self._is_login_page(page):
                logger.warning("Cookie 失效，需要重新登录")
                session_store.invalidate()
                await page.close()
                return {
                    "success": False,
                    "error": "Cookie 已过期，请重新登录 Amazon",
                    "inventory": [],
                }

            # ③ 等待库存表格加载
            try:
                await page.wait_for_selector(selectors.INVENTORY_TABLE, timeout=20000)
            except PlaywrightTimeout:
                logger.warning("库存表格未找到")
                await browser_manager.screenshot("inventory_no_table")
                await page.close()
                return {"success": True, "inventory": [], "total": 0, "alerts": []}

            # ④ 使用 JavaScript 一次性提取表格数据（比逐行 locator 更快）
            # 知识点：page.evaluate() 在浏览器环境中执行 JS，可以访问 DOM
            for page_num in range(1, max_pages + 1):
                logger.info(f"正在提取库存第 {page_num} 页...")

                items = await self._extract_inventory_from_page(page)
                all_items.extend(items)
                logger.info(f"第 {page_num} 页提取了 {len(items)} 个 SKU")

                # 翻页
                has_next = await self._go_to_next_page(page)
                if not has_next:
                    break

            # ⑤ 分析库存预警
            alerts = self._analyze_alerts(all_items)

            # ⑥ 保存结果
            self._last_inventory = all_items
            self._last_check_time = time.time()
            self._save_to_file(all_items)

            await page.close()
            return {
                "success": True,
                "inventory": all_items,
                "total": len(all_items),
                "alerts": alerts,
            }

        except PlaywrightTimeout as e:
            logger.error(f"库存页面操作超时: {e}")
            await browser_manager.screenshot("inventory_timeout")
            await page.close()
            return {"success": False, "error": f"操作超时: {e}", "inventory": []}

        except Exception as e:
            logger.error(f"抓取库存异常: {e}")
            await browser_manager.screenshot("inventory_error")
            await page.close()
            return {"success": False, "error": str(e), "inventory": []}

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  数据提取
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def _extract_inventory_from_page(self, page: Page) -> List[Dict]:
        """
        从当前页面提取库存数据

        使用 page.evaluate() 执行 JavaScript 提取，
        这比用 Playwright locator 逐行提取更高效。

        知识点：
        - evaluate() 内的代码运行在浏览器环境，可以直接用 document.querySelector
        - 返回值会自动序列化传回 Python（支持 str/int/list/dict）
        - 适合一次性提取大量结构化数据
        """
        # 用 JavaScript 在浏览器里提取表格数据
        items = await page.evaluate("""
            () => {
                const results = [];
                // 找到库存表格的所有行
                const rows = document.querySelectorAll(
                    '#myfba-table tbody tr, table.fba-inventory-table tbody tr'
                );

                rows.forEach(row => {
                    const cells = row.querySelectorAll('td');
                    if (cells.length < 3) return;  // 跳过空行

                    const item = {
                        // 提取 SKU（卖家自定义的商品编码）
                        sku: (cells[0] && cells[0].innerText || '').trim(),
                        // 提取商品名称
                        product_name: (cells[1] && cells[1].innerText || '').trim(),
                        // 提取 ASIN（Amazon 商品唯一标识）
                        asin: '',
                        // FBA 可售库存
                        available_qty: 0,
                        // 入库中（已发货但未到仓）
                        inbound_qty: 0,
                        // 不可售库存（损坏/退货等）
                        unfulfillable_qty: 0,
                    };

                    // 尝试从链接中提取 ASIN
                    const link = row.querySelector('a[href*="/dp/"]');
                    if (link) {
                        const match = link.href.match(/\\/dp\\/([A-Z0-9]{10})/);
                        if (match) item.asin = match[1];
                    }

                    // 提取数量字段（尝试多种可能的列位置）
                    const qtyTexts = [];
                    cells.forEach((cell, idx) => {
                        const text = cell.innerText.trim();
                        // 匹配数字（可能是 "123" 或 "1,234"）
                        if (/^\\d[\\d,]*$/.test(text)) {
                            qtyTexts.push(parseInt(text.replace(/,/g, '')));
                        }
                    });

                    // 按常见顺序赋值：可售、入库、不可售
                    if (qtyTexts.length >= 1) item.available_qty = qtyTexts[0];
                    if (qtyTexts.length >= 2) item.inbound_qty = qtyTexts[1];
                    if (qtyTexts.length >= 3) item.unfulfillable_qty = qtyTexts[2];

                    if (item.sku) results.push(item);
                });

                return results;
            }
        """)

        return items if isinstance(items, list) else []

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  库存预警分析
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _analyze_alerts(self, inventory: List[Dict]) -> List[Dict]:
        """
        分析库存预警

        预警规则：
          1. 可售库存 = 0 → 断货预警（严重）
          2. 可售库存 < 10 → 低库存预警（警告）
          3. 不可售库存 > 0 → 异常库存提醒

        知识点：
        - 这个分析在 Python 端做（不在浏览器里），因为需要和本地数据对比
        - 后续可以接入采购Agent的补货逻辑
        """
        alerts = []

        for item in inventory:
            qty = item.get("available_qty", 0)
            sku = item.get("sku", "unknown")
            name = item.get("product_name", "")

            # 断货预警
            if qty == 0:
                alerts.append({
                    "level": "critical",
                    "sku": sku,
                    "product_name": name,
                    "message": f"SKU {sku} 已售罄！FBA 可售库存为 0",
                    "available_qty": qty,
                })
            # 低库存预警
            elif qty < 10:
                alerts.append({
                    "level": "warning",
                    "sku": sku,
                    "product_name": name,
                    "message": f"SKU {sku} 库存偏低，仅剩 {qty} 件",
                    "available_qty": qty,
                })

            # 异常库存提醒
            unfulfillable = item.get("unfulfillable_qty", 0)
            if unfulfillable > 0:
                alerts.append({
                    "level": "info",
                    "sku": sku,
                    "product_name": name,
                    "message": f"SKU {sku} 有 {unfulfillable} 件不可售库存（可能损坏/退货）",
                    "unfulfillable_qty": unfulfillable,
                })

        # 按严重程度排序：critical > warning > info
        level_order = {"critical": 0, "warning": 1, "info": 2}
        alerts.sort(key=lambda x: level_order.get(x["level"], 99))

        if alerts:
            logger.info(f"库存预警: {len(alerts)} 条（"
                        f"严重 {sum(1 for a in alerts if a['level'] == 'critical')} / "
                        f"警告 {sum(1 for a in alerts if a['level'] == 'warning')}）")

        return alerts

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  与本地库存比对
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def compare_with_local(self, local_inventory_path: str = None) -> List[Dict]:
        """
        将 Amazon FBA 库存与本地采购Agent的库存数据比对

        比对逻辑：
          1. 读取采购Agent的 inventory.json
          2. 按 SKU 匹配，比较数量差异
          3. 返回差异列表

        知识点：
        - 采购Agent的库存数据在 agents/采购Agent/procurement_agent/data/inventory.json
        - 比对可以发现：本地有但 Amazon 没有（新货未到）、数量不一致等
        """
        if not local_inventory_path:
            # 默认路径：采购Agent的库存文件
            local_inventory_path = (
                Path(__file__).resolve().parent.parent.parent.parent
                / "agents" / "采购Agent" / "procurement_agent" / "data" / "inventory.json"
            )

        local_path = Path(local_inventory_path)
        if not local_path.exists():
            logger.warning(f"本地库存文件不存在: {local_path}")
            return []

        try:
            local_data = json.loads(local_path.read_text(encoding="utf-8"))
        except Exception as e:
            logger.error(f"读取本地库存失败: {e}")
            return []

        # 构建 Amazon 库存字典（按 SKU 索引）
        amazon_map = {
            item["sku"]: item
            for item in self._last_inventory
            if item.get("sku")
        }

        differences = []

        # 遍历本地库存，和 Amazon 比对
        for local_item in local_data:
            sku = local_item.get("sku", "")
            local_qty = local_item.get("quantity", 0)
            amazon_item = amazon_map.get(sku)

            if amazon_item is None:
                differences.append({
                    "sku": sku,
                    "type": "missing_on_amazon",
                    "local_qty": local_qty,
                    "amazon_qty": 0,
                    "message": f"SKU {sku} 在本地有 {local_qty} 件，但 Amazon 未找到",
                })
            else:
                amazon_qty = amazon_item.get("available_qty", 0)
                if local_qty != amazon_qty:
                    differences.append({
                        "sku": sku,
                        "type": "quantity_mismatch",
                        "local_qty": local_qty,
                        "amazon_qty": amazon_qty,
                        "diff": amazon_qty - local_qty,
                        "message": f"SKU {sku} 数量不一致: 本地 {local_qty} vs Amazon {amazon_qty}",
                    })

        logger.info(f"库存比对完成: 发现 {len(differences)} 处差异")
        return differences

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    #  辅助方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def _go_to_next_page(self, page: Page) -> bool:
        """翻页（逻辑和订单模块类似）"""
        try:
            disabled = await page.locator(selectors.PAGINATION_DISABLED).count()
            if disabled > 0:
                return False

            next_btn = page.locator(selectors.PAGINATION_NEXT).first
            if await next_btn.count() == 0:
                return False

            await next_btn.click()
            await page.wait_for_load_state("networkidle")
            await page.wait_for_selector(selectors.INVENTORY_TABLE, timeout=10000)
            return True
        except Exception:
            return False

    async def _is_login_page(self, page: Page) -> bool:
        """检测是否在登录页"""
        try:
            return await page.locator(selectors.LOGIN_EMAIL_INPUT).count() > 0
        except Exception:
            return False

    def _save_to_file(self, inventory: List[Dict]):
        """保存库存数据到本地 JSON"""
        if not inventory:
            return

        save_dir = Path(__file__).resolve().parent.parent.parent.parent / "data" / "rpa"
        save_dir.mkdir(parents=True, exist_ok=True)

        filename = f"inventory_{int(time.time())}.json"
        filepath = save_dir / filename

        filepath.write_text(
            json.dumps(inventory, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info(f"库存数据已保存: {filepath}（{len(inventory)} 个 SKU）")


# 全局单例
inventory_monitor = AmazonInventoryMonitor()
