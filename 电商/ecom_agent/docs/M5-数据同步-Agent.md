# M5 跨境电商数据同步 Agent

## 架构（方案 B：n8n 编排 + agent 主导对账）

用户「跑一下昨天对账」→ SyncAgent → n8n 采集 4 平台 → 回调 → Python 对账引擎 → 飞书告警 → LLM 解读

## 对账规则

### A. 订单 vs 支付
- 缺支付（high）：漏单
- 多余支付（medium）：退款时序错乱
- 金额不一致（high）：财务差错

### C. 广告 ROAS
- ROAS < 1.0（high）：亏损广告，立即停投
- ROAS 1.0-2.0（medium）：持平偏弱，观察
- ROAS > 2.0：正常

## 3 类对话能力

- 触发型：「跑一下昨天对账」→ n8n 采集 → 对账 → 告警 → LLM 解读
- 查询型：「昨天 Amazon 销售额」→ 查 SQLite → LLM 翔实回答
- 解释型：「刚才那个异常给我看看」→ 查 diff 历史 → LLM 详细解释

## 简历话术

> **跨境电商数据自动化项目** | Python + LangGraph + n8n + SQLite + 飞书 API
>
> - 设计 SyncAgent 通过 n8n 工作流编排 Amazon/TikTok/GoogleAds/ERP 4 平台数据采集，agent 收到回调后用自研 Python 对账引擎做规则校验
> - 自研对账引擎：实现"订单 vs 支付"和"广告 ROAS"两类核心规则，自动识别漏单/多支付/亏损广告，飞书 webhook 实时告警
> - 支持 3 类对话能力：触发对账、查询运营数据、解释异常详情，LangGraph 路由自然语言到对应能力
> - MCP 化设计：复用主项目 MCP 调度中心，n8n 工作流作为 MCP tool 被 agent 调用

## 面试要点

Q: 为什么用 n8n 而不是纯 Python？
A: n8n 擅长可视化编排多平台 API 采集，节点调试方便；对账引擎是业务核心放 Python 便于单元测试和迭代。各取所长。

Q: 对账引擎怎么设计的？
A: BaseReconciler 抽象基类 + 规则子类。加新规则只加一个类，不改现有代码。规则独立可插拔。

Q: 飞书告警为什么用 webhook 不用多维表格？
A: webhook 实时推送，运营人在飞书群直接收到 @所有人 告警，响应快。多维表格适合结构化数据查询，本 MVP 阶段用 SQLite 替代。

Q: mock 数据怎么模拟真实异常？
A: 生成脚本按业务场景注入 5% 异常：3% 缺支付、2% 多支付、5% 亏损广告。异常类型和真实业务一一对应。
