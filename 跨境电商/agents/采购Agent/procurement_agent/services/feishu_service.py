"""
飞书机器人通知服务
────────────────────────────────────────
通过飞书群机器人 Webhook 发送采购审批通知。

支持富文本消息卡片，包含 AI 结构化建议和明细数据。
"""

import hashlib
import hmac
import base64
import time
import json
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

import httpx
import os as _os

from config.config import feishu_config

logger = logging.getLogger("feishu_service")

# 公网后端地址（Cloudflare Tunnel），用于卡片里 Excel 下载链接等
PUBLIC_BACKEND_URL = _os.getenv("PUBLIC_BACKEND_URL", "http://localhost:9004")


class FeishuService:
    """飞书通知服务：优先用企业自建应用 API 发卡片（卡片交互回调必需），未配置应用则回退群机器人 Webhook"""

    def __init__(self):
        # tenant_access_token 缓存（有效期约2小时，提前5分钟刷新）
        self._token: Optional[str] = None
        self._token_expire: float = 0

    @property
    def webhook_url(self):
        return feishu_config.WEBHOOK_URL

    @property
    def webhook_secret(self):
        return feishu_config.WEBHOOK_SECRET

    @property
    def manager_id(self):
        return feishu_config.MANAGER_ID

    @property
    def app_id(self):
        return feishu_config.APP_ID

    @property
    def app_secret(self):
        return feishu_config.APP_SECRET

    @property
    def chat_id(self):
        return feishu_config.CHAT_ID

    @property
    def use_app_api(self) -> bool:
        """是否启用应用 API 发送（需要 app_id + app_secret + chat_id）"""
        return bool(self.app_id and self.app_secret and self.chat_id)

    async def _get_tenant_access_token(self) -> str:
        """获取企业自建应用的 tenant_access_token（带缓存）"""
        now = time.time()
        if self._token and now < self._token_expire - 300:
            return self._token
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
                json={"app_id": self.app_id, "app_secret": self.app_secret},
            )
            data = resp.json()
            if data.get("code") != 0:
                raise RuntimeError(f"获取 tenant_access_token 失败: {data}")
            self._token = data["tenant_access_token"]
            self._token_expire = now + data.get("expire", 7200)
            return self._token

    def _gen_sign(self, timestamp: str) -> str:
        """生成飞书 Webhook 签名（如果配置了 secret）"""
        if not self.webhook_secret:
            return ""
        string_to_sign = f"{timestamp}\n{self.webhook_secret}"
        hmac_code = hmac.new(
            string_to_sign.encode("utf-8"), digestmod=hashlib.sha256
        ).digest()
        return base64.b64encode(hmac_code).decode("utf-8")

    def _build_base_payload(self) -> dict:
        """构建基础 payload（含签名）"""
        payload = {}
        if self.webhook_secret:
            timestamp = str(int(time.time()))
            payload["timestamp"] = timestamp
            payload["sign"] = self._gen_sign(timestamp)
        return payload

    async def send_text(self, text: str) -> dict:
        """发送纯文本消息"""
        if not self.use_app_api and not self.webhook_url:
            logger.warning("[飞书] 应用凭据与 Webhook URL 均未配置，跳过发送")
            return {"code": 0, "msg": "应用凭据与 Webhook URL 均未配置"}

        payload = self._build_base_payload()
        payload.update({
            "msg_type": "text",
            "content": {"text": text}
        })

        return await self._post(payload)

    async def send_procurement_card(
        self,
        review_id: str,
        status: str,
        approver: str,
        items: List[Dict[str, Any]],
        total_qty: int,
        comment: str = "",
        trigger_type: str = "manual",
        excel_download_url: str = "",
        budget_check_result: dict = None
    ) -> dict:
        """
        发送采购审批结果卡片消息

        消息内容包含：
        1. 审批结果概览
        2. AI 结构化建议（品类分析、紧急预警）
        3. 采购明细表 + Excel下载
        4. 查看详情 / 下载Excel
        """
        if not self.use_app_api and not self.webhook_url:
            logger.warning("[飞书] 应用凭据与 Webhook URL 均未配置，跳过发送")
            return {"code": 0, "msg": "应用凭据与 Webhook URL 均未配置，请配置 FEISHU_APP_ID/FEISHU_CHAT_ID 或 FEISHU_WEBHOOK_URL"}

        # ── 生成 AI 结构化分析 ──
        category_summary = self._analyze_categories(items)
        urgent_items = [
            i for i in items
            if i.get("current_stock") and i.get("daily_sales_avg")
            and i["daily_sales_avg"] > 0
            and i["current_stock"] / i["daily_sales_avg"] < 3
        ]
        risk_items = [
            i for i in items
            if i.get("current_stock") and i.get("daily_sales_avg")
            and i["daily_sales_avg"] > 0
            and i["current_stock"] / i["daily_sales_avg"] > 20
        ]

        status_emoji = "✅" if status == "approved" else "❌"
        status_text = "已通过" if status == "approved" else "已拒绝"
        trigger_text = "手动触发" if trigger_type == "manual" else "定时触发"
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # ── 构建飞书消息卡片 ──
        elements = []

        # 1. 审批结果
        elements.append({
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": (
                    f"{status_emoji} **审批结果：{status_text}**\n"
                    f"审核人：**{approver}** | 触发方式：{trigger_text}\n"
                    f"审核单号：`{review_id}` | 时间：{now}\n"
                    f"**财务复核：** 采购单已生成，等待财务主管复核"
                )
            }
        })

        if status == "approved":
            elements.append({"tag": "hr"})

            # 2. 核心指标
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": (
                        f"**📳 采购概览**\n"
                        f"总采购量：**{total_qty:,}** 件 | "
                        f"涉及 SKU：**{len(items)}** 个 | "
                        f"覆盖品类：**{len(category_summary)}** 个"
                    )
                }
            })

            # 3. 品类优先级分析
            if category_summary:
                cat_lines = ["**🗂 品类采购优先级**"]
                for idx, cat in enumerate(category_summary):
                    priority = ["🔴", "🟠", "🟡", "⚪"][min(idx, 3)]
                    cat_lines.append(
                        f"{priority} **{cat['name']}** → "
                        f"{cat['count']}个SKU，采购{cat['qty']:,}件（占{cat['pct']}%），"
                        f"平均可售 {cat['avg_days']}天"
                    )
                elements.append({
                    "tag": "div",
                    "text": {"tag": "lark_md", "content": "\n".join(cat_lines)}
                })

            # 4. 紧急补货预警
            if urgent_items:
                urgent_lines = [f"**🚨 紧急补货（{len(urgent_items)}个商品可售不足3天）**"]
                for u in urgent_items[:5]:  # 最多显示5个
                    days = round(u["current_stock"] / u["daily_sales_avg"], 1) if u["daily_sales_avg"] > 0 else 0
                    final_qty = u.get("human_modified_qty") or u.get("ai_suggested_qty", 0)
                    urgent_lines.append(
                        f"▸ **{u.get('sku_name', u.get('sku', ''))}** → "
                        f"库存{u['current_stock']}件，可售{days}天，补货{final_qty}件"
                    )
                if len(urgent_items) > 5:
                    urgent_lines.append(f"... 等共 {len(urgent_items)} 个紧急SKU")
                elements.append({
                    "tag": "div",
                    "text": {"tag": "lark_md", "content": "\n".join(urgent_lines)}
                })

            # 5. 库存冗余提示
            if risk_items:
                risk_lines = [f"**⚠️ 库存冗余提示（{len(risk_items)}个商品可售超20天）**"]
                for r in risk_items[:3]:
                    days = round(r["current_stock"] / r["daily_sales_avg"], 1)
                    risk_lines.append(
                        f"▸ {r.get('sku_name', r.get('sku', ''))} → 可售{days}天，建议观察动销"
                    )
                elements.append({
                    "tag": "div",
                    "text": {"tag": "lark_md", "content": "\n".join(risk_lines)}
                })

            elements.append({"tag": "hr"})

            # 6. 明细表（简略） + Excel 下载
            detail_lines = ["**📑 采购明细**"]
            for item in items[:8]:  # 最多显示8行
                final_qty = item.get("human_modified_qty") or item.get("ai_suggested_qty", 0)
                detail_lines.append(
                    f"`{item.get('sku', '')}` {item.get('sku_name', '')} → **{final_qty}** 件"
                )
            if len(items) > 8:
                detail_lines.append(f"... 共{len(items)} 个SKU")

            if excel_download_url:
                detail_lines.append(f"\n📎 [📥 下载完整采购单 Excel]({excel_download_url})")

            elements.append({
                "tag": "div",
                "text": {"tag": "lark_md", "content": "\n".join(detail_lines)}
            })

            # 6.5 预算校验结果
            if budget_check_result:
                budget_passed = budget_check_result.get("passed", False)
                budget_msg = budget_check_result.get("message", "")
                budget_icon = "✅" if budget_passed else "⚠️"
                elements.append({
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": f"{budget_icon} **财务预算校验：**{budget_msg}"
                    }
                })

        # 7. 审批意见
        if comment:
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f"**💬 审批意见：**{comment}"
                }
            })

        # 8. @采购主管提醒
        if self.manager_id:
            reminder = "采购审核已通过，采购单已生成并进入财务复核" if status == "approved" else "采购审核已拒绝，请及时查看原因"
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f'<at id="{self.manager_id}"></at> {reminder}'
                }
            })

        # 9. 交互按钮区（企业自建应用 → 卡片交互回调；配置了卡片回调地址后按钮可点）
        if status == "approved":
            detail_url = f"{PUBLIC_BACKEND_URL}/api/v1/procurement/review/detail-page?review_id={review_id}"
            actions = [
                {
                    "tag": "button",
                    "text": {"tag": "plain_text", "content": "📝 查看采购详情"},
                    "type": "default",
                    "url": detail_url
                }
            ]
            if excel_download_url:
                actions.append({
                    "tag": "button",
                    "text": {"tag": "plain_text", "content": "📥 下载 Excel"},
                    "type": "default",
                    "url": excel_download_url
                })
            elements.append({
                "tag": "action",
                "actions": actions
            })

        # 构建卡片
        card = {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {
                    "tag": "plain_text",
                    "content": f"{'✅ 采购审核已通过' if status == 'approved' else '❌ 采购审核已拒绝'} - {review_id}"
                },
                "template": "green" if status == "approved" else "red"
            },
            "elements": elements
        }

        payload = self._build_base_payload()
        payload.update({
            "msg_type": "interactive",
            "card": card
        })

        result = await self._post(payload)

        # 记录日志
        logger.info(f"[飞书] 采购通知已发送: review_id={review_id}, status={status}")
        return result

    def _analyze_categories(self, items: List[Dict]) -> List[Dict]:
        """按品类分析汇总"""
        cat_map = {}
        total_qty = 0

        for item in items:
            cat = item.get("category", "未分类")
            if cat not in cat_map:
                cat_map[cat] = {"name": cat, "count": 0, "qty": 0, "days_sum": 0}

            final_qty = item.get("human_modified_qty") or item.get("ai_suggested_qty", 0)
            cat_map[cat]["count"] += 1
            cat_map[cat]["qty"] += final_qty
            total_qty += final_qty

            if item.get("current_stock") and item.get("daily_sales_avg") and item["daily_sales_avg"] > 0:
                cat_map[cat]["days_sum"] += item["current_stock"] / item["daily_sales_avg"]

        result = []
        for cat in cat_map.values():
            cat["avg_days"] = round(cat["days_sum"] / cat["count"], 1) if cat["count"] > 0 else 0
            cat["pct"] = round(cat["qty"] / total_qty * 100) if total_qty > 0 else 0
            result.append(cat)

        result.sort(key=lambda x: x["pct"], reverse=True)
        return result

    async def _post(self, payload: dict) -> dict:
        """发送消息：优先企业自建应用 API（卡片交互回调必需），未配置应用则回退群机器人 Webhook"""
        try:
            if self.use_app_api:
                # ── 应用 API 发送（im/v1/messages）──
                token = await self._get_tenant_access_token()
                msg_type = payload.get("msg_type", "text")
                # webhook 格式 → 应用 API 格式
                if msg_type == "interactive":
                    content = json.dumps(payload.get("card", {}), ensure_ascii=False)
                elif msg_type == "text":
                    content = json.dumps(payload.get("content", {"text": ""}), ensure_ascii=False)
                else:
                    content = json.dumps(payload, ensure_ascii=False)
                api_payload = {
                    "receive_id": self.chat_id,
                    "msg_type": msg_type,
                    "content": content,
                }
                async with httpx.AsyncClient(timeout=10) as client:
                    resp = await client.post(
                        "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=chat_id",
                        json=api_payload,
                        headers={
                            "Authorization": f"Bearer {token}",
                            "Content-Type": "application/json",
                        },
                    )
                    result = resp.json()
                    if result.get("code") == 0:
                        logger.info("[飞书] 应用API消息发送成功")
                        return {"code": 200, "msg": "发送成功", "data": result}
                    logger.error(f"[飞书] 应用API发送失败: {result}")
                    return {"code": resp.status_code, "msg": result.get("msg", "发送失败"), "data": result}
            else:
                # ── 群机器人 Webhook 发送 ──
                if not self.webhook_url:
                    logger.warning("[飞书] Webhook URL 未配置，跳过发送")
                    return {"code": 0, "msg": "Webhook URL 未配置"}
                async with httpx.AsyncClient(timeout=10) as client:
                    resp = await client.post(
                        self.webhook_url,
                        json=payload,
                        headers={"Content-Type": "application/json"},
                    )
                    result = resp.json()
                    if result.get("code") == 0 or result.get("StatusCode") == 0:
                        logger.info("[飞书] 消息发送成功")
                        return {"code": 200, "msg": "发送成功", "data": result}
                    logger.error(f"[飞书] 发送失败: {result}")
                    return {"code": resp.status_code, "msg": result.get("msg", "发送失败"), "data": result}
        except Exception as e:
            logger.error(f"[飞书] 发送异常: {e}")
            return {"code": 500, "msg": f"发送异常: {str(e)}"}


# 全局实例
feishu_service = FeishuService()
