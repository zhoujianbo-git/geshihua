# RPA 数据运营 — 开发指引文档

## 一、业务定位

跨境电商美妆项目的运营 Agent，通过 RPA（机器人流程自动化）技术实现 Amazon Seller Central 的自动化数据采集，替代人工每天登录后台手动查看/导出的低效操作。

**核心价值：** 采集到的数据自动回流到项目现有系统，形成数据闭环。

```
Amazon Seller Central
        ↓ RPA 自动采集（Playwright）
    运营Agent (9010)
        ↓ API 推送
    采购Agent → n8n工作流 → 自动补货
    知识Agent → 向量化存储 → RAG 智能问答
```

## 二、技术选型：Playwright

| 对比项 | Playwright | Selenium | RPA Framework |
|--------|-----------|----------|---------------|
| 语言 | Python 原生 | Python 绑定 | Python 包装 |
| 速度 | 快（CDP协议） | 慢（WebDriver） | 中等 |
| 无头模式 | ✅ 完美支持 | ✅ 支持 | ❌ 不支持 |
| Cookie持久化 | ✅ 内置 | 手动实现 | 不支持 |
| 反检测 | ✅ 有 stealth 插件 | 容易被检测 | 桌面RPA不涉及 |
| 异步支持 | ✅ async/await | ❌ 同步 | ❌ 同步 |

**选择理由：** 项目是 FastAPI 异步框架，Playwright 的 async API 完美适配，且 Chromium 无头模式可在服务器上运行。

**安装：**
```bash
pip install playwright playwright-stealth
playwright install chromium
```

## 三、模块架构

```
运营Agent/
├── rpa/
│   ├── core/
│   │   ├── rpa_config.py         ← Phase1: RPA 配置
│   │   ├── browser_core.py       ← Phase1: 浏览器管理核心
│   │   └── session_store.py      ← Phase1: Cookie 持久化
│   ├── tasks/
│   │   ├── amazon_orders.py      ← Phase2: 订单自动抓取
│   │   └── amazon_inventory.py   ← Phase2: 库存自动监控
│   └── routers/
│       └── rpa_router.py         ← Phase3: FastAPI 路由
├── app.py                        ← Phase3: FastAPI 入口
└── main.py                       ← Phase3: 启动脚本
```

---

## 四、开发顺序 + 各模块开发指引

### Phase 1：基础设施层（先写这 3 个，后面的都依赖它们）

---

#### 1.1 `rpa_config.py` — 配置管理

**做什么：** 集中管理所有 RPA 相关配置，从 `.env` 读取敏感信息。

**需要定义的类：**

| 类名 | 职责 | 关键配置项 |
|------|------|-----------|
| `RpaConfig` | 服务自身配置 | PORT=9010, HOST="0.0.0.0" |
| `AmazonConfig` | Amazon 账号与目标URL | EMAIL, PASSWORD, MARKETPLACE；用 `@property` 拼出 `seller_central_url`、`orders_url`、`inventory_url` |
| `BrowserConfig` | Playwright 浏览器参数 | HEADLESS, VIEWPORT 1920×1080, USER_AGENT, 超时时间, 截图目录 |
| `SessionConfig` | Cookie 持久化配置 | SESSION_FILE 路径, MAX_AGE_SECONDS=30天 |
| `ScheduleConfig` | 定时任务间隔 | ORDERS_SYNC_INTERVAL, INVENTORY_SYNC_INTERVAL |
| `AmazonSelectors` | Amazon 页面 CSS 选择器 | 订单表格/行/翻页按钮、库存表格/行、登录表单元素 |

**开发逻辑：**
1. 导入 `os`, `pathlib.Path`, `dotenv.load_dotenv`
2. 用 `Path(__file__).resolve().parent.parent.parent.parent` 找到项目根目录
3. `load_dotenv(项目根 / ".env")` 加载环境变量
4. 每个类里用 `os.getenv("KEY", "默认值")` 读取配置
5. `AmazonSelectors` 里的选择器写成类属性（Amazon 前端改版时只改这个类）
6. 文件末尾创建全局单例：`rpa_config = RpaConfig()` 等

**重点知识：**
- `.env` 里加：`RPA_PORT=9010`, `AMAZON_SELLER_EMAIL=`, `AMAZON_SELLER_PASSWORD=`, `AMAZON_MARKETPLACE=amazon.com`, `RPA_HEADLESS=true`, `RPA_SESSION_PATH=./data/rpa/amazon_session.json`
- CSS 选择器参考：订单表格 `#myo-table`，订单行 `tr.order`，翻页 `li.a-last a`，登录邮箱输入 `#ap_email`
- 选择器要多写备选（用逗号分隔），因为 Amazon 经常改版

---

#### 1.2 `browser_core.py` — Playwright 浏览器管理核心

**做什么：** 管理 Chromium 浏览器的完整生命周期，所有 RPA 任务共用一个浏览器实例。

**需要定义的类：**

`BrowserManager`（单例），包含以下方法：

| 方法 | 做什么 | 关键知识点 |
|------|--------|-----------|
| `launch(headless, storage_state)` | 启动浏览器 | 4步：async_playwright().start() → chromium.launch() → new_context() → add_init_script() |
| `new_page()` | 创建新 Tab | `self._context.new_page()` |
| `screenshot(name)` | 全页截图 | `page.screenshot(path=, full_page=True)` |
| `save_storage_state(filepath)` | 保存 Cookie | `context.storage_state(path=filepath)` |
| `close()` | 关闭浏览器 | 依次 close context → browser → stop playwright |

**launch() 方法的详细流程：**
1. 检查是否已运行（`is_running` 属性），是则跳过
2. `await async_playwright().start()` 启动 Playwright
3. `await playwright.chromium.launch(headless=, args=[...])` 启动 Chromium
   - args 加 `--disable-blink-features=AutomationControlled` 禁用自动化标识
   - args 加 `--no-sandbox` 和 `--disable-dev-shm-usage`
4. `await browser.new_context(viewport=, locale=, user_agent=, storage_state=)` 创建上下文
   - 如果 storage_state 文件存在就传入（自动加载之前的 Cookie）
5. `await context.add_init_script(js_string)` 注入反检测 JS
   - 隐藏 `navigator.webdriver`：`Object.defineProperty(navigator, 'webdriver', {get: () => undefined})`
   - 伪装 `navigator.plugins` 和 `navigator.languages`
6. 设置默认超时：`context.set_default_navigation_timeout()` / `set_default_timeout()`

**重点知识：**
- `BrowserContext` = 一个独立浏览器会话（Cookie/Storage 隔离），所有任务共享同一个
- 延迟初始化：首次调用时才启动，不阻塞 FastAPI 启动
- `storage_state` 是 Playwright 内置的 Cookie + localStorage JSON 快照格式
- 文件末尾创建全局单例：`browser_manager = BrowserManager()`

---

#### 1.3 `session_store.py` — Cookie 会话持久化

**做什么：** 解决 Amazon 有 CAPTCHA 验证码无法自动登录的问题。手动登录一次 → 保存 Cookie → 后续复用。

**需要定义的类：**

`SessionStore`（单例），包含以下方法：

| 方法 | 做什么 | 返回 |
|------|--------|------|
| `check_session()` | 读取已保存的 session 文件，检查是否过期 | dict: exists/valid/cookie_count/age_hours/expired |
| `save_session(context)` | 保存 BrowserContext 的 Cookie 到 JSON 文件 | 无 |
| `invalidate()` | 标记 Cookie 无效（被踢出登录时调用） | 无 |
| `get_storage_state_path()` | 返回有效文件路径供 browser_manager.launch() 使用 | str 或 None |

**开发逻辑：**
1. `check_session()`：读取 JSON → 取 `cookies[]` 和 `_meta.saved_timestamp` → 算过期时间
2. `save_session(context)`：`await context.storage_state()` 拿到原生数据 → 附加 `_meta` 字段（保存时间戳）→ 写入 JSON 文件
3. `get_storage_state_path()`：文件存在 + check_session 有效 → 返回路径，否则返回 None

**重点知识：**
- Amazon Cookie 一般 30 天有效，过期后需重新手动登录
- `_meta` 是我们自己加的元数据字段（Playwright 原生不包含），记录保存时间
- 文件末尾创建全局单例：`session_store = SessionStore()`

---

### Phase 2：业务模块（依赖 Phase 1 的三个单例）

---

#### 2.1 `amazon_orders.py` — 订单自动抓取

**做什么：** 自动导航到 Amazon 订单列表页 → 翻页提取 → 结构化输出。

**需要定义的类：**

`AmazonOrderScraper`（单例），核心方法：

| 方法 | 做什么 |
|------|--------|
| `scrape_orders(max_pages=3)` | 主方法：抓取订单，返回 `{"success", "orders", "total", "pages_scraped"}` |
| `_extract_orders_from_page(page)` | 从当前页提取所有订单行 |
| `_go_to_next_page(page)` | 点击下一页，返回是否成功 |
| `_is_login_page(page)` | 检测是否在登录页（Cookie 失效） |
| `_save_to_file(orders)` | 保存到 data/rpa/orders_xxx.json |

**`scrape_orders()` 的完整流程：**
1. 检查 `browser_manager.is_running`，没启动就返回错误
2. `page = await browser_manager.new_page()` 创建新 Tab
3. `await page.goto(orders_url, wait_until="domcontentloaded")` 导航到订单页
4. 调用 `_is_login_page(page)` 检查 Cookie → 失效则 `session_store.invalidate()` 并返回错误
5. `await page.wait_for_selector(ORDERS_TABLE)` 等待表格出现
6. 循环（for page_num in range(max_pages)）：
   - 调用 `_extract_orders_from_page(page)` 提取当前页数据
   - 追加到 all_orders 列表
   - 调用 `_go_to_next_page(page)` 翻页，返回 False 就 break
7. 保存到内存 `self._last_orders` + 调 `_save_to_file()`
8. `await page.close()` 关闭 Tab
9. 用 try/except 包裹，异常时调 `browser_manager.screenshot("orders_error")` 截图

**`_extract_orders_from_page()` 的提取逻辑：**
1. `rows = await page.locator(ORDER_ROW).all()` 拿到所有订单行
2. 遍历每行：
   - `row.locator(ORDER_ID).first` → `.inner_text()` 提取订单号
   - `row.locator(ORDER_STATUS).first` → 提取状态
   - `row.locator(ORDER_DATE).first` → 提取日期
   - `row.locator(ORDER_TOTAL).first` → 提取金额
   - `row.evaluate(js)` → 在浏览器里用 JS 提取商品链接和 ASIN
3. 每个字段用 try/except 包裹，某个字段失败不影响整条

**`_go_to_next_page()` 的翻页逻辑：**
1. 先检查 `PAGINATION_DISABLED` 选择器是否存在 → 存在说明到最后一页
2. 找 `PAGINATION_NEXT` 按钮 → 不存在也返回 False
3. `await next_btn.click()` + `await page.wait_for_load_state("networkidle")`

**重点知识：**
- `page.wait_for_selector()` 比 `time.sleep()` 更可靠（等到元素真的出现）
- `page.locator(css).all()` 批量获取所有匹配元素
- `page.evaluate(js)` 在浏览器环境执行 JavaScript，适合提取复杂结构
- `element.inner_text()` 获取元素可见文本
- 出错时截图是 RPA 最佳调试实践
- 文件末尾：`order_scraper = AmazonOrderScraper()`

---

#### 2.2 `amazon_inventory.py` — 库存自动监控

**做什么：** 抓取 FBA 库存数据 + 分析预警 + 与本地库存比对。

**需要定义的类：**

`AmazonInventoryMonitor`（单例），核心方法：

| 方法 | 做什么 |
|------|--------|
| `scrape_inventory(max_pages=5)` | 主方法：抓取库存，返回 `{"success", "inventory", "total", "alerts"}` |
| `_extract_inventory_from_page(page)` | 用 `page.evaluate(JS)` 一次性提取表格 |
| `_analyze_alerts(inventory)` | 分析库存预警（断货/低库存/异常） |
| `compare_with_local(path)` | 与采购Agent的 inventory.json 比对 |

**`scrape_inventory()` 流程：**
和 `scrape_orders()` 几乎一样的模式：
1. 检查浏览器 → 新建 page → goto 库存页 → 检查 Cookie → 等表格 → 循环翻页提取 → 保存

**`_extract_inventory_from_page()` 用 JS 提取：**
- 用 `page.evaluate("""() => { ... }""")` 在浏览器里执行一段 JS
- JS 内用 `document.querySelectorAll()` 找所有行
- 遍历每行提取：sku, product_name, asin, available_qty, inbound_qty, unfulfillable_qty
- 返回 results 数组，Playwright 自动序列化传回 Python

**`_analyze_alerts()` 预警规则：**
- available_qty == 0 → critical（断货）
- available_qty < 10 → warning（低库存）
- unfulfillable_qty > 0 → info（异常库存）
- 按严重程度排序返回

**`compare_with_local()` 比对逻辑：**
1. 读取 `agents/采购Agent/procurement_agent/data/inventory.json`
2. 把 Amazon 库存按 SKU 建字典
3. 遍历本地库存，按 SKU 匹配，比较数量差异
4. 返回差异列表（missing_on_amazon / quantity_mismatch）

**文件末尾：** `inventory_monitor = AmazonInventoryMonitor()`

---

### Phase 3：API 层 + 启动

---

#### 3.1 `rpa_router.py` — FastAPI 路由

**做什么：** 提供前端操作 RPA 的 HTTP 接口。

**需要定义的接口：**

| 路由 | 方法 | 做什么 |
|------|------|--------|
| `/rpa/status` | GET | 返回 RPA 状态（浏览器是否在线、Cookie 是否有效、最后抓取时间） |
| `/rpa/launch` | POST | 启动浏览器（接收 headless 参数），调用 `browser_manager.launch()` |
| `/rpa/close` | POST | 关闭浏览器，调用 `browser_manager.close()` |
| `/rpa/login` | POST | 打开 Amazon 登录页让用户手动登录，登录完保存 Cookie |
| `/rpa/orders/sync` | POST | 手动触发订单抓取，调用 `order_scraper.scrape_orders()` |
| `/rpa/orders` | GET | 返回最近一次抓取的订单数据 |
| `/rpa/inventory/sync` | POST | 手动触发库存同步，调用 `inventory_monitor.scrape_inventory()` |
| `/rpa/inventory` | GET | 返回最近一次库存数据 |
| `/rpa/inventory/compare` | POST | 触发库存比对，调用 `inventory_monitor.compare_with_local()` |

**`/rpa/login` 接口的关键流程：**
1. 启动有头浏览器（headless=False，用户能看到）
2. `page.goto(seller_central_url)` 打开登录页
3. 返回提示 "请在浏览器中手动登录"
4. 提供一个 `/rpa/login/complete` 接口：用户登录完后调用 → `session_store.save_session(context)` 保存 Cookie

**路由前缀：** `prefix="/api/v1/rpa"`, `tags=["RPA运营"]`

---

#### 3.2 `app.py` — FastAPI 应用入口

**做什么：** 创建 FastAPI 实例，注册路由，配置 CORS，管理生命周期。

**开发逻辑：**
1. `app = FastAPI(title="运营Agent - RPA数据运营")`
2. CORS 中间件（允许所有来源，和其他 Agent 一致）
3. `app.include_router(rpa_router)` 注册路由
4. `@asynccontextmanager` 生命周期：
   - 启动时：打印配置信息（端口、headless 模式）
   - 关停时：`await browser_manager.close()` 关闭浏览器
5. `/health` 健康检查接口

**参考：** 其他 Agent 的 app.py 结构（如采购Agent、财务Agent）

---

#### 3.3 `main.py` — 启动脚本

**做什么：** uvicorn 启动入口。

**逻辑：** `uvicorn.run("app:app", host=, port=RpaConfig.PORT)`

---

### Phase 4：系统集成

---

#### 4.1 更新 `.env`

追加 RPA 配置：
```
RPA_PORT=9010
AMAZON_SELLER_EMAIL=
AMAZON_SELLER_PASSWORD=
AMAZON_MARKETPLACE=amazon.com
RPA_HEADLESS=true
RPA_SESSION_PATH=./data/rpa/amazon_session.json
```

#### 4.2 更新 `start_agents.py`

在网关Agent之后加入运营Agent的启动步骤。

#### 4.3 更新网关Agent路由

在 `gateway_config.py` 的 `ServiceRegistry` 中加入运营Agent：
- SERVICES 加 `"operations": "http://127.0.0.1:9010"`
- ROUTE_MAP 加 `("/api/v1/rpa", "operations")`

#### 4.4 前端（后续）

管理后台加"RPA 控制台"Tab 页面，调用上面的 API 接口。

---

## 五、数据闭环

```
RPA 采集 Amazon 订单
    → 分析热销商品（销量排名）
    → 推送采购Agent的 inventory.json
    → n8n 工作流自动计算补货量
    → 生成审核单 → 飞书通知 → 人工审批
```

```
RPA 监控 FBA 库存
    → 可售天数 < 阈值
    → 自动调用采购Agent /trigger API
    → 触发补货工作流
```

---

## 六、Playwright 核心 API 速查

| API | 用途 | 示例 |
|-----|------|------|
| `async_playwright().start()` | 启动 Playwright 运行时 | `pw = await async_playwright().start()` |
| `pw.chromium.launch()` | 启动 Chromium 浏览器 | `browser = await pw.chromium.launch(headless=True)` |
| `browser.new_context()` | 创建会话上下文 | `ctx = await browser.new_context(storage_state=path)` |
| `ctx.new_page()` | 新建标签页 | `page = await ctx.new_page()` |
| `page.goto(url)` | 导航到 URL | `await page.goto("https://...", wait_until="domcontentloaded")` |
| `page.wait_for_selector()` | 等待元素出现 | `await page.wait_for_selector("#myo-table", timeout=15000)` |
| `page.locator(css).all()` | 批量获取元素 | `rows = await page.locator("tr.order").all()` |
| `element.inner_text()` | 获取元素文本 | `text = await element.inner_text()` |
| `element.count()` | 匹配元素数量 | `if await el.count() > 0:` |
| `page.evaluate(js)` | 执行 JavaScript | `data = await page.evaluate("() => { ... }")` |
| `ctx.storage_state()` | 导出 Cookie+Storage | `state = await ctx.storage_state()` |
| `page.screenshot()` | 页面截图 | `await page.screenshot(path="debug.png", full_page=True)` |
| `page.wait_for_load_state()` | 等待网络状态 | `await page.wait_for_load_state("networkidle")` |
| `ctx.add_init_script(js)` | 注入 JS（每页加载前执行） | 用于反检测 stealth |
| `ctx.set_default_timeout()` | 设置默认超时 | `ctx.set_default_timeout(15000)` |
