# Task 5 Brief: SyncAgent 主体（触发/查询/解释 3 类能力）

> **项目位置**: `c:\Users\32584\Desktop\电商\ecom_agent`
> **分支**: `feat/m5-sync-agent` (BASE = 770c943，Task 1-4 已完成)
> **语言**: 中文注释、中文 commit message

## 全局约束

- 沿用 BaseAgent 模式（继承 + system_prompt + run）
- 3 类能力：A触发型 + B查询型 + C解释型（不做 D 决策型）
- 中文注释
- Task 1-4 已完成：`core/sync_data/`、`core/reconcile/`、`core/sync_alert/`、`gateway/sync_mock_api` 可用

## 文件清单

- Create: `ecom_agent/agents/同步Agent/__init__.py`
- Create: `ecom_agent/agents/同步Agent/sync_agent.py`
- Test: `ecom_agent/tests/test_sync_agent.py`

## 重要：先读现有文件适配实际接口

plan 的 sync_agent.py 代码用了 BaseAgent 的几个方法/属性，**必须先读 BaseAgent 确认实际签名**，如果 plan 用了不存在的方法，**标 NEEDS_CONTEXT 不要瞎编**。

必读文件：
1. `c:\Users\32584\Desktop\电商\ecom_agent\agents\base_agent.py` —— 看 BaseAgent 类：
   - `__init__(self, llm=None, mcp=None)` 签名？
   - `system_prompt` property 怎么定义？
   - `run(self, state)` 抽象方法？
   - `_last_user_message(state)` / `_call_tool(name, args)` / `_chat(state, extra_context=...)` / `_assistant_msg(text)` 这些方法存在吗？签名一致吗？
   - `self.llm` / `self.mcp` 属性？
2. `c:\Users\32584\Desktop\电商\ecom_agent\agents\售后Agent\after_sale_service.py` —— 参考现有 agent 怎么继承 BaseAgent、怎么调 LLM、怎么构造返回值
3. `c:\Users\32584\Desktop\电商\ecom_agent\core\state_schema.py` —— 看 EcomState 定义（messages 字段结构、session_id 等）
4. `c:\Users\32584\Desktop\电商\ecom_agent\core\human_in_loop.py` —— 看 `default_hil.pause/resume/get` 签名

## 接口契约

- Consumes: BaseAgent、n8n.trigger_workflow MCP tool、MockDataLoader、OrderVsPaymentReconciler、AdRoasReconciler、push_diff_alert、save_diffs、default_hil
- Produces: `SyncAgent.run(state) -> dict`（返回 `{messages: [...]}` 等 BaseAgent 约定的结构）

## Step 1: SyncAgent 主体（plan 代码，需按 BaseAgent 实际接口适配）

`__init__.py`:
```python
"""M5 跨境数据同步 Agent"""
```

`sync_agent.py`（plan 代码，**按 BaseAgent 实际方法调整**）:
```python
"""SyncAgent：跨境数据同步 + 对账 + 解读

3 类能力（用关键词分发）：
- 触发型：「跑一下昨天对账」→ n8n 采集 → 对账 → 告警 → LLM 解读
- 查询型：「昨天 Amazon 销售额」→ 查 SQLite → LLM 翔实回答
- 解释型：「刚才那个异常给我看看」→ 查 diff 历史 → LLM 详细解释
"""
from __future__ import annotations
import json
from datetime import date, timedelta
from typing import Any, Optional

from agents.base_agent import BaseAgent
from config.log_config import get_logger
from core.exceptions import MCPToolError, ToolError
from core.human_in_loop import HumanInLoop, default_hil
from core.reconcile.ad_roas import AdRoasReconciler
from core.reconcile.base import ReconcileDiff
from core.reconcile.order_vs_payment import OrderVsPaymentReconciler
from core.state_schema import EcomState
from core.sync_alert.feishu_alert import push_diff_alert, save_diffs
from core.sync_data.db import get_db_session
from core.sync_data.loader import MockDataLoader
from core.sync_data.models import SyncOrder, SyncAdSpend, ReconcileDiffRecord

logger = get_logger("agent.sync")

SYNC_WORKFLOW_ID = "sync-collect"


class SyncAgent(BaseAgent):
    """跨境数据同步 Agent"""

    name = "sync"

    def __init__(self, llm=None, mcp=None, hil: Optional[HumanInLoop] = None):
        super().__init__(llm, mcp)
        self.hil = hil or default_hil
        self._loader = MockDataLoader()
        self._order_reconciler = OrderVsPaymentReconciler()
        self._ad_reconciler = AdRoasReconciler()

    @property
    def system_prompt(self) -> str:
        return (
            "你是跨境电商数据同步助手。帮助用户：\n"
            "1. 触发数据对账（采集多平台数据 + 自动对账 + 飞书告警）\n"
            "2. 查询运营数据（销售额、ROAS、订单数等）\n"
            "3. 解释对账异常（diff 详情、原因、处置建议）\n"
            "要求：\n"
            "- 数据驱动作答，不编造数字\n"
            "- 异常解释要给具体平台、SKU、数值、建议\n"
        )

    async def run(self, state: EcomState) -> dict[str, Any]:
        user_msg = self._last_user_message(state)

        # 意图分发
        if any(k in user_msg for k in ("跑", "触发", "执行", "对账", "采集", "同步")):
            return await self._handle_trigger(state, user_msg)
        elif any(k in user_msg for k in ("销售额", "ROAS", "订单数", "多少", "查询", "统计")):
            return await self._handle_query(state, user_msg)
        elif any(k in user_msg for k in ("异常", "看看", "详情", "解释", "什么问题")):
            return await self._handle_explain(state, user_msg)
        else:
            return await self._handle_query(state, user_msg)

    async def _handle_trigger(self, state: EcomState, user_msg: str) -> dict[str, Any]:
        """触发对账流程：n8n 采集 → 等回调 → 对账 → 告警 → 解读"""
        target_day = self._parse_day(user_msg)
        session_id = state.get("session_id", "")
        try:
            # mock 阶段：直接用 MockDataLoader 加载数据跑对账（生产场景调 n8n.trigger_workflow）
            if self.mcp is not None:
                intervention = self.hil.pause(
                    session_id,
                    f"数据同步对账: {target_day}",
                    context={"target_day": target_day.isoformat()},
                )
                try:
                    await self._call_tool("n8n.trigger_workflow", {
                        "workflow_id": SYNC_WORKFLOW_ID,
                        "payload": {
                            "target_day": target_day.isoformat(),
                            "thread_id": session_id,
                            "intervention_id": intervention.id,
                        },
                        "thread_id": session_id,
                    })
                except (ToolError, MCPToolError) as e:
                    logger.warning(f"n8n 触发失败，降级直接读 mock: {e}")

            orders_raw = self._loader.load_orders(target_day, platform="amazon")
            orders_raw += self._loader.load_orders(target_day, platform="tiktok")
            payments_raw = self._loader.load_payments(target_day, platform="erp")
            ad_spends_raw = self._loader.load_ad_spends(target_day, platform="google_ads")

            order_diffs = self._order_reconciler.reconcile(orders_raw, payments_raw)
            ad_diffs = self._ad_reconciler.reconcile(ad_spends_raw, orders_raw)
            all_diffs = order_diffs + ad_diffs

            save_diffs(all_diffs)
            await push_diff_alert(all_diffs, day=target_day)

            context = self._build_diff_context(all_diffs, target_day)
            reply = await self._chat(state, extra_context=context)
            return self._assistant_msg(reply)
        except Exception as e:
            logger.error(f"对账失败: {e}", exc_info=True)
            return self._assistant_msg(f"对账执行异常：{e}")

    async def _handle_query(self, state: EcomState, user_msg: str) -> dict[str, Any]:
        """查询运营数据 → SQLite → LLM 解读"""
        target_day = self._parse_day(user_msg)
        try:
            session = get_db_session()
            orders = session.query(SyncOrder).filter(
                SyncOrder.order_time >= target_day,
                SyncOrder.order_time < target_day + timedelta(days=1),
            ).all()
            ad_spends = session.query(SyncAdSpend).filter(
                SyncAdSpend.spend_date >= target_day,
                SyncAdSpend.spend_date < target_day + timedelta(days=1),
            ).all()
            session.close()

            if not orders and not ad_spends:
                return self._assistant_msg(f"{target_day} 暂无数据，请先触发同步。")

            total_sales = sum(o.amount for o in orders)
            total_ad_spend = sum(a.spend for a in ad_spends)
            platform_breakdown = {}
            for o in orders:
                platform_breakdown.setdefault(o.platform, 0)
                platform_breakdown[o.platform] += o.amount

            roas_str = f"{total_sales/total_ad_spend:.2f}" if total_ad_spend else "无广告花费"
            context = (
                f"【运营数据 - {target_day}】\n"
                f"总销售额：{total_sales:.2f}\n"
                f"总广告花费：{total_ad_spend:.2f}\n"
                f"整体 ROAS：{roas_str}\n"
                f"分平台销售：{json.dumps(platform_breakdown, ensure_ascii=False)}\n"
                f"订单数：{len(orders)}"
            )
            reply = await self._chat(state, extra_context=context)
            return self._assistant_msg(reply)
        except Exception as e:
            logger.error(f"查询失败: {e}", exc_info=True)
            return self._assistant_msg(f"查询异常：{e}")

    async def _handle_explain(self, state: EcomState, user_msg: str) -> dict[str, Any]:
        """查 diff 历史 → LLM 详细解释"""
        try:
            session = get_db_session()
            diffs = session.query(ReconcileDiffRecord).order_by(
                ReconcileDiffRecord.created_at.desc()
            ).limit(10).all()
            session.close()

            if not diffs:
                return self._assistant_msg("暂无对账异常记录。")

            lines = ["【最近对账异常】"]
            for d in diffs:
                lines.append(
                    f"- [{d.severity}] {d.platform} {d.diff_key}: "
                    f"{d.diff_type}（预期 {d.expected}，实际 {d.actual}）{d.detail}"
                )
            context = "\n".join(lines)
            reply = await self._chat(state, extra_context=context)
            return self._assistant_msg(reply)
        except Exception as e:
            logger.error(f"解释失败: {e}", exc_info=True)
            return self._assistant_msg(f"查询异常：{e}")

    @staticmethod
    def _parse_day(msg: str) -> date:
        """从消息解析日期，默认昨天"""
        return date.today() - timedelta(days=1)

    @staticmethod
    def _build_diff_context(diffs: list[ReconcileDiff], day: date) -> str:
        """构造 diff 上下文供 LLM 解读"""
        if not diffs:
            return f"【对账结果 - {day}】\n全部匹配，未发现异常。"
        high = [d for d in diffs if d.severity == "high"]
        medium = [d for d in diffs if d.severity == "medium"]
        lines = [
            f"【对账结果 - {day}】",
            f"共发现 {len(diffs)} 条差异（high {len(high)}，medium {len(medium)}）：",
        ]
        for d in diffs[:10]:
            lines.append(
                f"- [{d.severity}] {d.platform} {d.diff_key}: {d.diff_type}"
                f"（预期 {d.expected}，实际 {d.actual}，{d.detail.get('reason','')}）"
            )
        lines.append("请基于以上数据回答用户，给出具体平台、SKU、数值和建议。")
        return "\n".join(lines)
```

## Step 2: 测试（plan 代码，**按 BaseAgent 实际返回结构调整**）

`tests/test_sync_agent.py`:
```python
import pytest
from agents.同步Agent.sync_agent import SyncAgent
from core.sync_data.db import init_db


class FakeLLM:
    def __init__(self, responses=None):
        self.responses = responses or []
        self.calls = []
    async def chat(self, messages, **kwargs):
        self.calls.append(messages)
        return self.responses.pop(0) if self.responses else "mock reply"


@pytest.fixture(autouse=True)
def _init_db(tmp_path):
    init_db(str(tmp_path / "test.db"))


async def test_sync_agent_trigger_no_diff():
    """触发对账无 diff → LLM 解读「全部匹配」"""
    llm = FakeLLM(responses=["对账完成，全部匹配"])
    agent = SyncAgent(llm=llm)
    state = {"messages":[{"role":"user","content":"跑一下昨天对账"}], "session_id":"s1"}
    result = await agent.run(state)
    assert "对账完成" in result["messages"][0]["content"]


async def test_sync_agent_query_no_data():
    """查询无数据 → 提示触发同步"""
    llm = FakeLLM()
    agent = SyncAgent(llm=llm)
    state = {"messages":[{"role":"user","content":"昨天销售额多少"}], "session_id":"s1"}
    result = await agent.run(state)
    assert "暂无数据" in result["messages"][0]["content"]


async def test_sync_agent_explain_no_diff():
    """解释无记录 → 提示无异常"""
    llm = FakeLLM()
    agent = SyncAgent(llm=llm)
    state = {"messages":[{"role":"user","content":"刚才那个异常给我看看"}], "session_id":"s1"}
    result = await agent.run(state)
    assert "暂无" in result["messages"][0]["content"]
```

## 报告要求

完成后写报告到 `.superpowers/sdd/task-5-report.md`，特别要写明：
1. 读 BaseAgent 发现的接口差异（plan 用了哪些方法，实际 BaseAgent 提供哪些，哪些需要适配）
2. 实际创建的文件列表
3. 测试命令 + 输出（3 个测试全过的摘要）
4. commit hash
5. 自我审查发现（如有）
6. 状态

返回给我时只给：状态、commit hash、一行测试摘要、concerns（如有）。

## 特别注意

- **先读 BaseAgent 确认接口**：`_last_user_message` / `_call_tool` / `_chat` / `_assistant_msg` / `system_prompt` / `name` 这些是否存在、签名是否一致
- **如果 plan 用了不存在的方法**：标 NEEDS_CONTEXT，说明缺什么方法，让我决定怎么加（可能要在 BaseAgent 里加，或 SyncAgent 里自己实现）
- **测试要全过才能 commit**
- **commit message**：`feat(sync): Task5 add SyncAgent with trigger/query/explain`
- **如果 FakeLLM 的 `chat` 签名跟实际 LLM 接口不一致**：按实际 LLM 接口调整 FakeLLM
