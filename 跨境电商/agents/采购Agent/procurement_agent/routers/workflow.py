"""
采购工作流 API 路由 — n8n 代理层
──────────────────────────────────────────
本模块不再包含任何工作流调度/执行逻辑，
所有工作流编排由 n8n 引擎负责。

本模块职责：
  1. 将前端请求代理转发给 n8n REST API
  2. 返回 n8n 工作流列表、执行历史给前端
  3. 提供 n8n 健康检查和导入接口
"""

import sys
import json
from pathlib import Path

# 项目根目录加入 sys.path
_project_root = str(Path(__file__).resolve().parent.parent.parent.parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from fastapi import APIRouter, Request
from typing import Optional, Dict, Any
import logging
import httpx

from procurement_agent.services.n8n_client import n8n_client
from config.config import n8n_config

logger = logging.getLogger("workflow_router")

router = APIRouter(prefix="/api/v1/procurement/workflow", tags=["采购工作流 (n8n 代理)"])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  n8n 连接状态
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get("/n8n-status")
async def get_n8n_status():
    """
    检查 n8n 工作流引擎连接状态
    
    前端启动时调用此接口判断 n8n 是否可用：
      - 可用 → 显示 iframe 嵌入 n8n 编辑器
      - 不可用 → 显示“n8n 未启动”提示 + 重启按钮
    """
    is_online = await n8n_client.health_check()
    
    # 获取第一个工作流的 ID（用于 iframe 直接打开）
    workflow_id = ""
    if is_online:
        try:
            result = await n8n_client.list_workflows(limit=1)
            workflows = result.get("data", [])
            if workflows:
                workflow_id = workflows[0].get("id", "")
        except Exception:
            pass
    
    return {
        "code": 200,
        "data": {
            "online": is_online,
            "n8n_url": n8n_config.base_url,
            "editor_url": f"{n8n_config.base_url}/workflow",
            "workflow_id": workflow_id,
            "workflow_editor_url": f"{n8n_config.base_url}/workflow/{workflow_id}" if workflow_id else "",
        },
        "message": "n8n 在线" if is_online else "n8n 服务不可达"
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  工作流列表（代理 → n8n）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get("/list")
async def list_workflows(active: Optional[bool] = None, limit: int = 50):
    """
    获取 n8n 中所有工作流列表
    
    前端"工作流编辑器"Tab 用此接口显示已有的工作流列表。
    数据直接来自 n8n REST API，实时反映 n8n 中的工作流状态。
    
    :param active: 按激活状态过滤（true=已激活/false=已停用/不传=全部）
    :param limit: 返回数量上限
    """
    result = await n8n_client.list_workflows(active=active, limit=limit)
    return {
        "code": 200,
        "data": result.get("data", []),
        "total": len(result.get("data", [])),
        "next_cursor": result.get("nextCursor"),
    }


@router.get("/{workflow_id}")
async def get_workflow(workflow_id: str):
    """
    获取单个工作流详情（节点定义、连线、配置）
    
    前端用于展示当前工作流的流程图概览。
    """
    workflow = await n8n_client.get_workflow(workflow_id)
    if not workflow:
        return {"code": 404, "data": None, "message": "工作流不存在"}
    return {"code": 200, "data": workflow}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  工作流激活/停用（代理 → n8n）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.post("/{workflow_id}/activate")
async def activate_workflow(workflow_id: str):
    """
    激活工作流 — 激活后 n8n 的定时触发器开始运行
    
    前端"启用/停用"开关调用此接口。
    等同于在 n8n 编辑器中点击"Active"开关。
    """
    success = await n8n_client.activate_workflow(workflow_id)
    return {
        "code": 200 if success else 500,
        "message": "工作流已激活" if success else "激活失败，请检查 n8n 服务"
    }


@router.post("/{workflow_id}/deactivate")
async def deactivate_workflow(workflow_id: str):
    """
    停用工作流 — 停用后定时触发器暂停
    
    前端"启用/停用"开关调用此接口。
    """
    success = await n8n_client.deactivate_workflow(workflow_id)
    return {
        "code": 200 if success else 500,
        "message": "工作流已停用" if success else "停用失败"
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  手动触发工作流（代理 → n8n Webhook）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.post("/{workflow_id}/run")
async def run_workflow(workflow_id: str, payload: Optional[Dict[str, Any]] = None):
    """
    手动触发工作流执行
    
    前端"运行测试"按钮调用此接口。
    通过 n8n Webhook 触发，payload 会作为工作流的输入数据。
    
    :param workflow_id: 工作流 ID（n8n 中对应 Webhook 路径）
    :param payload: 传递给工作流的数据（筛选条件等）
    """
    logger.info(f"手动触发工作流: {workflow_id}")

    # 通过 n8n Webhook 触发工作流
    # webhook_path 与工作流中 Webhook 节点配置的路径一致
    result = await n8n_client.trigger_workflow_webhook(
        webhook_path=f"procurement/{workflow_id}",
        payload=payload or {}
    )

    if result:
        return {"code": 200, "data": result, "message": "工作流已触发"}
    return {"code": 500, "data": None, "message": "触发失败，请检查 n8n 服务"}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  直接触发工作流（后端直接调用3个API，确保筛选条件生效）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.post("/trigger")
async def trigger_workflow(request: Request):
    """
    前端"触发工作流"按钮调用此接口。
    直接串联调用后端3个API（绕过n8n表达式问题）：
      1. query-inventory（按品类/SKU筛选库存）
      2. ai-analysis（AI计算建议采购量）
      3. create-review（创建审核单）
    """
    try:
        body = await request.json()
    except Exception:
        body = {}

    category_list = body.get("category_list", [])
    sku_filter = body.get("sku_list", [])  # 前端选中的SKU列表
    goods_type = body.get("goods_type", "old")
    safety_stock_days = body.get("safety_stock_days", 7)
    text_filter = body.get("text_filter", "")  # 文本筛选条件（飞书多维表格/手动输入）

    filter_desc = f"品类={category_list or '全部'}, SKU筛选={sku_filter or '无'}, 安全天数={safety_stock_days}"
    if text_filter:
        filter_desc += f", 文本指令='{text_filter[:30]}...'"  if len(text_filter) > 30 else f", 文本指令='{text_filter}'"
    logger.info(f"触发工作流（直接调用）: {filter_desc}")

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            # Step 1: 查询库存
            inv_resp = await client.post(
                "http://localhost:9002/api/v1/n8n/webhook/query-inventory",
                json={
                    "category_list": category_list,
                    "goods_type": goods_type,
                    "safety_stock_days": safety_stock_days
                }
            )
            if inv_resp.status_code != 200:
                return {"code": 500, "message": f"库存查询失败: HTTP {inv_resp.status_code}", "data": None}

            sku_list = inv_resp.json().get("data", {}).get("sku_list", [])
            logger.info(f"库存查询完成: {len(sku_list)} 条SKU")

            # Step 1.5: 如果前端指定了具体SKU，进一步过滤
            if sku_filter:
                sku_list = [s for s in sku_list if s.get("sku") in sku_filter]
                logger.info(f"SKU筛选后: {len(sku_list)} 条")

            if not sku_list:
                return {
                    "code": 200,
                    "data": {"review_id": "", "item_count": 0, "total_qty": 0},
                    "message": f"当前筛选条件下没有需要补货的商品（{filter_desc}）"
                }

            # Step 2: AI 分析（透传 text_filter，合并文本指令与自动计算）
            ai_payload = {
                "sku_list": sku_list,
                "business_type": "restock",
                "safety_stock_days": safety_stock_days,
                "text_filter": text_filter
            }
            ai_resp = await client.post(
                "http://localhost:9002/api/v1/n8n/webhook/ai-analysis",
                json=ai_payload
            )
            if ai_resp.status_code != 200:
                return {"code": 500, "message": f"AI分析失败: HTTP {ai_resp.status_code}", "data": None}

            suggestions = ai_resp.json().get("data", {}).get("suggestions", [])
            ai_data = ai_resp.json().get("data", {})
            text_applied = ai_data.get("text_applied_count", 0)
            text_skipped = ai_data.get("text_skipped_count", 0)
            logger.info(f"AI分析完成: {len(suggestions)} 条建议")
            if text_applied > 0:
                logger.info(f"文本指令已应用: {text_applied} 条, 其中跳过 {text_skipped} 条")

            # Step 3: 创建审核单
            cr_resp = await client.post(
                "http://localhost:9002/api/v1/n8n/webhook/create-review",
                json={
                    "suggestions": suggestions,
                    "trigger_type": "manual",
                    "workflow_run_id": ""
                }
            )
            if cr_resp.status_code != 200:
                return {"code": 500, "message": f"创建审核单失败: HTTP {cr_resp.status_code}", "data": None}

            cr_data = cr_resp.json().get("data", {})
            review_id = cr_data.get("review_id", "")
            item_count = cr_data.get("suggestion_count", len(suggestions))
            total_qty = cr_data.get("total_suggested_qty", 0)

            # 构建返回信息（包含文本指令应用情况）
            result_msg = f"✅ 审核单 {review_id} 已生成！共 {item_count} 条建议，总量 {total_qty} 件（{filter_desc}）"
            if text_applied > 0:
                result_msg += f"，其中 {text_applied} 条已应用文本指令"
            if text_skipped > 0:
                result_msg += f"，{text_skipped} 条被标记为不采购"

            return {
                "code": 200,
                "data": {
                    "review_id": review_id,
                    "total_qty": total_qty,
                    "item_count": item_count,
                    "filter": filter_desc,
                    "text_filter_applied": text_applied > 0,
                    "text_applied_count": text_applied,
                    "text_skipped_count": text_skipped
                },
                "message": result_msg
            }

    except Exception as e:
        logger.error(f"触发工作流失败: {e}")
        return {"code": 500, "message": f"触发失败: {str(e)}", "data": None}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  执行历史（代理 → n8n）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.get("/{workflow_id}/executions")
async def get_executions(
    workflow_id: str,
    status: Optional[str] = None,
    limit: int = 50,
    cursor: Optional[str] = None
):
    """
    获取工作流执行历史
    
    前端"运行历史"面板调用此接口，展示每次执行的结果。
    数据直接来自 n8n executions API。
    
    :param workflow_id: 工作流 ID
    :param status: 按状态过滤（success/error/waiting/running）
    :param limit: 返回数量
    :param cursor: 分页游标
    """
    result = await n8n_client.get_executions(
        workflow_id=workflow_id,
        status=status,
        limit=limit,
        cursor=cursor
    )
    return {
        "code": 200,
        "data": result.get("data", []),
        "next_cursor": result.get("nextCursor"),
    }


@router.get("/executions/{execution_id}")
async def get_execution_detail(execution_id: str):
    """
    获取单次执行的详细结果（每个节点的输入输出数据）
    
    前端点击某条执行记录时调用，展开查看每个节点执行详情。
    """
    detail = await n8n_client.get_execution(execution_id)
    if not detail:
        return {"code": 404, "data": None, "message": "执行记录不存在"}
    return {"code": 200, "data": detail}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  导入预置工作流
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@router.post("/import")
async def import_workflow(workflow_json: Dict[str, Any]):
    """
    导入预置的工作流定义到 n8n
    
    首次部署或更新工作流模板时调用。
    将项目 n8n-workflows/ 目录下的 JSON 定义导入到 n8n 实例中。
    """
    if not workflow_json.get("nodes"):
        template_path = Path(_project_root) / "n8n-workflows" / "采购补货工作流.json"
        workflow_json = json.loads(template_path.read_text(encoding="utf-8"))

    result = await n8n_client.import_workflow(workflow_json)
    if result:
        return {
            "code": 200,
            "data": {"id": result.get("id"), "name": result.get("name")},
            "message": "工作流导入成功"
        }
    return {"code": 500, "data": None, "message": "导入失败"}


@router.post("/import-template")
async def import_workflow_template(template: str = "采购补货工作流.json"):
    """
    按文件名导入项目 n8n-workflows/ 目录下的工作流模板。

    示例：
      /api/v1/procurement/workflow/import-template?template=外贸非标定制项目工作流.json
    """
    safe_name = Path(template).name
    template_path = Path(_project_root) / "n8n-workflows" / safe_name
    if not template_path.exists():
        return {"code": 404, "data": None, "message": f"工作流模板不存在: {safe_name}"}

    workflow_json = json.loads(template_path.read_text(encoding="utf-8"))
    result = await n8n_client.import_workflow(workflow_json)
    if result:
        return {
            "code": 200,
            "data": {"id": result.get("id"), "name": result.get("name")},
            "message": "工作流模板导入成功"
        }
    return {"code": 500, "data": None, "message": "导入失败"}
