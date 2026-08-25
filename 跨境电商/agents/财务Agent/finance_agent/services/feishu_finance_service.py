"""
财务飞书通知服务
────────────────────────────────────────
向财务通知群发送：
  1. 财务复核通知（含AI分析 + 通过/驳回按钮 + @财务主管）
  2. 财务复核通过通知（含拨款单号）
  3. 财务复核驳回通知
"""
import httpx
import logging
import json
import time
from typing import Dict, Any, Optional

from finance_agent.core.config import finance_config

logger = logging.getLogger("feishu_finance")


class FeishuFinanceService:

    def __init__(self):
        # tenant_access_token 缓存
        self._token: Optional[str] = None
        self._token_expire: float = 0

    @property
    def use_app_api(self) -> bool:
        """是否启用应用 API 发送（需要 app_id + app_secret + chat_id）"""
        return bool(
            finance_config.feishu_finance_app_id
            and finance_config.feishu_finance_app_secret
            and finance_config.feishu_finance_chat_id
        )

    async def _get_tenant_access_token(self) -> str:
        """获取企业自建应用的 tenant_access_token（带缓存）"""
        now = time.time()
        if self._token and now < self._token_expire - 300:
            return self._token
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
                json={
                    "app_id": finance_config.feishu_finance_app_id,
                    "app_secret": finance_config.feishu_finance_app_secret,
                },
            )
            data = resp.json()
            if data.get("code") != 0:
                raise RuntimeError(f"获取 tenant_access_token 失败: {data}")
            self._token = data["tenant_access_token"]
            self._token_expire = now + data.get("expire", 7200)
            return self._token

    async def _send_card(self, card: dict) -> dict:
        """发送飞书卡片消息：优先企业自建应用 API（卡片交互回调必需），未配置则回退群机器人 Webhook"""
        try:
            if self.use_app_api:
                # ── 应用 API 发送 ──
                token = await self._get_tenant_access_token()
                msg_type = card.get("msg_type", "interactive")
                content = json.dumps(card.get("card", card), ensure_ascii=False)
                async with httpx.AsyncClient(timeout=10) as client:
                    resp = await client.post(
                        "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=chat_id",
                        json={
                            "receive_id": finance_config.feishu_finance_chat_id,
                            "msg_type": msg_type,
                            "content": content,
                        },
                        headers={
                            "Authorization": f"Bearer {token}",
                            "Content-Type": "application/json",
                        },
                    )
                    result = resp.json()
                    if result.get("code") == 0:
                        logger.info("[财务飞书] 应用API卡片发送成功")
                        return {"code": 200, "msg": "发送成功", "data": result}
                    logger.error(f"[财务飞书] 应用API发送失败: {result}")
                    return {"code": resp.status_code, "msg": result.get("msg", resp.text[:200])}
            else:
                # ── 群机器人 Webhook 发送 ──
                webhook_url = finance_config.feishu_finance_webhook
                if not webhook_url:
                    logger.warning("[财务飞书] Webhook URL 未配置")
                    return {"code": 500, "msg": "Webhook URL 未配置"}
                async with httpx.AsyncClient(timeout=10) as client:
                    resp = await client.post(webhook_url, json=card)
                    if resp.status_code == 200:
                        return {"code": 200, "msg": "发送成功"}
                    return {"code": resp.status_code, "msg": resp.text[:200]}
        except Exception as e:
            logger.error(f"[财务飞书] 发送失败: {e}")
            return {"code": 500, "msg": str(e)}

    async def send_finance_review_card(
        self,
        review_id: str,
        items: list,
        total_cost: float,
        total_qty: int,
        budget_result: dict,
        approver: str,
    ) -> dict:
        """
        发送财务复核通知卡片
        包含：采购明细 + 预算校验 + AI分析 + @财务主管 + 通过/驳回按钮
        """
        # 构建采购明细
        item_lines = []
        for item in items[:5]:
            name = item.get("sku_name", item.get("name", item.get("sku", "")))
            qty = item.get("human_modified_qty") or item.get("ai_suggested_qty", 0)
            cost = float(item.get("unit_cost", 0)) * qty
            item_lines.append(f"▸ {name} × {qty} = ¥{cost:,.2f}")
        if len(items) > 5:
            item_lines.append(f"... 共{len(items)} 项")

        # 预算信息
        budget_msg = budget_result.get("message", "") if budget_result else "预算数据未提供"
        passed = budget_result.get("passed", True) if budget_result else True
        usage_pct = budget_result.get("usage_pct", 0) if budget_result else 0

        # AI 分析信息
        ai = budget_result.get("ai_analysis", {}) if budget_result else {}
        risk_level = ai.get("risk_level", "unknown")
        risk_emoji = {"low": "🟢", "medium": "🟡", "high": "🟠", "critical": "🔴"}.get(risk_level, "⚪")
        risk_summary = ai.get("risk_summary", "无AI分析")
        conclusion = ai.get("conclusion", "")
        suggestions = ai.get("suggestions", [])

        # AI 维度评分
        analysis_lines = []
        for a in ai.get("analysis", []):
            dim = a.get("dimension", "")
            score = a.get("score", 0)
            analysis_lines.append(f"  {dim}: {score}分")

        # @财务主管
        manager_id = finance_config.feishu_finance_manager_id
        at_text = f'<at id="{manager_id}"></at>' if manager_id else ""

        # 预算状态标题
        status_emoji = "✅" if passed else "⚠️"
        status_text = "预算充足" if passed else "预算不足"

        card = {
            "msg_type": "interactive",
            "card": {
                "header": {
                    "title": {"tag": "plain_text", "content": f"💰 财务复核待处理 - {review_id}"},
                    "template": "orange" if passed else "red"
                },
                "elements": [
                    # @提醒
                    {"tag": "div", "text": {"tag": "lark_md", "content": f"{at_text} 采购主管审核已通过，采购单已生成，等待财务主管复核"}},
                    {"tag": "hr"},
                    # 基本信息
                    {"tag": "div", "text": {"tag": "lark_md", "content": f"**采购主管：** {approver}\n**复核人：** 财务主管\n**审核单号：** {review_id}\n**状态：** 待财务复核"}},
                    {"tag": "hr"},
                    # 采购明细
                    {"tag": "div", "text": {"tag": "lark_md", "content": f"**📝 采购明细：**\n" + "\n".join(item_lines)}},
                    {"tag": "div", "text": {"tag": "lark_md", "content": f"**总金额：** ¥{total_cost:,.2f} | **总数量：** {total_qty} 件"}},
                    {"tag": "hr"},
                    # 预算校验
                    {"tag": "div", "text": {"tag": "lark_md", "content": f"**{status_emoji} 预算校验（{status_text}）：**\n{budget_msg}"}},
                    {"tag": "hr"},
                    # AI 分析
                    {"tag": "div", "text": {"tag": "lark_md", "content": f"**🤖 AI 财务分析：** {risk_emoji} 风险等级: {risk_level}\n{risk_summary}"}},
                    {"tag": "div", "text": {"tag": "lark_md", "content": "**评分：**\n" + "\n".join(analysis_lines) if analysis_lines else "暂无评分"}},
                    {"tag": "div", "text": {"tag": "lark_md", "content": f"**AI建议：** {conclusion}" + ("\n" + "\n".join(f"▸ {s}" for s in suggestions) if suggestions else "")}},
                    {"tag": "hr"},
                    # 操作按钮
                    {
                        "tag": "action",
                        "actions": [
                            {
                                "tag": "button",
                                "text": {"tag": "plain_text", "content": "✅ 复核通过"},
                                "type": "primary",
                                "value": {"action": "finance_review", "review_id": review_id, "status": "approved", "reviewer": "财务主管"}
                            },
                            {
                                "tag": "button",
                                "text": {"tag": "plain_text", "content": "❌ 驳回"},
                                "type": "danger",
                                "value": {"action": "finance_review", "review_id": review_id, "status": "rejected", "reviewer": "财务主管"}
                            }
                        ]
                    }
                ]
            }
        }

        return await self._send_card(card)

    async def send_payment_complete_card(
        self, review_id: str, payment_id: str, amount: float
    ) -> dict:
        """拨款完成通知"""
        card = {
            "msg_type": "interactive",
            "card": {
                "header": {
                    "title": {"tag": "plain_text", "content": f"✅ 财务复核已通过 - {review_id}"},
                    "template": "green"
                },
                "elements": [
                    {"tag": "div", "text": {"tag": "lark_md", "content": f"**复核结果：** 财务主管已复核通过\n**审核单号：** {review_id}\n**拨款单号：** {payment_id}\n**金额：** ¥{amount:,.2f}\n**状态：** 已拨款并归档"}},
                ]
            }
        }
        return await self._send_card(card)

    async def send_reject_notify_card(
        self, review_id: str, reviewer: str, reason: str
    ) -> dict:
        """财务驳回通知"""
        card = {
            "msg_type": "interactive",
            "card": {
                "header": {
                    "title": {"tag": "plain_text", "content": f"❌ 财务复核已驳回 - {review_id}"},
                    "template": "red"
                },
                "elements": [
                    {"tag": "div", "text": {"tag": "lark_md", "content": f"**复核结果：** 财务主管已驳回\n**审核单号：** {review_id}\n**复核人：** {reviewer}\n**驳回原因：** {reason or '无'}"}},
                ]
            }
        }
        return await self._send_card(card)


feishu_finance_service = FeishuFinanceService()
