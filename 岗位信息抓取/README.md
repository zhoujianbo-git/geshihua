# 四大平台岗位信息抓取工具

用 DeepSeek 解析自然语言需求，用 Playwright 抓取招聘平台的岗位列表、JD、薪资，产出 JSON + Markdown 报告。支持 CLI 与 Web 网页端两种使用方式。

## 平台支持现状

| 平台 | 状态 | 登录 | 抓取方式 |
|---|---|---|---|
| **猎聘 liepin** | ✅ 可用 | 需扫码登录 + 偶尔过安全验证墙 | 拦截 `api-c.liepin.com/.../pc-search-job` XHR，JD 取详情页 |
| **智联招聘 zhaopin** | ✅ 可用（免登录） | 不需要 | 解析搜索页 SSR `__INITIAL_STATE__.positionList`，JD 直接取列表内 `jobDetailData.position.desc.description` |
| **前程无忧 51job** | ✅ 可用（免登录） | 不需要 | 拦截 `we.51job.com/api/job/search-pc` XHR，JD 直接取列表内 `jobDescribe` |
| **BOSS直聘 boss** | ✅ 可用 | 需 CDP Chrome 扫码登录 | 复用 [eatmoreduck/boss-zhipin-scraper](https://github.com/eatmoreduck/boss-zhipin-scraper)（1081★），Chrome CDP 调 `joblist.json` 拿**明文薪资**（绕字体反爬），JD 抓详情页 |

> 四平台均可使用。BOSS 需先用 boss-scraper 的 `--setup-chrome` 在专用 Chrome 里扫码登录一次。

## 安装

```bash
pip install -r requirements.txt
python -m playwright install chromium
cp .env.example .env  # 填入 DEEPSEEK_API_KEY
```

### BOSS 直聘额外步骤（仅 BOSS 需要）

BOSS 反爬最强，复用 [eatmoreduck/boss-zhipin-scraper](https://github.com/eatmoreduck/boss-zhipin-scraper)，已克隆到 `external/boss-zhipin-scraper/`：

```bash
# 1. 装 boss-scraper 依赖
pip install -r external/boss-zhipin-scraper/requirements.txt

# 2. 一次性启动专用 Chrome 并扫码登录 BOSS（登录态持久保存）
python external/boss-zhipin-scraper/scripts/boss_cdp_raw.py --setup-chrome
#    弹出的专用 Chrome 里：访问 zhipin.com → 过验证 → 扫码登录 → 别关窗口
#    之后抓取复用该 Chrome（CDP 9222）。若提示 code:37 环境异常，先在窗口里过验证。

# 3. 环境自检
python external/boss-zhipin-scraper/scripts/boss_cdp_raw.py --check
```

> BOSS 依赖该专用 Chrome 在 9222 端口运行（已登录态）。Chrome 关了重开需再 `--setup-chrome` 或重启。BOSS 默认不进 CLI/默认三平台，需显式 `--platforms boss` 或 web 勾选 BOSS。
```

## 配置 DeepSeek API key

`.env` 里填 `DEEPSEEK_API_KEY=sk-你的key`（在 https://platform.deepseek.com/ 获取）。`.env` 已被 gitignore，不会泄露。

```bash
python main.py check   # 应打印 "配置 OK；平台： ..."
```

## 首次登录猎聘（扫码一次）

智联和前程无忧**不需要登录**。只有猎聘需要：

```bash
python main.py login --platform liepin
```

浏览器打开 `www.liepin.com`，点右上角"登录/注册"扫码登录，登录成功后脚本自动检测、保存 profile。之后抓取复用该登录态。

> 猎聘有"行为异常"安全验证墙，抓取时若触发，脚本会保持浏览器打开等你点"点击验证"通过后继续。登录态可能过期，过期重跑 `login` 即可。

## 抓取

### CLI 方式

```bash
# 默认三平台（猎聘+智联+前程无忧）
python main.py run "深圳 AI Agent 实习 15k以下 硕士"

# 四平台全跑（含 BOSS，需先完成 BOSS 的 --setup-chrome）
python main.py run "深圳 AI Agent" --platforms liepin,zhaopin,job51,boss --limit 5

# 指定平台 + 数量
python main.py run "上海 Java 全职 20-30k 本科" --platforms liepin,zhaopin --limit 20

# 只跑免登录的两平台（最快，无需 login）
python main.py run "深圳 AI Agent" --platforms zhaopin,job51 --limit 10
```

产物：`output/<时间戳>/jobs.json` 与 `report.md`（概览表 + 逐岗位 JD，沿用历史 `Agent_Jobs_Guangdong_JD.md` 格式）。

### Web 网页方式

```bash
python web.py
# 浏览器打开 http://127.0.0.1:8000
```

网页端：表单输入需求 + 勾选平台 + 设数量 → 点"开始抓取" → 实时进度滚动（解析/各平台搜索/JD 抓取/去重）→ 结果表（平台徽标、岗位、公司、薪资、学历/经验，点"查看JD"展开职责/要求）+ 下载 JSON/Markdown。BOSS 选项需先完成 `--setup-chrome` 登录。

## 配置文件

`config.yaml` 含各平台的 search_url、xhr 端点 pattern、城市代码映射（深圳：liepin=050090、zhaopin=765、51job=040000）、`dedup_threshold`(0.85)、`limit_per_platform`(30)、`delay_range`([1.5,4.0])。可按需调整。

## 字段说明（每条岗位）

`platform, title, company, location, salary_raw, salary_min/max, salary_months(发薪月数如13), experience, education, jd_url, responsibilities, requirements, jd_status, fetched_at`

## 测试

```bash
python -m pytest -q
```

## 架构要点（踩坑总结）

- **猎聘**：搜索 URL 用 `dq={城市代码}`（不是城市名）；字段在 `data.data.jobCardList[i].{job.{title,salary,dq,requireWorkYears,requireEduLevel,link}, comp.compName}`；详情 URL 用 API 返回的 `job.link`（格式 `/job/{id}.shtml` 或 `/lptjob/{id}`）。
- **智联**：`c/i/sou` API 已加签名门控（匿名/手 fetch 均返空），改走搜索页 SSR `__INITIAL_STATE__.positionList`；字段是扁平的（`name`/`companyName`/`salary60`/`workCity`+`cityDistrict`/`education`/`workingExp`/`positionURL`）；JD 在 `jobDetailData.position.desc.description`，**不抓详情页**（详情页有 EdgeOne 人机验证墙）。
- **51job**：搜索 XHR 是 `we.51job.com/api/job/search-pc`（不是 cupid）；字段 `jobName`/`companyName`/`provideSalaryString`/`jobAreaString`/`workYearString`/`degreeString`/`jobHref`/`jobDescribe`，列表自带 JD 免抓详情页。
- **登录态判定**：DOM selector 消失法不可靠；智联/51job 干脆免登录，猎聘靠验证墙等待 + cookie 持久化。

## 限制

- 四平台串行抓取，请求间随机 1.5–4s 延迟。
- JD 抓取失败不中断，报告里标 `jd_status=failed`。
- 猎聘反爬强，结果偶有波动（验证墙触发后可能降级）。
- 跨平台薪资单位不统一（万/年、K/月、元/天），排序按 `salary_max` 数值降序（无薪资排末尾），跨单位比较仅供参考。
