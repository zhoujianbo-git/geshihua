"""
飞书多维表格（Bitable）Webhook 接收端点
──────────────────────────────────────────
接收飞书多维表格的自动化 Webhook 推送，
将任务文本存入 feishu_bitable_tasks 表，
供采购手动筛选弹窗读取并作为文本筛选条件触发工作流。

飞书多维表格 → 自动化流程 → HTTP Webhook → 本端点

业务流程设计：
  1. 采购人员每天采购前在飞书多维表格填写当天的采购任务
  2. 飞书自动化流程将新任务/修改任务推送到本系统
  3. 前端触发弹窗展示当天待处理任务
  4. 选择任务 → 触发工作流 → 自动标记为已处理
  5. 同一 record_id 重复推送时，只保留最新版本（去重）
  6. 处理完成后，可选回写飞书多维表格状态字段
"""

import sys
from pathlib import Path

_project_root = str(Path(__file__).resolve().parent.parent.parent.parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from fastapi import APIRouter, Request
from datetime import datetime, date
import logging
import json

from procurement_agent.core.db import execute_query, execute_insert

logger = logging.getLogger("feishu_bitable")

router = APIRouter(prefix="/api/v1/procurement/bitable", tags=["飞书多维表格"])


@router.post("/webhook")
async def receive_bitable_webhook(request: Request):
    """
    【飞书多维表格 Webhook 接收端点】
    
    飞书多维表格中新增/修改记录时，通过自动化 Webhook 推送到此端点。
    
    支持的飞书 Webhook 数据格式：
    {
      "event_type": "record.created" | "record.edited",
      "app_token": "xxx",
      "table_id": "xxx",
      "record_ids": ["recXXX"],
      "fields": {
        "任务内容": "减少积雪草舒缓爽肤水库存200件",
        "任务类型": "库存调整",
        "优先级": "紧急"
      }
    }
    
    也支持简单的自定义格式：
    {
      "task_content": "减少积雪草库存200件",
      "task_type": "inventory_adjust",
      "priority": "urgent"
    }
    """
    raw_body = await request.body()
    content_type = request.headers.get("content-type", "")
    logger.info(f"[飞书多维表格] Webhook 收到请求, Content-Type: {content_type}")
    logger.info(f"[飞书多维表格] Body: {raw_body[:2000]}")

    try:
        body = json.loads(raw_body) if raw_body else {}
    except Exception as e:
        logger.error(f"[飞书多维表格] JSON 解析失败: {e}")
        return {"code": 400, "message": f"JSON 解析失败: {e}"}

    # ━━━ 解析飞书 Webhook 数据 ━━━
    task_content = ""
    task_type = "inventory_adjust"
    priority = "normal"
    record_id = ""
    raw_data = body

    # 飞书官方 Webhook 格式
    if "fields" in body:
        fields = body.get("fields", {})
        task_content = (
            fields.get("任务内容", "")
            or fields.get("任务描述", "")
            or fields.get("内容", "")
            or fields.get("content", "")
        )
        task_type_raw = (
            fields.get("任务类型", "")
            or fields.get("类型", "")
            or fields.get("type", "")
        )
        priority_raw = (
            fields.get("优先级", "")
            or fields.get("priority", "")
        )
        
        # 映射任务类型
        type_map = {
            "库存调整": "inventory_adjust",
            "补货请求": "restock_request",
            "库存盘点": "stock_check",
            "inventory_adjust": "inventory_adjust",
            "restock_request": "restock_request",
            "stock_check": "stock_check",
        }
        task_type = type_map.get(task_type_raw, "inventory_adjust")

        # 映射优先级
        priority_map = {
            "紧急": "urgent", "高": "urgent",
            "普通": "normal", "正常": "normal",
            "低": "low",
            "urgent": "urgent", "normal": "normal", "low": "low",
        }
        priority = priority_map.get(priority_raw, "normal")

        # 记录 ID
        record_ids = body.get("record_ids", [])
        record_id = record_ids[0] if record_ids else ""

    # 简单自定义格式
    elif "task_content" in body:
        task_content = body.get("task_content", "")
        task_type = body.get("task_type", "inventory_adjust")
        priority = body.get("priority", "normal")
        record_id = body.get("record_id", "")

    if not task_content:
        return {"code": 400, "message": "缺少任务内容（task_content 或 fields.任务内容）"}

    # ━━━ 去重：同一 record_id 只保留最新版本 ━━━
    if record_id:
        existing = execute_query(
            """SELECT id, task_content, status FROM feishu_bitable_tasks
               WHERE record_id = :record_id AND status = 'pending'
               ORDER BY received_at DESC LIMIT 1""",
            {"record_id": record_id}
        )
        if existing:
            old_id = existing[0]["id"]
            old_content = existing[0].get("task_content", "")
            # 更新已有记录（保留最新内容）
            execute_insert(
                """UPDATE feishu_bitable_tasks
                   SET task_content = :content, task_type = :type, priority = :priority,
                       raw_data = :raw, received_at = :now
                   WHERE id = :id""",
                {
                    "content": task_content,
                    "type": task_type,
                    "priority": priority,
                    "raw": json.dumps(raw_data, ensure_ascii=False),
                    "now": datetime.now().isoformat(),
                    "id": old_id,
                }
            )
            logger.info(f"[飞书多维表格] 任务已更新(去重): record={record_id}, old='{old_content[:30]}', new='{task_content[:30]}'")
            return {
                "code": 200,
                "data": {"status": "updated", "id": old_id, "record_id": record_id,
                         "task_content": task_content, "task_type": task_type, "priority": priority},
                "message": f"✅ 飞书任务已更新（同一record_id覆盖旧版）: {task_content[:50]}"
            }

    # ━━━ 存入数据库 ━━━
    execute_insert(
        """INSERT INTO feishu_bitable_tasks
           (record_id, task_content, task_type, priority, source, raw_data, received_at)
           VALUES (:record_id, :task_content, :task_type, :priority, 'feishu_bitable', :raw_data, :now)""",
        {
            "record_id": record_id,
            "task_content": task_content,
            "task_type": task_type,
            "priority": priority,
            "raw_data": json.dumps(raw_data, ensure_ascii=False),
            "now": datetime.now().isoformat(),
        }
    )

    logger.info(f"[飞书多维表格] 任务已保存: type={task_type}, priority={priority}, content={task_content[:80]}")
    return {
        "code": 200,
        "data": {
            "status": "received",
            "task_content": task_content,
            "task_type": task_type,
            "priority": priority,
        },
        "message": f"✅ 飞书多维表格任务已接收: {task_content[:50]}"
    }


@router.get("/tasks")
async def list_bitable_tasks(
    status: str = "pending",
    limit: int = 20,
    today_only: bool = True,
    date_from: str = "",
    date_to: str = ""
):
    """
    查询飞书多维表格任务列表
    前端触发弹窗打开时调用，获取最新的待处理任务作为筛选条件

    参数：
      - status: 筛选状态（pending/processed/ignored），空=全部
      - limit: 最大返回数量
      - today_only: True=只返回今天的任务（默认），False=不限制日期
      - date_from: 起始日期（格式 2026-07-15），覆盖 today_only
      - date_to: 结束日期（格式 2026-07-15）
    """
    conditions = []
    params = {}
    if status:
        conditions.append("status = :status")
        params["status"] = status

    # 日期过滤
    if date_from:
        conditions.append("DATE(received_at) >= :date_from")
        params["date_from"] = date_from
    elif date_to:
        conditions.append("DATE(received_at) <= :date_to")
        params["date_to"] = date_to
    elif today_only:
        conditions.append("DATE(received_at) = :today")
        params["today"] = date.today().isoformat()

    where = " AND ".join(conditions) if conditions else "1=1"
    rows = execute_query(
        f"""SELECT id, record_id, task_content, task_type, priority, status,
                   processed_review_id, received_at
            FROM feishu_bitable_tasks
            WHERE {where}
            ORDER BY received_at DESC
            LIMIT :limit""",
        {**params, "limit": limit}
    )
    for r in rows:
        for k in ("received_at",):
            if k in r and r[k] and hasattr(r[k], "isoformat"):
                r[k] = r[k].isoformat()

    return {"code": 200, "data": rows, "total": len(rows)}


@router.post("/mark-processed")
async def mark_task_processed(request: Request):
    """
    标记飞书多维表格任务为已处理
    触发工作流后调用，关联审核单号

    支持可选回写飞书多维表格（需要在 .env 中配置飞书应用凭证）
    """
    body = await request.json()
    task_id = body.get("task_id")
    review_id = body.get("review_id", "")

    if not task_id:
        return {"code": 400, "message": "缺少 task_id"}

    # 更新本地数据库
    execute_insert(
        """UPDATE feishu_bitable_tasks
           SET status = 'processed', processed_review_id = :review_id, processed_at = :now
           WHERE id = :task_id""",
        {"review_id": review_id, "now": datetime.now().isoformat(), "task_id": task_id}
    )

    # 尝试回写飞书多维表格状态字段
    # 获取该任务的 record_id
    task_rows = execute_query(
        "SELECT record_id FROM feishu_bitable_tasks WHERE id = :id",
        {"id": task_id}
    )
    if task_rows and task_rows[0].get("record_id"):
        record_id = task_rows[0]["record_id"]
        _try_update_feishu_bitable_status(record_id, review_id)

    return {"code": 200, "message": f"✅ 任务 {task_id} 已标记为已处理"}


def _try_update_feishu_bitable_status(record_id: str, review_id: str = ""):
    """
    尝试通过飞书 API 回写多维表格的"状态"字段为"已处理"
    
    需要在 .env 中配置：
      FEISHU_APP_ID=cli_xxx
      FEISHU_APP_SECRET=xxx
      FEISHU_BITABLE_APP_TOKEN=bascnXXX     # 多维表格 app_token
      FEISHU_BITABLE_TABLE_ID=tblXXX       # 数据表 table_id

    如果未配置，则跳过回写（不影响本地标记）
    """
    import os
    from config.config import BASE_DIR
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / ".env", override=True)

    app_id = os.getenv("FEISHU_APP_ID", "")
    app_secret = os.getenv("FEISHU_APP_SECRET", "")
    app_token = os.getenv("FEISHU_BITABLE_APP_TOKEN", "")
    table_id = os.getenv("FEISHU_BITABLE_TABLE_ID", "")

    if not all([app_id, app_secret, app_token, table_id]):
        logger.info("[飞书多维表格] 未配置飞书API凭证，跳过回写（本地已标记已处理）")
        return False

    try:
        import httpx

        # 1. 获取 tenant_access_token
        token_resp = httpx.post(
            "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
            json={"app_id": app_id, "app_secret": app_secret},
            timeout=10
        )
        if token_resp.status_code != 200:
            logger.warning(f"[飞书多维表格] 获取token失败: {token_resp.text}")
            return False
        token = token_resp.json().get("tenant_access_token", "")

        # 2. 更新记录状态字段
        update_url = f"https://open.feishu.cn/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/records/{record_id}"
        update_resp = httpx.put(
            update_url,
            json={"fields": {"状态": "已处理"}},
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            timeout=10
        )
        if update_resp.status_code == 200:
            logger.info(f"[飞书多维表格] 回写成功: record={record_id}, status=已处理")
            return True
        else:
            logger.warning(f"[飞书多维表格] 回写失败: {update_resp.text}")
            return False

    except Exception as e:
        logger.warning(f"[飞书多维表格] 回写异常（不影响本地状态）: {e}")
        return False


@router.post("/test-push")
async def test_push_task(request: Request):
    """
    测试端点：模拟飞书多维表格推送任务
    用于开发测试，模拟飞书 Webhook 发送数据
    """
    body = await request.json()
    task_content = body.get("task_content", "测试任务：减少积雪草舒缓爽肤水库存200件")
    task_type = body.get("task_type", "inventory_adjust")
    priority = body.get("priority", "normal")

    execute_insert(
        """INSERT INTO feishu_bitable_tasks
           (record_id, task_content, task_type, priority, source, raw_data, received_at)
           VALUES (:record_id, :task_content, :task_type, :priority, 'test', :raw_data, :now)""",
        {
            "record_id": f"test-{datetime.now().strftime('%H%M%S')}",
            "task_content": task_content,
            "task_type": task_type,
            "priority": priority,
            "raw_data": json.dumps({"test": True, "task_content": task_content}, ensure_ascii=False),
            "now": datetime.now().isoformat(),
        }
    )

    return {"code": 200, "message": f"✅ 测试任务已推送: {task_content[:50]}"}


@router.post("/daily-notify")
async def daily_task_notification(request: Request = None):
    """
    【采购任务完成通知】
    审核通过后发送已完成任务列表到飞书主管群，提醒主管在飞书多维表格中修改任务状态

    触发方式：
      1. 审核通过后自动调用（主要场景）：携带 review_id 参数
      2. 手动调用（不带参数）：发送今日所有待处理任务

    Body参数（可选）：
      - review_id: 审核单号，有则只发送该审核单关联的任务
    """
    import os
    import httpx
    from dotenv import load_dotenv
    from config.config import BASE_DIR
    load_dotenv(BASE_DIR / ".env", override=True)

    webhook_url = os.getenv("FEISHU_WEBHOOK_URL", "")
    if not webhook_url:
        logger.warning("[任务通知] 未配置 FEISHU_WEBHOOK_URL，跳过发送")
        return {"code": 400, "message": "未配置 FEISHU_WEBHOOK_URL"}

    # 解析请求参数
    review_id = ""
    if request:
        try:
            body = await request.json()
            review_id = body.get("review_id", "")
        except Exception:
            pass

    today = date.today().isoformat()

    # 根据是否有 review_id 查询不同范围的任务
    if review_id:
        # 审核通过场景：查询该审核单关联的任务
        rows = execute_query(
            """SELECT id, record_id, task_content, task_type, priority, received_at, status
               FROM feishu_bitable_tasks
               WHERE processed_review_id = :review_id
               ORDER BY priority DESC, received_at ASC""",
            {"review_id": review_id}
        )
        title = f"✅ 采购审核通过 — 请更新任务状态 ({review_id})"
        template = "green"
    else:
        # 手动调用场景：查询今日所有待处理任务
        rows = execute_query(
            """SELECT id, record_id, task_content, task_type, priority, received_at, status
               FROM feishu_bitable_tasks
               WHERE status = 'pending' AND DATE(received_at) = :today
               ORDER BY priority DESC, received_at ASC""",
            {"today": today}
        )
        title = f"📝 今日采购任务提醒 ({today})"
        template = "orange"

    urgent_count = sum(1 for r in rows if r.get("priority") == "urgent")

    # 构建飞书卡片消息
    if rows:
        task_lines = []
        for i, r in enumerate(rows, 1):
            priority_icon = "🔴" if r["priority"] == "urgent" else "🟡" if r["priority"] == "normal" else "⚪"
            type_text = {"inventory_adjust": "库存调整", "restock_request": "补货请求", "stock_check": "库存盘点"}.get(r["task_type"], r["task_type"])
            time_str = r["received_at"].strftime("%H:%M") if hasattr(r["received_at"], "strftime") else str(r["received_at"])[11:16]
            task_lines.append(f"{priority_icon} **{i}. {r['task_content']}**\n    类型: {type_text} | 时间: {time_str}")

        task_text = "\n".join(task_lines)
    else:
        task_text = "✅ 暂无相关任务"

    # 根据场景生成不同的操作指引
    if review_id:
        guide_text = (
            "💡 **操作指引:**\n"
            f"采购审核单 **{review_id}** 已通过，以上任务已处理完成。\n"
            "请在飞书多维表格中将对应任务的状态改为「✅已处理」，便于区分新旧任务。"
        )
    else:
        guide_text = (
            "💡 **操作指引:**\n"
            "1. 打开采购系统 → 触发工作流弹窗\n"
            "2. 选择今日任务作为筛选条件\n"
            "3. 确认触发AI分析 → 生成审核单\n"
            "4. 处理完成后在飞书多维表格中将任务状态改为「已处理」"
        )

    card = {
        "msg_type": "interactive",
        "card": {
            "header": {
                "title": {"tag": "plain_text", "content": title},
                "template": template
            },
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": (
                            f"**任务数: {len(rows)} 条**"
                            f"{f' (其中🔴紧急 {urgent_count} 条)' if urgent_count > 0 else ''}\n\n"
                            f"{task_text}"
                        )
                    }
                },
                {"tag": "hr"},
                {
                    "tag": "div",
                    "text": {"tag": "lark_md", "content": guide_text}
                },
                {
                    "tag": "note",
                    "elements": [
                        {
                            "tag": "plain_text",
                            "content": f"发送时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | 自动提醒，请及时处理"
                        }
                    ]
                }
            ]
        }
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(webhook_url, json=card)

        if resp.status_code == 200:
            result = resp.json()
            if result.get("code") == 0 or result.get("StatusCode") == 0:
                logger.info(f"[任务通知] 飞书卡片发送成功: {len(rows)} 条任务")
                return {
                    "code": 200,
                    "data": {"task_count": len(rows), "urgent_count": urgent_count,
                             "review_id": review_id, "sent_at": datetime.now().isoformat()},
                    "message": f"✅ 已发送任务通知到飞书群: {len(rows)} 条"
                }
            else:
                logger.warning(f"[任务通知] 飞书API返回异常: {result}")
                return {"code": 500, "message": f"飞书API返回异常: {result}"}
        else:
            logger.warning(f"[任务通知] 飞书Webhook HTTP {resp.status_code}")
            return {"code": 500, "message": f"飞书Webhook HTTP {resp.status_code}"}

    except Exception as e:
        logger.error(f"[任务通知] 发送失败: {e}")
        return {"code": 500, "message": f"发送失败: {e}"}


@router.get("/daily-summary")
async def get_daily_summary():
    """
    获取今日采购任务汇总（前端/测试调用）
    """
    today = date.today().isoformat()

    pending = execute_query(
        "SELECT COUNT(*) as cnt FROM feishu_bitable_tasks WHERE status='pending' AND DATE(received_at)=:today",
        {"today": today}
    )
    processed = execute_query(
        "SELECT COUNT(*) as cnt FROM feishu_bitable_tasks WHERE status='processed' AND DATE(received_at)=:today",
        {"today": today}
    )

    pending_count = pending[0]["cnt"] if pending else 0
    processed_count = processed[0]["cnt"] if processed else 0

    return {
        "code": 200,
        "data": {
            "date": today,
            "pending_count": pending_count,
            "processed_count": processed_count,
            "total_today": pending_count + processed_count
        }
    }
