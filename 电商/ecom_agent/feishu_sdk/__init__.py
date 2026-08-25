"""飞书 SDK 能力收拢：长连接 + 告警推送 + 机器人对话"""
from .ws_client import get_ws_status, start_feishu_ws, stop_feishu_ws
from .alert import push_sync_report, push_diff_alert, save_diffs
from .dialog import handle_message_event, set_main_loop

__all__ = [
    "get_ws_status",
    "start_feishu_ws",
    "stop_feishu_ws",
    "push_sync_report",
    "push_diff_alert",
    "save_diffs",
    "handle_message_event",
    "set_main_loop",
]
