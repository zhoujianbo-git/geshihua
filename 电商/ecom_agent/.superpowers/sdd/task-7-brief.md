# Task 7 Brief: e2e 验证脚本 + 设计文档

> **项目位置**: `c:\Users\32584\Desktop\电商\ecom_agent`
> **分支**: `feat/m5-sync-agent` (BASE = 65f6883，Task 1-6 已完成)
> **语言**: 中文注释、中文 commit message

## 全局约束

- e2e 脚本验证全链路：mock 数据生成 → 对话图 → SyncAgent 3 类能力 → 真实 LLM 回答
- 设计文档含简历话术 + 面试要点
- 中文注释
- Task 1-6 已完成，SyncAgent 已注册到 graph_registry

## 文件清单

- Create: `ecom_agent/_verify_sync_e2e.py`
- Create: `ecom_agent/docs/M5-数据同步-Agent.md`

## 重要：先读现有文件

e2e 脚本要调 `get_default_graph` + `default_state` + `_normalize_msg`，**必须先读确认实际签名**：
1. `c:\Users\32584\Desktop\电商\ecom_agent\core\graph_registry.py` —— 看 `get_default_graph` / `shutdown` 签名
2. `c:\Users\32584\Desktop\电商\ecom_agent\core\state_schema.py` —— 看 `default_state` 签名（参数 user_id / session_id）
3. `c:\Users\32584\Desktop\电商\ecom_agent\agents\base_agent.py` —— 看 `_normalize_msg` 是否存在 + 签名
4. `c:\Users\32584\Desktop\电商\ecom_agent\_verify_rag_e2e.py` —— 参考现有 e2e 脚本模式（怎么调 graph、怎么取 assistant 回复）

## 接口契约

- Produces: `_verify_sync_e2e.py` 可独立运行（`python _verify_sync_e2e.py`）
- Produces: `docs/M5-数据同步-Agent.md` 设计文档

## Step 1: e2e 验证脚本（plan 代码，按实际签名适配）

`_verify_sync_e2e.py`:
```python
"""M5 数据同步 Agent 端到端验证"""
import asyncio
from core.graph_registry import get_default_graph, shutdown
from core.state_schema import default_state
from core.sync_data.gen_mock_data import main as gen_mock
from core.sync_data.db import init_db


async def main():
    print("=" * 60)
    print("  M5 数据同步 Agent 端到端验证")
    print("=" * 60)

    print("[1/4] 生成 mock 数据（3 天）...")
    gen_mock(days=3)

    print("[2/4] 初始化 SQLite...")
    init_db()

    print("[3/4] 启动对话图...")
    graph = await get_default_graph()
    state = default_state(user_id="U_TEST", session_id="sess_sync")

    test_cases = [
        "跑一下昨天对账",
        "昨天销售额多少",
        "刚才那个异常给我看看",
    ]

    for i, msg in enumerate(test_cases, 1):
        print(f"\n[{i}/3] 用户: {msg}")
        messages = list(state.get("messages") or [])
        messages.append({"role": "user", "content": msg})
        state["messages"] = messages
        state = await graph.ainvoke(state)
        routed = state.get("routed_agent", "?")
        from agents.base_agent import _normalize_msg
        reply = ""
        for m in reversed(state.get("messages") or []):
            d = _normalize_msg(m)
            if d["role"] == "assistant":
                reply = d["content"]
                break
        print(f"      [路由→{routed}] 小E: {reply[:150]}")

    print("\n[4/4] 关闭调度中心...")
    try:
        await shutdown()
    except Exception as e:
        print(f"      (shutdown 警告: {type(e).__name__})")
    print("\n验证完成。")


if __name__ == "__main__":
    asyncio.run(main())
```

## Step 2: 设计文档 + 简历话术

`docs/M5-数据同步-Agent.md`:
```markdown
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
```

## Step 3: 跑 e2e 验证 + commit

Run: `cd ecom_agent && python _verify_sync_e2e.py`

**预期行为**：
- 生成 3 天 mock 数据
- 初始化 SQLite
- 启动对话图
- 3 个对话用例全部正确路由到 sync 节点并返回合理回复
- 第一个用例「跑一下昨天对账」会触发对账，如果 mock 数据有 diff，**会发真实飞书告警到售后群**（这是验证告警链路的预期行为）
- shutdown 可能抛 CancelledError（预先存在的 MCP teardown 问题，不影响验证）

如果 e2e 跑通（3 个用例都有合理回复），commit。

Commit:
```bash
cd ecom_agent
git add _verify_sync_e2e.py docs/M5-数据同步-Agent.md
git commit -m "feat(sync): Task7 add e2e verify + design doc"
```

## 报告要求

完成后写报告到 `.superpowers/sdd/task-7-report.md`，特别要写明：
1. 读现有文件发现的签名差异（default_state 参数、_normalize_msg 是否存在等）
2. e2e 脚本运行输出（3 个对话用例的路由 + 回复摘要）
3. 是否发了真实飞书告警
4. commit hash
5. 自我审查发现
6. 状态

返回给我时只给：状态、commit hash、一行 e2e 摘要、concerns（如有）。

## 特别注意

- **先读现有文件确认签名**：`default_state` / `get_default_graph` / `shutdown` / `_normalize_msg` 的实际签名
- **e2e 会调真实 LLM**（DeepSeek）+ **真实飞书 webhook**——这是验证全链路的预期行为，不是 bug
- **如果 e2e 跑不通**（如 graph 启动失败、LLM 调用失败），标 NEEDS_CONTEXT 或 BLOCKED，不要硬 commit
- **commit message**：`feat(sync): Task7 add e2e verify + design doc`
- **不发真实飞书告警的选项**：如果用户不想发真实告警，可以在 e2e 脚本里临时设 `os.environ["FEISHU_WEBHOOK_URL"] = ""`（但 plan 没设计这个，按 plan 跑真实链路）

## 验证清单

- [ ] `_verify_sync_e2e.py` 创建
- [ ] `docs/M5-数据同步-Agent.md` 创建
- [ ] `python _verify_sync_e2e.py` 跑通（3 个对话用例有回复）
- [ ] `git add _verify_sync_e2e.py docs/M5-数据同步-Agent.md`
- [ ] commit message 是 `feat(sync): Task7 ...`
