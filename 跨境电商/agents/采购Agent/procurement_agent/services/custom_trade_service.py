"""
美妆护肤品 OEM/ODM 非标定制项目服务

核心思路：
1. AI 前置：自动归集、翻译、提炼、结构化海外客户定制需求。
2. 信息沉淀：成交前沉淀客户、功效诉求、配方方向、包材、规格、数量、预算、交期、平台合规要求。
3. 人机协同：AI 负责整理、建议、BOM 草案；销售/产品/研发/采购/工厂负责关键决策。
4. 状态驱动：状态变化触发飞书通知、工艺审核、BOM 确认、采购准备、生产流转。
5. 闭环管理：询盘、跟进、打样、报价、成交、采购、生产、质检、出货、变更全链路留痕。
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List
from uuid import uuid4

from procurement_agent.core.config import (
    CUSTOM_TRADE_CHANGE_LOG_FILE,
    CUSTOM_TRADE_PROJECTS_FILE,
)


SALES_POOL = ["sales_amy", "sales_ben", "sales_cindy"]


PROJECT_STATUS_FLOW = {
    "inquiry_received": {
        "label": "已接收询盘",
        "owner": "AI Agent",
        "next": ["sales_following"],
        "auto_message": "AI已完成询盘归集与需求结构化，请销售跟进确认。",
    },
    "sales_following": {
        "label": "销售跟进中",
        "owner": "销售",
        "next": ["requirement_confirming", "closed"],
        "auto_message": "销售正在确认客户需求、预算、MOQ、目标平台、交期和样品要求。",
    },
    "requirement_confirming": {
        "label": "需求确认中",
        "owner": "销售/产品",
        "next": ["formula_reviewing", "requirement_changed"],
        "auto_message": "需求进入确认阶段，请产品或研发确认功效诉求、配方方向和合规风险。",
    },
    "formula_reviewing": {
        "label": "配方/工艺审核中",
        "owner": "研发/工艺",
        "next": ["bom_confirmed", "sample_preparing", "requirement_changed"],
        "auto_message": "AI已生成配方方向和BOM草案，请研发/工艺人员审核。",
    },
    "bom_confirmed": {
        "label": "BOM已确认",
        "owner": "研发/工艺",
        "next": ["quote_preparing", "purchase_preparing"],
        "auto_message": "BOM已确认，采购人员可根据物料清单确认供应商、价格和交期。",
    },
    "sample_preparing": {
        "label": "打样中",
        "owner": "研发/工厂",
        "next": ["sample_confirmed", "requirement_changed"],
        "auto_message": "项目进入打样阶段，请跟进样品反馈和调整记录。",
    },
    "sample_confirmed": {
        "label": "样品已确认",
        "owner": "销售/客户",
        "next": ["quote_preparing", "deal_confirmed"],
        "auto_message": "样品已确认，可进入报价或成交确认。",
    },
    "quote_preparing": {
        "label": "报价中",
        "owner": "销售/采购/工厂",
        "next": ["quote_sent", "requirement_changed"],
        "auto_message": "项目进入报价阶段，需要结合配方、包材、MOQ、工艺、检测和交期进行报价。",
    },
    "quote_sent": {
        "label": "已报价",
        "owner": "销售",
        "next": ["deal_confirmed", "requirement_changed", "closed"],
        "auto_message": "报价已发送客户，等待客户确认。",
    },
    "deal_confirmed": {
        "label": "客户确认成交",
        "owner": "人工确认",
        "next": ["purchase_preparing", "production_ordering"],
        "auto_message": "客户已确认成交，请人工确认付款、最终配方、包材、数量和交期。",
    },
    "purchase_preparing": {
        "label": "采购准备",
        "owner": "采购",
        "next": ["production_ordering", "requirement_changed"],
        "auto_message": "采购人员根据已审核BOM确认原料、包材、标签、外盒、供应商和到料周期。",
    },
    "production_ordering": {
        "label": "下达生产",
        "owner": "人工确认",
        "next": ["factory_producing", "requirement_changed"],
        "auto_message": "项目已下达生产，请工厂确认排期、BOM版本、包材到料和生产要求。",
    },
    "factory_producing": {
        "label": "工厂生产中",
        "owner": "工厂",
        "next": ["quality_checking", "requirement_changed"],
        "auto_message": "工厂生产中，销售、采购、研发、工厂需保持配方、包材和变更同步。",
    },
    "quality_checking": {
        "label": "质检中",
        "owner": "质检",
        "next": ["ready_to_ship", "requirement_changed"],
        "auto_message": "进入质检阶段，请检查外观、灌装、标签、包装、留样、批次和检测要求。",
    },
    "ready_to_ship": {
        "label": "待出货",
        "owner": "物流/销售",
        "next": ["shipped"],
        "auto_message": "项目已完成生产和质检，等待出货。",
    },
    "shipped": {
        "label": "已出货",
        "owner": "物流",
        "next": ["closed"],
        "auto_message": "项目已出货，请销售同步物流信息给客户。",
    },
    "requirement_changed": {
        "label": "需求发生变更",
        "owner": "人工确认",
        "next": ["requirement_confirming", "formula_reviewing", "quote_preparing", "production_ordering"],
        "auto_message": "客户需求发生变更，请人工确认影响范围，包括配方、BOM、报价、交期、采购和生产。",
    },
    "closed": {
        "label": "项目关闭",
        "owner": "销售",
        "next": [],
        "auto_message": "项目已关闭。",
    },
}


HUMAN_DECISION_STATUSES = {
    "deal_confirmed",
    "formula_reviewing",
    "bom_confirmed",
    "production_ordering",
    "requirement_changed",
    "closed",
}


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        path.write_text(json.dumps(default, ensure_ascii=False, indent=2), encoding="utf-8")
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8") or "null") or default
    except json.JSONDecodeError:
        return default


def _write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


class CustomTradeService:
    """美妆护肤品 OEM/ODM 定制项目服务。"""

    def parse_inquiry(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """AI 前置归集与结构化。当前用规则模拟，后续可替换为真实大模型。"""
        message = payload.get("message") or payload.get("content") or payload.get("raw_text") or ""

        extracted = {
            "platform": payload.get("platform", "Alibaba"),
            "customer_name": payload.get("customer_name") or payload.get("buyer_name") or "Unknown Buyer",
            "country": payload.get("country", "Unknown"),
            "email": payload.get("email", ""),
            "original_text": message,
            "translated_text": self.translate_text(message),
            "project_type": "美妆护肤品 OEM/ODM 定制",
            "product_category": self.guess_product_category(message),
            "target_marketplace": self.guess_marketplace(message),
            "product_format": self.guess_product_format(message),
            "efficacy_claims": self.guess_efficacy_claims(message),
            "formula_direction": self.guess_formula_direction(message),
            "packaging_requirement": payload.get("packaging_requirement") or self.guess_packaging(message),
            "spec": payload.get("spec") or self.guess_spec(message),
            "quantity": payload.get("quantity") or self.guess_quantity(message),
            "moq": payload.get("moq", ""),
            "deadline": payload.get("deadline", ""),
            "budget": payload.get("budget", ""),
            "compliance_notes": self.guess_compliance_notes(message),
            "attachments": payload.get("attachments", []),
            "risk_level": self.estimate_risk(message),
            "missing_fields": [],
            "ai_summary": "",
            "ai_followup_questions": [],
            "ai_next_action": "",
        }

        extracted["missing_fields"] = self.find_missing_fields(extracted)
        extracted["ai_summary"] = self.build_ai_summary(extracted)
        extracted["ai_followup_questions"] = self.build_followup_questions(extracted)
        extracted["ai_next_action"] = self.build_next_action(extracted)
        return extracted

    def create_project(self, parsed: Dict[str, Any]) -> Dict[str, Any]:
        projects = _read_json(CUSTOM_TRADE_PROJECTS_FILE, [])
        project_id = f"ODM-{datetime.now().strftime('%Y%m%d')}-{len(projects) + 1:03d}"
        owner = self.assign_sales(projects)
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        project = {
            "project_id": project_id,
            "status": "inquiry_received",
            "status_label": PROJECT_STATUS_FLOW["inquiry_received"]["label"],
            "owner": owner,
            "created_at": now,
            "updated_at": now,
            "decision_mode": "human_in_loop",
            "requires_human_decision": True,
            "current_human_task": "销售确认客户需求完整性，并判断是否进入跟进。",
            "automation_hint": PROJECT_STATUS_FLOW["inquiry_received"]["auto_message"],
            "source": "ai_structured_inquiry",
            **parsed,
        }

        projects.append(project)
        _write_json(CUSTOM_TRADE_PROJECTS_FILE, projects)
        self.add_change_log(project_id, "AI Agent", "create_project", "AI完成海外定制询盘归集、翻译、字段抽取并自动创建项目台账", project)
        return project

    def assign_sales(self, projects_or_payload: Any = None, projects: List[Dict[str, Any]] | None = None) -> str:
        """兼容旧调用：assign_sales(payload) 或 assign_sales(projects)。"""
        if projects is None and isinstance(projects_or_payload, list):
            projects = projects_or_payload
        projects = projects if projects is not None else _read_json(CUSTOM_TRADE_PROJECTS_FILE, [])
        workload = {name: 0 for name in SALES_POOL}
        for project in projects:
            owner = project.get("owner")
            if owner in workload and project.get("status") not in ["closed", "cancelled"]:
                workload[owner] += 1
        return sorted(workload.items(), key=lambda item: item[1])[0][0]

    def generate_bom_draft(self, project_id: str, operator: str = "AI Agent") -> Dict[str, Any]:
        projects = _read_json(CUSTOM_TRADE_PROJECTS_FILE, [])
        project = self._find_project(projects, project_id)

        bom_draft = {
            "bom_id": f"BOM-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "status": "draft",
            "created_by": operator,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "items": self.build_bom_items(
                product_category=project.get("product_category", ""),
                product_format=project.get("product_format", ""),
                packaging=project.get("packaging_requirement", ""),
                quantity=int(project.get("quantity") or 1),
            ),
            "ai_note": "该BOM由AI根据品类、功效、剂型、规格、包材和数量生成，仅作为草案，必须经研发/工艺人员审核。",
        }

        project["bom_draft"] = bom_draft
        self._apply_status(project, "formula_reviewing", requires_human=True)
        project["current_human_task"] = "请研发/工艺人员审核AI生成的配方方向、工艺建议和BOM草案。"
        _write_json(CUSTOM_TRADE_PROJECTS_FILE, projects)
        self.add_change_log(project_id, operator, "generate_bom_draft", "AI生成BOM草案并流转到研发/工艺审核", bom_draft)
        return project

    def approve_bom(
        self,
        project_id: str,
        reviewer: str,
        approved: bool,
        comment: str = "",
        adjusted_items: List[Dict[str, Any]] | None = None,
    ) -> Dict[str, Any]:
        projects = _read_json(CUSTOM_TRADE_PROJECTS_FILE, [])
        project = self._find_project(projects, project_id)
        bom = project.get("bom_draft")
        if not bom:
            raise ValueError("当前项目还没有BOM草案")

        if adjusted_items:
            bom["items"] = adjusted_items
        bom["reviewer"] = reviewer
        bom["reviewed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        bom["review_comment"] = comment

        if approved:
            bom["status"] = "approved"
            project["bom_final"] = bom
            self._apply_status(project, "bom_confirmed", requires_human=False)
            project["current_human_task"] = "BOM已确认，采购人员可根据BOM生成采购计划。"
            action = "approve_bom"
            remark = "研发/工艺人员审核通过BOM"
        else:
            bom["status"] = "rejected"
            self._apply_status(project, "requirement_changed", requires_human=True)
            project["current_human_task"] = "BOM被驳回，请销售/产品/研发补充或修正需求。"
            action = "reject_bom"
            remark = "研发/工艺人员驳回BOM"

        _write_json(CUSTOM_TRADE_PROJECTS_FILE, projects)
        self.add_change_log(project_id, reviewer, action, f"{remark}；{comment}", bom)
        return project

    def generate_purchase_plan_from_bom(self, project_id: str, operator: str = "procurement") -> Dict[str, Any]:
        projects = _read_json(CUSTOM_TRADE_PROJECTS_FILE, [])
        project = self._find_project(projects, project_id)
        bom = project.get("bom_final")
        if not bom or bom.get("status") != "approved":
            raise ValueError("BOM未审核通过，不能生成采购计划")

        purchase_items = [
            {
                "material_code": item["material_code"],
                "material_name": item["material_name"],
                "spec": item["spec"],
                "quantity": item["quantity"],
                "unit": item["unit"],
                "usage": item["usage"],
                "supplier": "待采购确认",
                "purchase_status": "pending",
            }
            for item in bom.get("items", [])
            if item.get("need_purchase")
        ]
        purchase_plan = {
            "purchase_plan_id": f"PP-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "project_id": project_id,
            "status": "pending",
            "created_by": operator,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "items": purchase_items,
        }
        project["purchase_plan"] = purchase_plan
        self._apply_status(project, "purchase_preparing", requires_human=False)
        project["current_human_task"] = "采购人员根据已审核BOM确认供应商、价格和交期。"
        _write_json(CUSTOM_TRADE_PROJECTS_FILE, projects)
        self.add_change_log(project_id, operator, "generate_purchase_plan", "采购人员根据已审核BOM生成采购计划", purchase_plan)
        return purchase_plan

    def update_status(
        self,
        project_id: str,
        status: str,
        operator: str,
        remark: str = "",
        decision_confirmed: bool = False,
    ) -> Dict[str, Any]:
        if status not in PROJECT_STATUS_FLOW:
            raise ValueError(f"非法状态: {status}")

        projects = _read_json(CUSTOM_TRADE_PROJECTS_FILE, [])
        project = self._find_project(projects, project_id)
        old_status = project.get("status")
        self.validate_status_transition(old_status, status, decision_confirmed)
        self._apply_status(project, status, requires_human=status in HUMAN_DECISION_STATUSES)
        project["current_human_task"] = self.build_human_task(status)
        _write_json(CUSTOM_TRADE_PROJECTS_FILE, projects)
        self.add_change_log(
            project_id,
            operator,
            "status_change",
            f"{old_status} -> {status}; {remark}",
            {"old_status": old_status, "new_status": status, "decision_confirmed": decision_confirmed, "remark": remark},
        )
        return project

    def validate_status_transition(self, old_status: str, new_status: str, decision_confirmed: bool) -> None:
        if old_status not in PROJECT_STATUS_FLOW:
            return
        allowed_next = PROJECT_STATUS_FLOW[old_status]["next"]
        if allowed_next and new_status not in allowed_next:
            raise ValueError(f"状态不允许从 {old_status} 流转到 {new_status}")
        if new_status in HUMAN_DECISION_STATUSES and not decision_confirmed:
            raise ValueError(f"{new_status} 属于人工决策节点，必须 decision_confirmed=True")

    def list_projects(self, status: str = "") -> List[Dict[str, Any]]:
        projects = _read_json(CUSTOM_TRADE_PROJECTS_FILE, [])
        if status:
            return [project for project in projects if project.get("status") == status]
        return projects

    def list_change_logs(self, project_id: str = "") -> List[Dict[str, Any]]:
        logs = _read_json(CUSTOM_TRADE_CHANGE_LOG_FILE, [])
        if project_id:
            return [item for item in logs if item.get("project_id") == project_id]
        return logs

    def add_change_log(self, project_id: str, operator: str, action: str, remark: str, snapshot: Dict[str, Any]) -> Dict[str, Any]:
        logs = _read_json(CUSTOM_TRADE_CHANGE_LOG_FILE, [])
        item = {
            "log_id": str(uuid4()),
            "project_id": project_id,
            "operator": operator,
            "action": action,
            "remark": remark,
            "snapshot": snapshot,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        logs.append(item)
        _write_json(CUSTOM_TRADE_CHANGE_LOG_FILE, logs)
        return item

    def build_bom_items(self, product_category: str, product_format: str, packaging: str, quantity: int) -> List[Dict[str, Any]]:
        if "面膜" in product_category:
            items = [
                ("FORMULA-MASK-ESSENCE", "面膜精华液", product_format or "功效型精华液", quantity, "批", "面膜内容物", True),
                ("MASK-CLOTH", "膜布", "天丝/蚕丝/无纺布待确认", quantity, "片", "面膜载体", True),
                ("ALU-BAG", "面膜铝袋", packaging or "定制印刷", quantity, "个", "单片包装", True),
            ]
        elif "精华" in product_category:
            items = [
                ("FORMULA-SERUM", "精华液半成品", product_format or "功效配方待确认", quantity, "批", "内容物", True),
                ("BOTTLE-DROPPER", "滴管瓶", packaging or "30ml/50ml待确认", quantity, "个", "内包材", True),
                ("BOX-COLOR", "彩盒", "定制印刷", quantity, "个", "外包材", True),
            ]
        else:
            items = [
                ("FORMULA-BASE", "基础配方半成品", product_format or "待研发确认", quantity, "批", "内容物", True),
                ("PACKAGING-INNER", "内包材", packaging or "瓶器/软管/罐体待确认", quantity, "个", "内包装", True),
                ("LABEL-BOX", "标签/外盒", "定制印刷", quantity, "套", "标签与外包装", True),
            ]
        items.append(("QC-TEST", "检测与留样", "稳定性/微生物/外观检测", 1, "批", "质检合规", False))
        return [
            {
                "material_code": code,
                "material_name": name,
                "spec": spec,
                "quantity": qty,
                "unit": unit,
                "usage": usage,
                "need_purchase": need_purchase,
            }
            for code, name, spec, qty, unit, usage, need_purchase in items
        ]

    def translate_text(self, text: str) -> str:
        return text or ""

    def guess_product_category(self, text: str) -> str:
        lower = text.lower()
        if "mask" in lower or "面膜" in text:
            return "面膜定制"
        if "serum" in lower or "essence" in lower or "精华" in text:
            return "精华液定制"
        if "cream" in lower or "lotion" in lower or "面霜" in text or "乳液" in text:
            return "膏霜乳液定制"
        if "cleanser" in lower or "洁面" in text:
            return "洁面产品定制"
        if "sunscreen" in lower or "防晒" in text:
            return "防晒产品定制"
        return "护肤品定制"

    def guess_marketplace(self, text: str) -> str:
        lower = text.lower()
        if "amazon" in lower:
            return "Amazon"
        if "tiktok" in lower:
            return "TikTok Shop"
        if "shopify" in lower:
            return "独立站"
        return "待客户确认"

    def guess_product_format(self, text: str) -> str:
        lower = text.lower()
        if "gel" in lower or "啫喱" in text:
            return "啫喱"
        if "cream" in lower or "膏霜" in text:
            return "膏霜"
        if "serum" in lower or "精华" in text:
            return "精华液"
        if "sheet mask" in lower or "面膜" in text:
            return "贴片面膜"
        return "待研发确认"

    def guess_efficacy_claims(self, text: str) -> List[str]:
        lower = text.lower()
        mapping = {
            "hydrating": "保湿",
            "moisturizing": "保湿",
            "whitening": "美白",
            "brightening": "提亮",
            "anti-aging": "抗老",
            "repair": "修护",
            "acne": "祛痘",
            "sensitive": "敏感肌",
            "保湿": "保湿",
            "美白": "美白",
            "提亮": "提亮",
            "抗老": "抗老",
            "修护": "修护",
            "祛痘": "祛痘",
        }
        claims = [value for key, value in mapping.items() if key in lower or key in text]
        return list(dict.fromkeys(claims)) or ["待客户确认"]

    def guess_formula_direction(self, text: str) -> str:
        claims = self.guess_efficacy_claims(text)
        if "保湿" in claims:
            return "玻尿酸/泛醇/神经酰胺方向"
        if "美白" in claims or "提亮" in claims:
            return "烟酰胺/VC衍生物/传明酸方向"
        if "抗老" in claims:
            return "视黄醇/多肽/玻色因方向"
        if "修护" in claims:
            return "积雪草/神经酰胺/泛醇方向"
        return "待研发确认"

    def guess_packaging(self, text: str) -> str:
        lower = text.lower()
        if "bottle" in lower or "瓶" in text:
            return "瓶器包装"
        if "tube" in lower or "软管" in text:
            return "软管包装"
        if "jar" in lower or "罐" in text:
            return "罐装包装"
        if "sachet" in lower or "袋" in text:
            return "袋装包装"
        if "gift box" in lower or "礼盒" in text:
            return "礼盒套装"
        return "待客户确认"

    def guess_spec(self, text: str) -> str:
        match = re.search(r"\d+(\.\d+)?\s*(ml|g|oz)", text, re.IGNORECASE)
        return match.group(0) if match else "待客户补充"

    def guess_quantity(self, text: str) -> int:
        match = re.search(r"(\d+)\s*(pcs|pieces|sets|bottles|boxes|套|件|瓶|盒)", text, re.IGNORECASE)
        return int(match.group(1)) if match else 1

    def guess_compliance_notes(self, text: str) -> List[str]:
        marketplace = self.guess_marketplace(text)
        if marketplace == "Amazon":
            return ["需关注Amazon美妆类目成分、功效宣称和标签合规"]
        if marketplace == "TikTok Shop":
            return ["需关注TikTok Shop对应国家站点美妆准入和功效宣称限制"]
        return ["需确认目标销售国家/平台后补充合规要求"]

    def estimate_risk(self, text: str) -> str:
        lower = text.lower()
        if "urgent" in lower or "asap" in lower or "加急" in text:
            return "high"
        if "new formula" in lower or "active ingredient" in lower or "功效" in text or "美白" in text:
            return "medium"
        return "normal"

    def find_missing_fields(self, data: Dict[str, Any]) -> List[str]:
        required = {
            "product_category": "产品品类",
            "efficacy_claims": "功效诉求",
            "formula_direction": "配方方向",
            "packaging_requirement": "包材要求",
            "spec": "规格容量",
            "quantity": "数量",
            "deadline": "交期",
            "target_marketplace": "目标平台",
        }
        missing = []
        for key, label in required.items():
            value = data.get(key)
            if not value or value in ["待客户确认", "待客户补充", "待研发确认"]:
                missing.append(label)
            elif isinstance(value, list) and "待客户确认" in value:
                missing.append(label)
        if not data.get("attachments"):
            missing.append("参考样品/包装图/标签稿")
        return missing

    def build_ai_summary(self, data: Dict[str, Any]) -> str:
        claims = "、".join(data.get("efficacy_claims", []))
        return (
            f"客户来自{data.get('country', '未知国家')}，需求为{data.get('product_category', '护肤品定制')}，"
            f"功效诉求：{claims}，配方方向：{data.get('formula_direction', '待确认')}，"
            f"包材：{data.get('packaging_requirement', '待确认')}，规格：{data.get('spec', '待确认')}，"
            f"数量：{data.get('quantity', 1)}，目标平台：{data.get('target_marketplace', '待确认')}，"
            f"风险等级：{data.get('risk_level', 'normal')}。"
        )

    def build_followup_questions(self, data: Dict[str, Any]) -> List[str]:
        missing = data.get("missing_fields", [])
        questions = []
        if "功效诉求" in missing:
            questions.append("请客户确认主打功效，例如保湿、美白、修护、抗老或祛痘。")
        if "配方方向" in missing:
            questions.append("请客户确认是否有指定成分、禁用成分、香型、肤感或样品参考。")
        if "包材要求" in missing:
            questions.append("请客户确认瓶器/软管/罐体/面膜袋/礼盒等包材形式。")
        if "规格容量" in missing:
            questions.append("请客户确认单品规格，例如30ml、50ml、100g或5片装。")
        if "目标平台" in missing:
            questions.append("请客户确认销售平台和目标国家，用于判断标签、成分和功效宣称合规要求。")
        if "参考样品/包装图/标签稿" in missing:
            questions.append("请客户提供参考样品、包装图、标签稿或竞品链接。")
        if "交期" in missing:
            questions.append("请客户确认期望交付时间，以便评估打样、包材、生产和检测周期。")
        return questions

    def build_next_action(self, data: Dict[str, Any]) -> str:
        if data.get("missing_fields"):
            return "销售先补齐功效、配方、包材、规格、平台合规等关键信息，再进入研发/工艺评估。"
        if data.get("risk_level") == "high":
            return "加急项目，需人工确认打样、包材采购、生产排期和检测周期后再承诺交期。"
        return "信息较完整，可进入研发/工艺审核并生成BOM草案。"

    def build_human_task(self, status: str) -> str:
        tasks = {
            "sales_following": "销售确认客户意向、预算、MOQ、目标平台、交期和样品要求。",
            "requirement_confirming": "销售与产品确认功效诉求、配方方向、包材规格和合规要求。",
            "formula_reviewing": "研发/工艺审核AI生成的配方方向、工艺建议和BOM草案。",
            "bom_confirmed": "BOM已确认，采购人员可根据BOM生成采购计划。",
            "purchase_preparing": "采购确认原料、包材、标签、外盒、供应商和到料周期。",
            "production_ordering": "人工确认下达生产，锁定BOM版本、数量、交期和生产要求。",
            "factory_producing": "工厂生产中，销售、采购、研发、工厂同步变更信息。",
            "quality_checking": "质检确认外观、灌装、标签、包装、留样、批次和检测要求。",
            "requirement_changed": "人工评估需求变更对配方、BOM、报价、交期、采购和生产的影响。",
            "closed": "销售确认项目关闭原因，并完成归档。",
        }
        return tasks.get(status, PROJECT_STATUS_FLOW.get(status, {}).get("auto_message", "等待下一步处理。"))

    def _find_project(self, projects: List[Dict[str, Any]], project_id: str) -> Dict[str, Any]:
        for project in projects:
            if project.get("project_id") == project_id:
                return project
        raise ValueError(f"项目不存在: {project_id}")

    def _apply_status(self, project: Dict[str, Any], status: str, requires_human: bool) -> None:
        flow = PROJECT_STATUS_FLOW[status]
        project["status"] = status
        project["status_label"] = flow["label"]
        project["automation_hint"] = flow["auto_message"]
        project["requires_human_decision"] = requires_human
        project["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")


custom_trade_service = CustomTradeService()
