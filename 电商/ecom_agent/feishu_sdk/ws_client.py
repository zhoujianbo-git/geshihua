"""飞书长连接客户端

使用飞书 SDK (lark-oapi) 建立 WebSocket 长连接，接收两类事件：
    1. 审批实例状态变更事件（approval.instance.status.changed.v4）→ 转发 n8n
    2. 机器人对话事件（im.message.receive_v1）→ feishu_sdk/dialog 承接对话

启动方式：在 FastAPI startup 中调用 start_feishu_ws()
"""
from __future__ import annotations

import threading
from typing import Any

import httpx

from config.log_config import get_logger
from config.settings import settings

logger = get_logger("feishu_ws")

_ws_thread: threading.Thread | None = None
_last_error: str | None = None


def _handle_approval_event(data: Any) -> None:
    """处理审批实例状态变更事件

    方案 B：后端本地处理，不再转发 n8n。
    把审批回流协程投递到主事件循环（resolve_approval 需要 async 推送），
    由主 loop 完成：按 instance_code 唤醒 intervention + 写 session + 推售后群。
    """
    try:
        header = getattr(data, "header", None)
        event = getattr(data, "event", None)

        instance_code = getattr(event, "instance_code", "") if event else ""
        status = getattr(event, "status", "") if event else ""
        start_user = getattr(event, "start_user", None) if event else None
        operator = getattr(start_user, "open_id", "") if start_user else ""
        event_type = getattr(header, "event_type", "") if header else ""

        logger.info(
            "收到审批事件: type=%s instance=%s status=%s",
            event_type, instance_code, status,
        )

        if not instance_code:
            logger.warning("审批事件缺少 instance_code，跳过")
            return

        # 投递到主事件循环执行审批回流（跨线程不能直接 await）
        from .dialog import submit_to_main_loop
        from feishu_sdk.approval import resolve_approval

        submit_to_main_loop(resolve_approval(instance_code, status, operator))
    except Exception as e:
        logger.error("处理审批事件失败: %s", e, exc_info=True)


def start_feishu_ws() -> None:
    """在后台守护线程中启动飞书 WebSocket 长连接

    lark.ws.Client.start() 设计为主线程阻塞调用，且 SDK 在 import 时
    用模块级 asyncio.get_event_loop() 绑定事件循环，Client.__init__
    中的 asyncio.Lock() 也会绑定当前循环。为避免与 uvicorn 主循环
    冲突，把所有 lark 相关代码（import / Client 创建 / start）全部放
    到子线程内执行：先创建独立事件循环并 set_event_loop，再 import
    与创建 Client，确保 SDK 模块级 loop 与 Lock 都绑定到子线程循环。
    """
    global _ws_thread, _last_error
    _last_error = None

    if _ws_thread and _ws_thread.is_alive():
        logger.warning("飞书长连接已在运行")
        return

    if not settings.FEISHU_APP_ID or not settings.FEISHU_APP_SECRET:
        logger.warning("飞书 APP_ID/APP_SECRET 未配置，跳过长连接启动")
        return

    def _run() -> None:
        global _last_error
        import asyncio
        try:
            # 1. 子线程先创建独立事件循环并设为当前循环
            new_loop = asyncio.new_event_loop()
            asyncio.set_event_loop(new_loop)

            # 2. 在新循环上下文中 import lark SDK，使模块级 loop
            #    和后续 Client 的 asyncio.Lock 都绑定到 new_loop
            import lark_oapi as lark
            import lark_oapi.ws.client as _ws_mod
            _ws_mod.loop = new_loop

            # 3. 注册事件处理器（审批实例状态变更 v4 + 机器人对话 v1）
            from . import dialog as _dialog
            event_handler = (
                lark.EventDispatcherHandler.builder("", "")
                .register_p2_approval_instance_status_changed_v4(_handle_approval_event)
                .register_p2_im_message_receive_v1(_dialog.handle_message_event)
                .build()
            )

            # 4. 构建 WebSocket 客户端（在子线程内创建，Lock 绑定 new_loop）
            cli = lark.ws.Client(
                settings.FEISHU_APP_ID,
                settings.FEISHU_APP_SECRET,
                event_handler=event_handler,
                log_level=lark.LogLevel.INFO,
            )

            logger.info("飞书长连接启动中... (app_id=%s)", settings.FEISHU_APP_ID)
            # 5. 阻塞调用，SDK 在此循环上运行直到进程结束
            cli.start()
        except Exception as e:
            _last_error = str(e)
            logger.error("飞书长连接异常退出: %s", e, exc_info=True)

    _ws_thread = threading.Thread(target=_run, daemon=True, name="feishu-ws")
    _ws_thread.start()
    logger.info("飞书长连接线程已启动 (app_id=%s)", settings.FEISHU_APP_ID)


def stop_feishu_ws() -> None:
    """停止飞书长连接（守护线程会随主进程退出）"""
    global _ws_thread
    _ws_thread = None
    logger.info("飞书长连接已停止")


def get_ws_status() -> dict:
    """飞书长连接运行状态（供控制台展示）

    返回 {configured, thread_running, last_error}：
    - configured: APP_ID/APP_SECRET 是否已配置
    - thread_running: 长连接守护线程是否存活
    - last_error: 最近一次异常退出原因（无则 None）
    """
    configured = bool(settings.FEISHU_APP_ID and settings.FEISHU_APP_SECRET)
    thread_running = _ws_thread is not None and _ws_thread.is_alive()
    return {
        "configured": configured,
        "thread_running": thread_running,
        "last_error": _last_error,
    }
