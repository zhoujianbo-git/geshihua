"""
Beauty OEM/ODM custom project workflow API.

Used by frontend demo buttons, n8n HTTP nodes, Feishu approval cards and manual tests.
"""

from __future__ import annotations

import os
import json
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from procurement_agent.services.custom_trade_service import custom_trade_service
from procurement_agent.services.feishu_service import feishu_service
from procurement_agent.core.config import CUSTOM_TRADE_FLOW_LOG_FILE


router = APIRouter(prefix="/api/v1/custom-trade", tags=["Beauty OEM ODM Custom Workflow"])

PROCESS_REVIEW_WEBHOOK_URL = os.getenv(
    "FEISHU_PROCESS_REVIEW_WEBHOOK_URL",
    "https://open.feishu.cn/open-apis/bot/v2/hook/xxxxxxxx",
)
SALES_REVIEW_WEBHOOK_URL = os.getenv(
    "FEISHU_SALES_REVIEW_WEBHOOK_URL",
    "https://open.feishu.cn/open-apis/bot/v2/hook/xxxxxxxx",
)
PUBLIC_BACKEND_URL = os.getenv("PUBLIC_BACKEND_URL", "http://127.0.0.1:9004")


class InquiryPayload(BaseModel):
    platform: str = "Alibaba"
    customer_name: str = ""
    country: str = ""
    email: str = ""
    message: str = ""
    quantity: Optional[int] = None
    spec: str = ""
    deadline: str = ""
    budget: str = ""
    attachments: List[str] = []


class ProjectPayload(BaseModel):
    inquiry: Dict[str, Any]


class AssignPayload(BaseModel):
    project_id: Optional[str] = None
    country: str = ""
    product_category: str = ""
    sales_hint: str = ""


class NotifyPayload(BaseModel):
    project_id: str
    owner: Optional[Dict[str, Any]] = None


class BomPayload(BaseModel):
    project_id: str
    operator: str = "AI Agent"


class BomApprovalPayload(BaseModel):
    project_id: str
    approved: bool
    reviewer: str = "process_manager"
    comment: str = ""


class StatusPayload(BaseModel):
    project_id: str
    status: str
    operator: str = "system"
    comment: str = ""
    payload: Dict[str, Any] = {}


def _pick_first(payload: Dict[str, Any], *keys: str, default: Any = "") -> Any:
    for key in keys:
        value = payload.get(key)
        if value not in (None, ""):
            return value
    return default


def normalize_alibaba_inquiry(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Map common Alibaba/RFQ/browser-automation fields into our inquiry schema."""
    raw_message = _pick_first(
        payload,
        "message",
        "content",
        "inquiry_content",
        "rfq_content",
        "product_description",
        "detail",
        default="",
    )
    subject = _pick_first(payload, "subject", "title", "product_name", "rfq_title", default="")
    message = f"{subject}\n{raw_message}".strip() if subject else str(raw_message or "")

    attachments = _pick_first(payload, "attachments", "attachment_urls", "files", default=[])
    if isinstance(attachments, str):
        attachments = [item.strip() for item in attachments.split(",") if item.strip()]
    if not isinstance(attachments, list):
        attachments = []

    quantity = _pick_first(payload, "quantity", "qty", "order_quantity", "moq", default=None)
    try:
        quantity = int(quantity) if quantity not in (None, "") else None
    except (TypeError, ValueError):
        quantity = None

    return {
        "platform": "Alibaba",
        "customer_name": _pick_first(payload, "customer_name", "buyer_name", "buyerName", "company_name", "companyName"),
        "country": _pick_first(payload, "country", "buyer_country", "buyerCountry", "region"),
        "email": _pick_first(payload, "email", "buyer_email", "buyerEmail"),
        "message": message,
        "quantity": quantity,
        "spec": _pick_first(payload, "spec", "specification", "size", "volume"),
        "deadline": _pick_first(payload, "deadline", "delivery_deadline", "expected_delivery"),
        "budget": _pick_first(payload, "budget", "target_price", "targetPrice", "price_range"),
        "attachments": attachments,
    }


def _read_flow_logs() -> List[Dict[str, Any]]:
    if not CUSTOM_TRADE_FLOW_LOG_FILE.exists():
        CUSTOM_TRADE_FLOW_LOG_FILE.write_text("[]", encoding="utf-8")
        return []
    try:
        return json.loads(CUSTOM_TRADE_FLOW_LOG_FILE.read_text(encoding="utf-8") or "[]")
    except Exception:
        return []


def _append_flow_log(project_id: str, node_key: str, node_name: str, status: str, input_data: Any, output_data: Any) -> None:
    logs = _read_flow_logs()
    logs.append({
        "project_id": project_id or "pending",
        "node_key": node_key,
        "node_name": node_name,
        "status": status,
        "input": input_data,
        "output": output_data,
        "created_at": __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    })
    CUSTOM_TRADE_FLOW_LOG_FILE.write_text(json.dumps(logs[-300:], ensure_ascii=False, indent=2), encoding="utf-8")


async def run_custom_trade_inquiry(data: Dict[str, Any]) -> Dict[str, Any]:
    _append_flow_log("", "inquiry", "海外询盘接入", "success", data, {"platform": data.get("platform"), "message": data.get("message")})
    parsed = custom_trade_service.parse_inquiry(data)
    _append_flow_log("", "parse", "AI翻译抽取", "success", data, {
        "product_category": parsed.get("product_category"),
        "quantity": parsed.get("quantity"),
        "spec": parsed.get("spec"),
        "missing_fields": parsed.get("missing_fields", []),
    })
    project = custom_trade_service.create_project(parsed)
    project_id = project.get("project_id", "")
    _append_flow_log(project_id, "project", "项目台账建档", "success", parsed, {
        "project_id": project_id,
        "status": project.get("status"),
        "customer_name": project.get("customer_name"),
    })
    project["owner"] = custom_trade_service.assign_sales()
    _append_flow_log(project_id, "assign", "自动分配销售", "success", {"project_id": project_id}, {"owner": project.get("owner")})
    sales_review_result = await notify_sales(project)
    _append_flow_log(project_id, "sales_gate", "销售人工确认闸门", "waiting", project, sales_review_result.get("data"))
    return {
        "project": project,
        "sales_gate": sales_review_result.get("data"),
        "flow_logs": [log for log in _read_flow_logs() if log.get("project_id") in (project_id, "pending")][-12:],
    }


@router.post("/webhook/parse-inquiry")
async def parse_inquiry(payload: InquiryPayload):
    parsed = custom_trade_service.parse_inquiry(payload.model_dump())
    return {"code": 200, "data": parsed, "message": "AI translation and requirement extraction completed"}


@router.post("/webhook/create-project")
async def create_project(payload: ProjectPayload):
    project = custom_trade_service.create_project(payload.inquiry)
    return {"code": 200, "data": project, "message": "Project ledger created"}


@router.post("/webhook/assign-sales")
async def assign_sales(payload: AssignPayload):
    owner = custom_trade_service.assign_sales()
    return {"code": 200, "data": owner, "message": "Sales owner assigned"}


@router.post("/webhook/notify")
async def notify_sales(payload: Dict[str, Any]):
    project = payload.get("project") or payload
    owner = project.get("owner") or payload.get("owner") or {}
    try:
        result = await send_sales_review_card(project, owner if isinstance(owner, dict) else {})
    except Exception as exc:
        result = {"code": 500, "msg": f"销售确认卡片发送失败: {exc}"}
    return {"code": 200, "data": {"feishu": result}, "message": "销售人工确认卡片已尝试发送"}


@router.post("/webhook/generate-bom")
async def generate_bom(payload: BomPayload):
    project = custom_trade_service.generate_bom_draft(payload.project_id, payload.operator)
    return {"code": 200, "data": project, "message": "BOM draft generated and waiting for process review"}


def build_process_review_card(project: Dict[str, Any], bom: Dict[str, Any]) -> Dict[str, Any]:
    project_id = project.get("project_id", "")
    materials = bom.get("items", [])[:6]
    material_lines = "\n".join(
        [
            f"- {item.get('material_name')}：{item.get('quantity')} {item.get('unit')}，{item.get('spec')}，用途：{item.get('usage')}"
            for item in materials
        ]
    ) or "- 暂无 BOM 物料明细"

    return {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True},
            "header": {
                "template": "blue",
                "title": {"tag": "plain_text", "content": "BOM 工艺审核待处理"},
            },
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": (
                            f"**项目编号：** {project_id}\n"
                            f"**客户：** {project.get('customer_name', '-')}\n"
                            f"**产品：** {project.get('product_category', '-')} / {project.get('spec', '-')}\n"
                            f"**数量：** {project.get('quantity', '-')}\n"
                            f"**配方方向：** {project.get('formula_direction', '-')}\n"
                            f"**包材要求：** {project.get('packaging_requirement', '-')}\n"
                            f"**AI摘要：** {project.get('ai_summary', '-')}"
                        ),
                    },
                },
                {"tag": "hr"},
                {"tag": "div", "text": {"tag": "lark_md", "content": f"**BOM 草案：**\n{material_lines}"}},
                {
                    "tag": "action",
                    "actions": [
                        {
                            "tag": "button",
                            "text": {"tag": "plain_text", "content": "审核通过，进入采购计划"},
                            "type": "primary",
                            "value": {"action": "process_review", "project_id": project_id, "approved": True, "reviewer": "process_manager"},
                        },
                        {
                            "tag": "button",
                            "text": {"tag": "plain_text", "content": "驳回，要求调整"},
                            "type": "danger",
                            "value": {"action": "process_review", "project_id": project_id, "approved": False, "reviewer": "process_manager"},
                        },
                    ],
                },
            ],
        },
    }


async def send_process_review_card(project: Dict[str, Any], bom: Dict[str, Any]) -> Dict[str, Any]:
    card = build_process_review_card(project, bom)
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(PROCESS_REVIEW_WEBHOOK_URL, json=card)
        response.raise_for_status()
        return response.json()


def build_sales_review_card(project: Dict[str, Any], owner: Dict[str, Any]) -> Dict[str, Any]:
    project_id = project.get("project_id", "")
    missing_fields = project.get("missing_fields") or []
    missing_text = "、".join(missing_fields) if missing_fields else "暂无明显缺失字段"
    owner_name = owner.get("name") or "-"
    return {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True},
            "header": {
                "template": "green",
                "title": {"tag": "plain_text", "content": "销售人工确认待处理"},
            },
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": (
                            f"**项目编号：** {project_id}\n"
                            f"**销售负责人：** {owner_name}\n"
                            f"**客户：** {project.get('customer_name', '-')}\n"
                            f"**国家/地区：** {project.get('country', '-')}\n"
                            f"**产品需求：** {project.get('product_category', '-')} / {project.get('spec', '-')}\n"
                            f"**数量：** {project.get('quantity', '-')}\n"
                            f"**预算/交期：** {project.get('budget', '-')} / {project.get('deadline', '-')}\n"
                            f"**待补充字段：** {missing_text}\n"
                            f"**AI摘要：** {project.get('ai_summary', '-')}"
                        ),
                    },
                },
                {"tag": "hr"},
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": "请销售先判断客户需求是否完整、是否值得继续跟进。确认后才会进入 BOM 工艺审核节点。",
                    },
                },
                {
                    "tag": "action",
                    "actions": [
                        {
                            "tag": "button",
                            "text": {"tag": "plain_text", "content": "确认跟进，进入BOM审核"},
                            "type": "primary",
                            "value": {"action": "sales_review", "project_id": project_id, "approved": True, "reviewer": "sales"},
                        },
                        {
                            "tag": "button",
                            "text": {"tag": "plain_text", "content": "暂缓，补充客户需求"},
                            "type": "danger",
                            "value": {"action": "sales_review", "project_id": project_id, "approved": False, "reviewer": "sales"},
                        },
                    ],
                },
            ],
        },
    }


async def send_sales_review_card(project: Dict[str, Any], owner: Dict[str, Any]) -> Dict[str, Any]:
    card = build_sales_review_card(project, owner)
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(SALES_REVIEW_WEBHOOK_URL, json=card)
        response.raise_for_status()
        return response.json()


def _extract_card_action(payload: Dict[str, Any]) -> Dict[str, Any]:
    action = payload.get("action") or payload.get("event", {}).get("action") or {}
    value = action.get("value") or payload.get("value") or {}
    return value if isinstance(value, dict) else {}


def build_review_result_card(title: str, project_id: str, content: str, approved: bool) -> Dict[str, Any]:
    return {
        "config": {"wide_screen_mode": True},
        "header": {
            "template": "green" if approved else "red",
            "title": {"tag": "plain_text", "content": title},
        },
        "elements": [
            {
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f"**项目编号：** {project_id}\n{content}",
                },
            },
            {
                "tag": "action",
                "actions": [
                    {
                        "tag": "button",
                        "text": {"tag": "plain_text", "content": "已审核通过" if approved else "审核通过"},
                        "type": "primary" if approved else "default",
                        "disabled": True,
                    },
                    {
                        "tag": "button",
                        "text": {"tag": "plain_text", "content": "已驳回" if not approved else "驳回不可用"},
                        "type": "danger" if not approved else "default",
                        "disabled": True,
                    },
                ],
            },
        ],
    }


@router.post("/feishu/card-callback")
async def feishu_card_callback(payload: Dict[str, Any]):
    if payload.get("challenge"):
        return {"challenge": payload.get("challenge")}

    value = _extract_card_action(payload)
    action = value.get("action")
    project_id = value.get("project_id", "")
    approved = bool(value.get("approved"))
    reviewer = value.get("reviewer") or "feishu_user"

    if not project_id or action not in ("sales_review", "process_review"):
        return {
            "toast": {"type": "error", "content": "回调参数缺失，无法处理审批。"},
        }

    try:
        if action == "sales_review":
            if approved:
                _append_flow_log(project_id, "sales_gate", "销售人工确认闸门", "approved", value, {"next": "generate_bom"})
                bom_project = custom_trade_service.generate_bom_draft(project_id, reviewer)
                _append_flow_log(project_id, "bom", "工艺审核BOM", "success", {"project_id": project_id}, {
                    "bom_id": bom_project.get("bom_draft", {}).get("bom_id"),
                    "items_count": len(bom_project.get("bom_draft", {}).get("items", [])),
                    "status": bom_project.get("status"),
                })
                process_notify_result = await notify_process_review(bom_project)
                _append_flow_log(project_id, "process_notify", "工艺审核卡片", "success", bom_project, process_notify_result.get("data"))
                return {
                    "toast": {"type": "success", "content": "销售已确认，已进入BOM工艺审核。"},
                    "card": build_review_result_card("销售确认已通过", project_id, "BOM草案已生成，并已推送给工艺主管审核。", True),
                }
            log = custom_trade_service.add_change_log(
                project_id,
                reviewer,
                "sales_review_rejected",
                "销售暂缓跟进，需要补充客户需求后再进入BOM。",
                {"project_id": project_id, "approved": approved},
            )
            _append_flow_log(project_id, "sales_gate", "销售人工确认闸门", "rejected", value, log)
            return {
                "toast": {"type": "success", "content": "已暂缓进入BOM，等待补充客户需求。"},
                "card": build_review_result_card("销售确认已暂缓", project_id, "系统已记录销售意见，当前不会进入BOM节点。", False),
            }

        project = custom_trade_service.approve_bom(
            project_id=project_id,
            approved=approved,
            reviewer=reviewer,
            comment="飞书卡片审核",
        )
        purchase_plan = None
        if approved:
            project = custom_trade_service.generate_purchase_plan_from_bom(project_id, reviewer)
            purchase_plan = project.get("purchase_plan")
        _append_flow_log(project_id, "process_decision", "工艺审核结果", "approved" if approved else "rejected", value, {
            "status": project.get("status"),
            "purchase_plan_id": (purchase_plan or {}).get("purchase_plan_id") if isinstance(purchase_plan, dict) else None,
        })
        return {
            "toast": {"type": "success", "content": "BOM审核结果已保存。"},
            "card": build_review_result_card(
                "BOM审核已通过" if approved else "BOM审核已驳回",
                project_id,
                "系统已根据BOM生成采购计划。" if approved else "需求将退回销售/研发补充确认。",
                approved,
            ),
        }
    except Exception as exc:
        return {
            "toast": {"type": "error", "content": f"处理失败：{exc}"},
        }


@router.post("/webhook/notify-process-review")
async def notify_process_review(payload: Dict[str, Any]):
    project = payload.get("project") or payload
    bom = project.get("bom_draft") or payload.get("bom") or {}
    try:
        feishu_result = await send_process_review_card(project, bom)
        code = 200
        message = "Process review card sent"
    except Exception as exc:
        feishu_result = {"code": 503, "msg": f"Process review card failed: {exc}"}
        code = 503
        message = "Process review card attempted but Feishu request failed"
    return {"code": code, "data": {"feishu": feishu_result}, "message": message}


@router.post("/webhook/approve-bom")
async def approve_bom(payload: BomApprovalPayload):
    project = custom_trade_service.approve_bom(
        project_id=payload.project_id,
        approved=payload.approved,
        reviewer=payload.reviewer,
        comment=payload.comment,
    )
    return {"code": 200, "data": project, "message": "BOM review saved"}


@router.post("/webhook/generate-purchase-plan")
async def generate_purchase_plan(payload: BomApprovalPayload):
    if not payload.approved:
        return {"code": 200, "data": None, "message": "BOM rejected, purchase plan skipped"}
    project = custom_trade_service.generate_purchase_plan_from_bom(payload.project_id, payload.reviewer)
    return {"code": 200, "data": project, "message": "Purchase plan generated from approved BOM"}


@router.get("/process-review/callback", response_class=HTMLResponse)
async def process_review_callback(
    project_id: str = Query(...),
    approved: bool = Query(...),
    reviewer: str = Query("process_manager"),
    comment: str = Query(""),
):
    project = custom_trade_service.approve_bom(
        project_id=project_id,
        approved=approved,
        reviewer=reviewer,
        comment=comment,
    )
    purchase_plan = None
    if approved:
        project = custom_trade_service.generate_purchase_plan_from_bom(project_id, reviewer)
        purchase_plan = project.get("purchase_plan")
    _append_flow_log(project_id, "process_decision", "工艺审核结果", "approved" if approved else "rejected", {"reviewer": reviewer, "comment": comment}, {
        "status": project.get("status"),
        "purchase_plan_id": (purchase_plan or {}).get("purchase_plan_id") if isinstance(purchase_plan, dict) else None,
    })
    title = "BOM审核已通过" if approved else "BOM审核已驳回"
    next_step = "系统已根据审核通过的BOM生成采购计划。" if approved else "需求将退回销售/研发补充确认。"
    return HTMLResponse(
        f"""
        <html><body style='font-family:Microsoft YaHei,Arial;padding:40px;background:#f8fafc;color:#0f172a;'>
        <h2>{title}</h2>
        <p>项目编号：<b>{project_id}</b></p>
        <p>当前状态：<b>{project.get('status')}</b></p>
        <p>{next_step}</p>
        <pre style='background:#0f172a;color:#e2e8f0;padding:16px;border-radius:12px;overflow:auto;'>{purchase_plan or project.get('bom_final') or project.get('bom_draft')}</pre>
        </body></html>
        """
    )


@router.get("/sales-review/callback", response_class=HTMLResponse)
async def sales_review_callback(
    project_id: str = Query(...),
    approved: bool = Query(...),
    reviewer: str = Query("sales"),
    comment: str = Query(""),
):
    if not approved:
        log = custom_trade_service.add_change_log(
            project_id,
            reviewer,
            "sales_review_rejected",
            comment or "销售暂缓跟进，需要补充客户需求后再进入BOM。",
            {"project_id": project_id, "approved": approved},
        )
        _append_flow_log(project_id, "sales_gate", "销售人工确认闸门", "rejected", {"reviewer": reviewer, "comment": comment}, log)
        return HTMLResponse(
            f"""
            <html><body style='font-family:Microsoft YaHei,Arial;padding:40px;background:#f8fafc;color:#0f172a;'>
            <h2>已暂缓进入BOM</h2>
            <p>项目编号：<b>{project_id}</b></p>
            <p>系统已记录销售人工意见，请补充客户需求后再继续流转。</p>
            </body></html>
            """
        )

    _append_flow_log(project_id, "sales_gate", "销售人工确认闸门", "approved", {"reviewer": reviewer, "comment": comment}, {"next": "generate_bom"})
    bom_project = custom_trade_service.generate_bom_draft(project_id, reviewer)
    _append_flow_log(project_id, "bom", "工艺审核BOM", "success", {"project_id": project_id}, {
        "bom_id": bom_project.get("bom_draft", {}).get("bom_id"),
        "items_count": len(bom_project.get("bom_draft", {}).get("items", [])),
        "status": bom_project.get("status"),
    })
    process_notify_result = await notify_process_review(bom_project)
    _append_flow_log(project_id, "process_notify", "工艺审核卡片", "success", bom_project, process_notify_result.get("data"))
    return HTMLResponse(
        f"""
        <html><body style='font-family:Microsoft YaHei,Arial;padding:40px;background:#f8fafc;color:#0f172a;'>
        <h2>销售已确认，已进入BOM工艺审核</h2>
        <p>项目编号：<b>{project_id}</b></p>
        <p>BOM草案已生成，并已向工艺审核机器人发送中文审核卡片。</p>
        </body></html>
        """
    )


@router.post("/adapter/alibaba/inquiry")
async def alibaba_inquiry_adapter(payload: Dict[str, Any]):
    data = normalize_alibaba_inquiry(payload)
    if not data.get("message"):
        return {"code": 400, "data": None, "message": "Alibaba inquiry message is required"}
    result = await run_custom_trade_inquiry(data)
    return {
        "code": 200,
        "message": "Alibaba inquiry accepted: project created, sales assigned, waiting for sales confirmation",
        "data": result,
    }


@router.get("/flow-logs")
async def list_flow_logs(project_id: str = "", limit: int = 80):
    logs = _read_flow_logs()
    if project_id:
        logs = [item for item in logs if item.get("project_id") == project_id]
    flat_logs = logs[-limit:]
    grouped_map: Dict[str, Dict[str, Any]] = {}
    for item in flat_logs:
        pid = item.get("project_id") or "pending"
        node_key = item.get("node_key") or "unknown"
        if pid not in grouped_map:
            grouped_map[pid] = {"project_id": pid, "nodes": []}
        project_group = grouped_map[pid]
        node_group = next((node for node in project_group["nodes"] if node.get("node_key") == node_key), None)
        if not node_group:
            node_group = {
                "node_key": node_key,
                "node_name": item.get("node_name"),
                "latest_status": item.get("status"),
                "latest_at": item.get("created_at"),
                "logs": [],
            }
            project_group["nodes"].append(node_group)
        node_group["latest_status"] = item.get("status")
        node_group["latest_at"] = item.get("created_at")
        node_group["logs"].append(item)
    return {"code": 200, "data": list(grouped_map.values()), "flat_logs": flat_logs, "total": len(flat_logs)}


@router.post("/demo/run-inquiry")
async def demo_run_inquiry(payload: Optional[InquiryPayload] = None):
    data = payload.model_dump() if payload else {}
    if not data.get("message"):
        data = {
            "platform": "Alibaba",
            "customer_name": "Bella Beauty LLC",
            "country": "United States",
            "email": "buyer@example.com",
            "message": "We need a hydrating brightening serum, 30ml bottle, 5000 pcs, for Amazon US. Please support OEM private label and gift box packaging.",
            "quantity": 5000,
            "spec": "30ml",
            "deadline": "2026-09-15",
            "budget": "USD 18000",
            "attachments": ["sample_label.pdf"],
        }
    result = await run_custom_trade_inquiry(data)
    return {
        "code": 200,
        "message": "Demo flow triggered: project created, sales assigned, waiting for sales confirmation",
        "data": result,
    }


@router.post("/webhook/status-change")
async def status_change(payload: StatusPayload):
    project = custom_trade_service.update_status(
        project_id=payload.project_id,
        status=payload.status,
        operator=payload.operator,
        remark=payload.comment,
        decision_confirmed=True,
    )
    return {"code": 200, "data": project, "message": "Project status updated"}


@router.get("/projects")
async def list_projects(status: str = ""):
    projects = custom_trade_service.list_projects(status=status or None)
    return {"code": 200, "data": projects}


@router.get("/change-logs")
async def list_change_logs(project_id: str = ""):
    logs = custom_trade_service.list_change_logs(project_id=project_id or None)
    return {"code": 200, "data": logs}
