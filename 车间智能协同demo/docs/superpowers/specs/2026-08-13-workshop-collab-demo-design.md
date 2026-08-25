# 车间智能协同 Demo 设计文档

- 日期：2026-08-13
- 状态：待审阅
- 作者：ZCode（头脑风暴产出）

## 1. 背景与目标

做一个可演示的 demo，直观展示「车间智能协同」六大模块的核心能力，给决策者/客户看效果。

约束：
- 除第六模块（知识库问答）外，全部预录 mock 数据，不接真实领星/MES/设备/ASR。
- 第六模块复用已有 `LlamaIndex/llama_index-main/web_chat.py`（Flask + LlamaIndex + DeepSeek + 硅基流动）做真实 RAG 问答。

## 2. 范围与非目标（YAGNI）

范围：
- 前端单 HTML + CDN UI，六大模块 Tab 导航逐个展示。
- 第六模块接真实 RAG 后端；其余五模块前端内联 mock + 伪交互（点击触发预录结果，带动画）。

非目标：
- 不接真实领星 ERP / MES / 设备 IoT。
- 不做真实 ASR / 真实翻译 API。
- 无登录权限、无移动端适配、无生产部署。
- 除第六模块外不依赖后端与 API key。

## 3. 架构总览（混合）

```
前端 index.html（单文件 + Vue3/Tailwind/ECharts CDN，六模块 Tab）
  ①订单  ②异常  ③简报  ④排产  ⑤质检   → 内联 mock，点击触发预录结果（动画）
  ⑥知识库 → POST http://127.0.0.1:5000/chat → 真实 RAG 回答
后端 web_chat.py（Flask + LlamaIndex + DeepSeek + 硅基流动，已有，复用）
  data/ = 车间生产知识文档（替换原有电商文档）
启动：先起 web_chat.py（:5000），再双击 index.html
```

## 4. 前端设计

### 4.1 技术栈
- 单文件 `index.html`：HTML + 内联 JS。
- Vue3（CDN）：声明式渲染与 Tab 切换。
- Tailwind（CDN）：样式。
- ECharts（CDN）：图表。
- mock 数据内联于 `MOCK` 对象（若过长则拆 `data.js`，同目录仍双击即开）。
- 需联网加载 CDN（首次加载后缓存）。

### 4.2 顶部框架
应用栏（标题「车间智能协同 Demo」+ 红色徽标「模拟数据」）+ 六 Tab：①订单 ②异常 ③简报 ④排产 ⑤质检 ⑥知识。点击切换视图、当前高亮。第六 Tab 旁标「真实 RAG」。

### 4.3 六模块视图与交互

**① 英文订单翻译 + 工单生成**
- 左：英文 PO 卡片（Order# / Customer / 产品英文名 / 规格 / Qty / 交期 / 特殊要求）。
- `[开始翻译]` → 打字机展示中文翻译 + 结构化字段（订单号/客户/产品中文/SKU/数量/交期/备注）。
- `[生成工单]` → 工单卡片（工单号/产品/数量/工序路线/物料 BOM 展开/计划交期，状态「待审核」）。
- 置信度低字段标黄（体现人机复核）。

**② 生产异常智能监控 + 播报**
- 顶部：产线/设备状态卡（运行/停机/良品率）ECharts。
- 异常滚动列表（时间/产线/类型/影响工单/级别），点击展开处理时间线（发现→认领→处理→归档）。
- `[模拟推送群消息]` → 企微卡片样式（异常摘要+影响+建议动作+认领入口）。

**③ 晨会/夕会简报**
- 晨会/夕会切换。
- 产量（计划 vs 实际/达成率）、在制工单进度、异常汇总、待处理事项、即将到期工单、质检不良 TOP，配 ECharts。
- `[发送到群]` → 企微消息卡片预览。

**④ 排产智能建议**
- 左：待排订单（交期/优先级/数量/物料齐套）。
- 右：产线负荷（各产线在制/可用产能）。
- `[AI 排产]` → 排产建议表（订单→产线→时段→优先级）+ 每条「为什么这么排」可解释说明。
- what-if：点某订单「插单」→ 展示重排结果（mock）。

**⑤ 质检语音转结构化**
- `[开始录音]`（伪）→ 波形动画 + 预录口述文本 +「识别中…」→ 抽取 JSON（批次号/产品/工序/不良类型枚举/不良数量/处置意见/责任人）。
- 「引导式口述」提示模板。
- `[录入台账]` → 台账新增一行。

**⑥ 生产知识沉淀库（真实 RAG）**
- 搜索框 + 预置示例问题（如「注塑机报警 E03 怎么处理」）。
- `[搜索]` → `POST http://127.0.0.1:5000/chat` → 真实 RAG 回答。
- 下方静态展示：知识条目列表（可点开详情）+ 来源统计（访谈抽取 vs 异常归集）。

### 4.4 视觉
现代工厂风：浅色底 + 蓝/青主色 + 卡片式布局；ECharts 图表；适度动效（打字机/淡入/进度条）。

## 5. 后端设计（复用已有）

### 5.1 复用 web_chat.py
不重写。已有 Flask + LlamaIndex + DeepSeek（`deepseek-chat`）+ 硅基流动（`BAAI/bge-m3`），接口 `POST /chat`（`{message, action}` → `{reply}`），端口 5000，CORS 已开。前端⑥直接调用。

### 5.2 data/ 替换
现有 `data/` 是电商文档（电商运营/物流/直播等 6 个 md），与车间无关。替换为车间生产知识 mock 文档（见 §6）。`SimpleDirectoryReader("./data")` 自动加载，无需改代码。

### 5.3 可选增强：返回来源
现 `/chat` 仅返回 `{reply}`。若⑥要展示「来源条目」，改 `web_chat.py`：用 `query_engine` 替代 `chat_engine`（或 chat_engine 的 `response.source_nodes`），返回 `{reply, sources:[{title, snippet}]}`。**默认做此增强**（提升演示说服力）；如复杂可砍，仅显示回答。

## 6. 车间知识 mock 文档（data/）

编写 5–6 篇 md，每篇结构化（故障现象/可能原因/排查步骤/对策/适用设备/来源）：
1. 注塑机常见报警处置（E03/E04 等）。
2. 装配线良品率下降排查方法。
3. 关键工序工艺经验（温度/压力/节拍）。
4. 设备点检与预防性维护要点。
5. 质检不良类型与处置流程。
6. 换型/换线标准作业要点。

若用户已有真实车间文档，直接替换 data/。

## 7. 文件结构

```
车间智能协同项目/
  index.html                 # 前端主应用（单文件，内联 mock 与逻辑）
  .gitignore                 # 忽略 .env/.venv/llama_index-main 内部产物
  docs/superpowers/specs/    # 本设计文档
  LlamaIndex/llama_index-main/
    web_chat.py              # 复用后端（可能小改返回 source）
    data/*.md                # 替换为车间知识 mock 文档
    .env                     # 真实 key（不入 git）
    .venv/                   # Python 环境（不入 git）
```

## 8. 启动方式
1. `cd LlamaIndex/llama_index-main && .venv/Scripts/python.exe web_chat.py`
2. 双击 `index.html`。
3. 在⑥模块输入问题测试真实问答。

## 9. 安全
`.gitignore` 必须忽略：`.env`、`.venv/`、`__pycache__/`、`LlamaIndex/llama_index-main/.venv/`、`LlamaIndex/llama_index-main/.env`、`uv.lock`（含依赖指纹，可选）。当前 git root 是用户主目录 `C:/Users/32584`，真实 key 入库风险高，必须兜底。

## 10. 开放问题（待定）
- Q1：`data/` 车间知识文档——你已有真实文档，还是我编 mock？（默认我编 mock）
- Q2：`/chat` 是否返回来源条目？（默认做增强）
- Q3：mock 数据内联 `index.html` 还是拆 `data.js`？（默认内联，过长则拆）
