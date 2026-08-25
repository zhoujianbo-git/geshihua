# 四大平台岗位信息抓取小工具 — 设计文档

> **状态**：已与用户确认设计，待落实施计划
> **日期**：2026-08-12
> **作者**：岗位信息抓取项目
> **相关历史产物**：`final_liepin_jd.py`、`Agent_Jobs_Guangdong_JD.md`（本工具复用其中已验证的 JD 拆分逻辑与报告格式）

---

## 1. 目标与范围

做一个 Python CLI 小工具：用户输入一句自然语言岗位需求，工具用 **DeepSeek** 把它解析成结构化查询参数，再用 **Playwright** 从四大招聘平台抓取岗位列表与 JD、薪资等信息，最终产出 JSON 数据 + Markdown 报告。

**四大平台**：BOSS直聘、智联招聘、前程无忧（51job）、猎聘。

**交付形态**：CLI 脚本 + JSON + Markdown 报告（沿用历史 `Agent_Jobs_Guangdong_JD.md` 的"概览表 + 逐岗位 JD"格式）。

### 不做（YAGNI）

- 不做 Web UI（CLI + MD 足够；后续可加）。
- DeepSeek 不做 JD 提炼/打分（仅解析需求 → 结构化参数）。
- 不做跨 run 的 JD 缓存（每个 run 独立 output 目录）。
- 不做并发抓取（四平台串行更安全、不易触发反爬）。

---

## 2. 关键决策（已与用户确认）

| 决策点 | 选定方案 |
|---|---|
| 目标平台 | BOSS直聘 + 智联招聘 + 前程无忧51job + 猎聘 |
| 登录策略 | Playwright **持久化登录态**（`launch_persistent_context`），首次手动扫码一次，之后复用 |
| DeepSeek 职责 | **仅解析需求 → 结构化查询参数**；JD 拆分沿用现成关键词标记法（成本低、快） |
| 交付形态 | CLI 脚本 + JSON + Markdown 报告 |
| 抓取架构 | **混合**：浏览器完成登录 + 打开搜索页，用 response 拦截拿平台内部 XHR JSON 列表，JD 正文走 DOM/JSON-LD 提取（复用 `split_jd`） |
| 薪资解析 | 记录原始薪资串 + 解析后的 min/max + **发薪月数**（如"15-25K·13薪"中的 13） |
| 去重 | 跨平台按 `(公司+岗位名+地点)` 归一化相似度去重，**相似度阈值可配置** |

---

## 3. 总体架构

```
CLI(自然语言需求) → DeepSeekParser → JobQuery
                                          ↓
        ┌───────────┬───────────┬───────────┬───────────┐
       BOSS适配器  智联适配器  51job适配器 猎聘适配器
       (各自: 持久化登录 + 拦截XHR + DOM兜底)
        └───────────┴───────────┴───────────┴───────────┘
                          ↓
            JdExtractor(复用 split_jd) → 职责/要求两段
                          ↓
            Aggregator(合并 + 去重 + 排序)
                          ↓
            Reporter → output/<timestamp>/jobs.json + report.md
```

分层：CLI → 需求解析 → 抓取适配器 → JD 提取 → 聚合 → 报告。每层单一职责，通过数据类（`JobQuery`/`Job`）在层间传递。

---

## 4. 组件

### 4.1 `models.py` — 数据模型

- **`JobQuery`**（规范化需求）
  - `keywords: list[str]` —— 关键词（如 `["AI", "Agent"]`）
  - `city: str | None` —— 城市（如 `深圳`）
  - `salary_min: float | None`、`salary_max: float | None`
  - `salary_unit: Literal["K/月", "元/天", "面议"]`
  - `experience: str | None` —— 经验要求
  - `education: str | None` —— 学历（本科/硕士/大专/学历不限）
  - `job_type: Literal["实习", "全职"] | None`
  - `exclude_keywords: list[str]`
  - `limit_per_platform: int` —— 每平台抓取上限，默认 30
  - `raw_text: str` —— 原始输入，便于报告回显

- **`Job`**（单条岗位）
  - `platform: str`、`title: str`、`company: str`、`location: str`
  - `salary_raw: str`、`salary_min/max: float | None`、`salary_months: int | None`（如 13 薪的 13）
  - `experience: str | None`、`education: str | None`
  - `jd_url: str`、`responsibilities: str`、`requirements: str`
  - `jd_status: Literal["ok", "failed", "skipped"]`
  - `fetched_at: datetime`

### 4.2 `deepseek_parser.py` — 需求解析

- 调 DeepSeek Chat Completions（OpenAI 兼容端点）。
- 系统提示约束输出为符合 `JobQuery` schema 的 **JSON**。
- 解析与校验：
  - 网络/限流错误 → 重试 2 次，指数退避。
  - JSON 违反 schema → **回退朴素解析**（按空格切词、识别城市/薪资/学历/经验等关键词）并告警，保证流程不卡死。
  - 缺 API key → 明确报错 + 配置指引。
- 输出 `JobQuery`，同时把原始输入塞进 `raw_text`。

### 4.3 `browser.py` — `BrowserSession`

- 封装 Playwright `launch_persistent_context`（持久化 user-data-dir，每平台独立 profile 目录）。
- 方法：
  - `new_page()`
  - XHR 响应拦截注册：`page.on("response", handler)`，供适配器注册端点匹配规则。
  - `login(platform)`：打开平台登录页，**等待用户扫码**，靠 URL 跳转 / 登录态判定成功。
- 配置 realistic UA、zh-CN locale、合理 viewport。
- 登录态过期检测：页面文本含"登录/验证/扫码"→ 暂停、提示重新扫码。

### 4.4 `adapters/` — 平台适配器

统一 `JobAdapter` 协议（`adapters/base.py`）：

```python
class JobAdapter(Protocol):
    platform_name: str
    login_url: str
    search_url_template: str       # 或动态构造
    xhr_endpoint_pattern: str     # 拦截响应的 URL 匹配规则

    def search(self, query: JobQuery, session: BrowserSession) -> list[Job]: ...
    def fetch_jd(self, job: Job, session: BrowserSession) -> None: ...
```

`base.py` 还提供共享工具：
- **薪资解析** `parse_salary(raw: str) -> (min, max, months, unit)`：处理 `"15-25K·13薪"`、`"200-300元/天"`、`"薪资面议"`、`"20-40K"` 等形态，**记录 `salary_months`**。
- 分页助手、反爬随机延迟、登录失效检测、重试退避。

四个平台适配器各实现：
- 搜索 URL 模板（按 `JobQuery` 字段填充）。
- XHR 端点匹配规则 + JSON → `Job` 列表的映射。
- JD 抓取：打开 JD 页（或调详情接口），取 JD 文本。
- **猎聘适配器直接复用历史摸清的 `liepin.com/lptjob/{id}` 规律**，最快落地。

### 4.5 `jd_extractor.py` — JD 拆分

**直接移植 `final_liepin_jd.py` 的已验证逻辑**，不改核心：
- `clean(desc)`：去标签/合并空白。
- `RESP_MARKERS` / `REQ_MARKERS`：岗位职责/任职要求的关键词标记集合。
- `split_jd(desc) -> (responsibilities, requirements)`：按标记位置切分，无标记时按 3:5 启发式切分。
- `extract_from_html(html)`：先尝试 **JSON-LD `JobPosting`** 的 `description`，失败则回退可见 HTML 文本。

### 4.6 `aggregator.py` — 聚合

- 合并四平台结果。
- **去重**：按 `(公司+岗位名+地点)` 归一化（小写、去空格、去地区后缀）后用相似度比对；同一岗位多平台发布时合并、保留 `sources` 列表。
- **相似度阈值可配置**（`config.yaml` 的 `dedup_threshold`，默认 0.85）。
- **排序**：按 `salary_max` 降序，无薪资的（"薪资面议"）排末尾；同薪时按岗位名命中关键词数降序。

### 4.7 `reporter.py` — 报告

产出两份到 `output/<timestamp>/`：
- **`jobs.json`**：全量结构化数据（对应历史 `liepin_jobs_jd_final.json`）。
- **`report.md`**：**沿用 `Agent_Jobs_Guangdong_JD.md` 格式** —— 抬头含数据来源/抓取时间/筛选条件/岗位数；概览表（序号、岗位、地点、薪资、学历）；逐岗位 JD（地点、薪资、经验、学历、职责、要求）。

### 4.8 `config.py` — 配置

- 加载 `.env`（`DEEPSEEK_API_KEY`、`OUTPUT_DIR`、`PROFILE_DIR`）+ `config.yaml`（限流默认值、各平台 search_url 模板、XHR 端点匹配规则、`dedup_threshold`、默认 `limit_per_platform`）。

---

## 5. 数据流

```
python main.py run "深圳 AI Agent 实习 15k以下 硕士"
  → DeepSeekParser.parse()
      → JobQuery{city:深圳, keywords:[AI,Agent], salary_max:15,
                 salary_unit:K/月, education:硕士, job_type:实习,
                 limit_per_platform:30, raw_text:...}
  → for adapter in [boss, zhaopin, job51, liepin]:
       jobs = adapter.search(query, session)      # 拦截 XHR → List[Job](带薪资/学历/地点)
       for job in jobs[:limit_per_platform]:
         adapter.fetch_jd(job, session)          # JdExtractor 填 responsibilities/requirements
         sleep(random 1.5–4s)                    # 反爬
  → Aggregator.merge + dedup(dedup_threshold) + sort
  → Reporter.write(output/<timestamp>/jobs.json + report.md)
```

CLI 子命令：
- `run "<需求>"` —— 跑完整流程。
- `login --platform <boss|zhaopin|job51|liepin>` —— 首次扫码登录（逐平台）。
- `check` —— 校验配置/依赖/登录态是否就绪。
- `--limit N`、`--platforms a,b`、`--dry-run`（回放已存会话）等可选参数。

---

## 6. 反爬与限流

- 四平台**串行**跑，同平台内也串行。
- 请求间随机 1.5–4s 延迟（`config.yaml` 可调）。
- 每平台结果上限默认 30（`--limit` 可调）。
- 检测到登录态过期（页面文本含"登录/验证/扫码"）→ 暂停、提示重新扫码。
- 拦截超时/空结果 → 重试 2 次 + 退避。
- JD 抓取失败不中断：保留岗位、`jd_status=failed`、JD 留空，报告里标出。

---

## 7. 错误处理

| 层 | 处理 |
|---|---|
| DeepSeek | 网络/限流重试 2 次退避；JSON 违 schema → 朴素回退 + 告警；缺 key → 报错 + 指引 |
| 适配器 | 某平台 0 结果 → 记日志、跳过、其它平台继续（部分结果也有用） |
| JD 抓取 | 失败 → `jd_status=failed`，不中断主流程 |
| 浏览器 | 持久化 profile 损坏 → 回退全新 profile + 提示重新登录 |

---

## 8. 测试

- **纯函数单测**（可 CI）：
  - `jd_extractor`：用 JD HTML 片段夹具测 `split_jd/clean/extract_from_html`。
  - `deepseek_parser`：mock 响应测 JSON 解析与校验、朴素回退路径。
  - `salary_parser`：`"15-25K·13薪"` → (15, 25, 13, K/月)；`"200-300元/天"` → (200, 300, None, 元/天)；`"薪资面议"` → (None, None, None, 面议)。
  - `aggregator`：去重相似度、合并多平台来源。
  - `reporter`：Markdown 渲染格式断言。
- **适配器测试**：用保存的 HTML/JSON 夹具回放（不联网）。`--dry-run` 模式回放单平台已存会话。
- **`login` 子命令**：逐平台首次扫码设置。
- 真实反爬无法 CI，文档化手动冒烟测试步骤。

---

## 9. 项目结构

```
岗位信息抓取/
  README.md
  requirements.txt              # playwright, openai(DeepSeek兼容), pyyaml, pytest
  .env.example                   # DEEPSEEK_API_KEY / OUTPUT_DIR / PROFILE_DIR
  config.yaml                    # 限流默认、各平台 search_url 模板、XHR 端点规则、dedup_threshold
  main.py                        # CLI: run / login / check 子命令
  src/jobs/
    __init__.py
    config.py
    models.py
    deepseek_parser.py
    browser.py
    jd_extractor.py
    aggregator.py
    reporter.py
    adapters/
      __init__.py
      base.py
      boss.py
      zhaopin.py
      job51.py
      liepin.py
  tests/
    test_jd_extractor.py
    test_deepseek_parser.py
    test_salary_parser.py
    test_aggregator.py
    test_reporter.py
    fixtures/                    # 各平台保存的 HTML/JSON
  output/                        # 生成物(gitignore): <timestamp>/jobs.json + report.md
  profiles/                      # 各平台持久化登录 profile(gitignore)
  docs/superpowers/specs/        # 本设计文档
```

---

## 10. 依赖

- `playwright` —— 浏览器自动化 + 持久化登录 + 响应拦截。
- `openai` —— DeepSeek 兼容 OpenAI SDK 调用。
- `pyyaml` —— `config.yaml` 加载。
- `python-dotenv` —— `.env` 加载（可选，也可直接读环境变量）。
- `pytest` —— 测试。

---

## 11. 待后续（实施计划阶段细化）

- 各平台搜索 URL 模板与 XHR 端点的具体抓取细节（需逐平台现场探查 DOM/网络面板确认）。
- 持久化 profile 目录的隔离与清理策略。
- Markdown 报告模板的精确字段排版。
