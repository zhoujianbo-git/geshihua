"""SyncAgent：跨境数据同步 + 对账 + 解读

3 类能力（用 _resolve_action 推断）：
- 触发型：「跑一下昨天对账」→ n8n 采集 → 立即安抚语 → 异步推送真实结果
- 查询型：「昨天 Amazon 销售额」→ 查 SQLite → LLM 翔实回答
- 解释型：「刚才那个异常给我看看」→ 查 diff 历史 → LLM 详细解释

多轮承接优化：
    _resolve_action 用 3 级优先级推断本轮 action：
    1. LLM 显式给出（router 走全意图识别时 sync_action）
    2. 承接推断：上一轮 action + 本轮关键词
    3. 兜底 query
    每个 handler 末尾把 last_sync_action 写入 metadata，供下轮承接用。
"""
from __future__ import annotations
import json
import re
from datetime import date, datetime, timedelta
from typing import Any, Optional

from agents.base_agent import BaseAgent
from config.log_config import get_logger
from core.exceptions import MCPToolError, ToolError
from core.human_in_loop import HumanInLoop, default_hil
from business.reconcile.ad_roas import AdRoasReconciler
from business.reconcile.order_vs_payment import OrderVsPaymentReconciler
from core.state_schema import EcomState
from feishu_sdk import push_sync_report, save_diffs
from business.sync_data.db import get_db_session
from business.sync_data.loader import MockDataLoader
from business.sync_data.models import SyncOrder, SyncAdSpend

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
            "- 用户问“销售额最高的前 N 条/前 N 单”时，优先按【最高销售额明细】逐条回答\n"
        )

    async def run(self, state: EcomState) -> dict[str, Any]:
        user_msg = self._last_user_message(state)

        # action 推断（3 级优先级：LLM 显式 > 承接推断 > 兜底 query）
        action = self._resolve_action(state, user_msg)

        if action == "trigger":
            return await self._handle_trigger(state, user_msg)
        return await self._handle_query(state, user_msg)

    def _resolve_action(self, state: EcomState, user_msg: str) -> str:
        """3 级优先级推断 sync_action

        1. LLM 显式给出（router 走全意图识别 → intent_extract.sync_action）
        2. 承接推断：上一轮 last_sync_action + 本轮关键词
        3. 兜底 query
        """
        metadata = state.get("metadata") or {}
        extract = metadata.get("intent_extract") or {}

        # 1. LLM 显式给出
        explicit = extract.get("sync_action")
        if explicit in ("trigger", "query"):
            return explicit

        # 2. 承接推断：基于上一轮 action + 本轮关键词
        last_action = metadata.get("last_sync_action")
        if last_action == "query":
            # 上一轮查询，本轮含日期/SKU/平台 → 继续 query
            if any(w in user_msg for w in (
                "SKU", "sku", "amazon", "tiktok", "erp", "google",
                "昨天", "今天", "上周", "前天", "销售", "ROAS", "广告",
            )):
                return "query"

        # 3. 兜底
        return "query"

    async def _handle_trigger(self, state: EcomState, user_msg: str) -> dict[str, Any]:
        """触发对账流程：调 n8n 采集 → 立即返回安抚语 → 回调到达后异步推送真实结果

        新版流程：
        1. 从 state.metadata 取 dialog.py 写入的 dialog_channel（HTTP 路径无则默认 http）
        2. hil.pause 创建 intervention，把 channel + target_day + session_id 塞 context
        3. 调 n8n.trigger_workflow 触发真实数据采集（失败不 fall back mock，让用户感知错误重试）
        4. 立即返回安抚语 "正在同步，请稍等..."
        5. n8n 跑完后回调 /api/n8n/callback，由 callback 分支跑对账 + LLM 解读
           + 按 dialog_channel 推送真实结果给原对话窗口
        """
        target_day = self._resolve_day(state, user_msg)
        session_id = state.get("session_id", "")

        # 提取对话通道信息（dialog.py 在 _process_message 写入）
        # HTTP /api/chat 路径无 dialog_channel，默认 http（callback 仅写 metadata，不主动推送）
        metadata = state.get("metadata") or {}
        dialog_channel = metadata.get("dialog_channel") or {"channel": "http"}

        # MCP 未配置时无法调 n8n 工作流，直接返回提示（不进 try 块）
        if self.mcp is None:
            metadata["last_sync_action"] = "trigger"  # 仍记录意图供下轮承接
            return {**self._assistant_msg(
                "同步功能未启用（MCP 未配置），无法触发数据采集。"
            ), "metadata": metadata}

        try:
            # 创建人工介入请求，把通道信息 + target_day 塞进 context
            # n8n 回调到达时 callback_api 会从 context 取出这些字段做异步推送
            intervention = self.hil.pause(
                session_id,
                f"数据同步对账: {target_day}",
                context={
                    "target_day": target_day.isoformat(),
                    "dialog_channel": dialog_channel,
                    "session_id": session_id,
                    "user_id": state.get("user_id", ""),
                },
            )

            # 调 n8n.trigger_workflow 触发真实数据采集
            # 失败不 fall back mock（原 mock fallback 已废弃），让用户感知错误重试
            await self._call_tool("n8n.trigger_workflow", {
                "workflow_id": SYNC_WORKFLOW_ID,
                "payload": {
                    "target_day": target_day.isoformat(),
                    "thread_id": session_id,
                    "intervention_id": intervention.id,
                },
                "thread_id": session_id,
            })

            # 立即返回安抚语，n8n 回调到达后由 n8n_callback_api 异步推送真实结果
            reply = (
                f"正在同步 {target_day} 的对账数据，预计 30 秒内完成。\n"
                f"采集完成后我会主动把对账结果推送给您。"
            )
            logger.info(
                f"sync_triggered intervention_id={intervention.id} "
                f"target_day={target_day} channel={dialog_channel.get('channel')}"
            )
            # 记录 last_sync_action 供下轮承接推断
            metadata = state.get("metadata") or {}
            metadata["last_sync_action"] = "trigger"
            return {**self._assistant_msg(reply), "metadata": metadata}
        except Exception as e:
            logger.error(f"触发同步失败: {e}", exc_info=True)
            return self._assistant_msg(f"同步触发失败，请稍后重试：{e}")

    async def _handle_query(self, state: EcomState, user_msg: str) -> dict[str, Any]:
        """查询运营数据 → SQLite → LLM 解读"""
        target_day = self._resolve_day(state, user_msg)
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
                metadata = state.get("metadata") or {}
                metadata["last_sync_action"] = "query"
                return {**self._assistant_msg(
                    f"{target_day} 暂无数据，请先触发同步。"
                ), "metadata": metadata}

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
                f"订单数：{len(orders)}\n"
                f"{self._top_sales_context(orders, user_msg)}"
            )
            reply = await self._chat(state, extra_context=context)
            # 记录 last_sync_action 供下轮承接推断
            metadata = state.get("metadata") or {}
            metadata["last_sync_action"] = "query"
            return {**self._assistant_msg(reply), "metadata": metadata}
        except Exception as e:
            logger.error(f"查询失败: {e}", exc_info=True)
            return self._assistant_msg(f"查询异常：{e}")

    @staticmethod
    def _parse_day(msg: str) -> date:
        """从消息解析日期，默认昨天（LLM 未给出 target_day 时的兜底）"""
        return date.today() - timedelta(days=1)

    @staticmethod
    def _parse_top_limit(msg: str) -> Optional[int]:
        """从“前五条 / 前 3 条 / top 5 / 最高”等措辞解析条数"""
        if not msg:
            return None
        m = re.search(r"(?:前|top)\s*(\d+)", msg, re.IGNORECASE)
        if m:
            return int(m.group(1))
        if "前五" in msg or "五条" in msg:
            return 5
        if "前一条" in msg or "最高的一条" in msg:
            return 1
        if any(w in msg for w in ("最高", "排行", "top")):
            return 5
        return None

    def _top_sales_context(self, orders: list[SyncOrder], user_msg: str) -> str:
        """当用户询问销售额排名时，按订单金额倒序提供前 N 条结构化明细"""
        limit = self._parse_top_limit(user_msg)
        if limit is None or not orders:
            return ""
        top_orders = sorted(orders, key=lambda o: o.amount, reverse=True)[:limit]
        rows = [
            {
                "platform": o.platform,
                "platform_order_id": o.platform_order_id,
                "sku": o.sku,
                "qty": o.qty,
                "amount": round(float(o.amount), 2),
                "currency": o.currency,
                "order_time": o.order_time.isoformat() if o.order_time else "",
            }
            for o in top_orders
        ]
        return f"最高销售额明细（前{limit}条）：{json.dumps(rows, ensure_ascii=False)}"

    def _resolve_day(self, state: EcomState, user_msg: str) -> date:
        """目标日期：优先 LLM 解析的 target_day（metadata.intent_extract），否则兜底昨天"""
        extract = (state.get("metadata") or {}).get("intent_extract") or {}
        raw = extract.get("target_day")
        if raw:
            try:
                return datetime.strptime(raw, "%Y-%m-%d").date()
            except ValueError:
                logger.warning("LLM target_day 格式非法: %r，回退昨天", raw)
        return self._parse_day(user_msg)
