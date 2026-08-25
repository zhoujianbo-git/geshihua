"""飞书机器人对话端到端验证

默认 dry-run：mock 掉飞书消息发送，只打印回复，不真发。
加 --live 参数：真实调用飞书 open API 发送（需 .env.dev 有效凭证）。

用法：
    python _verify_feishu_dialog_e2e.py            # dry-run
    python _verify_feishu_dialog_e2e.py --live     # 真发飞书
"""
import argparse
import asyncio
import json
import sys
from types import SimpleNamespace

from feishu_sdk.dialog import set_main_loop, _process_message, _send_text


def _mk_event(text: str, *, open_id="ou_test_dialog", chat_id="oc_test_dialog",
              chat_type="p2p", mentions=None):
    """构造 im.message.receive_v1 事件（简化对象）"""
    sender = SimpleNamespace(
        sender_type="user",
        sender_id=SimpleNamespace(open_id=open_id),
    )
    message = SimpleNamespace(
        chat_id=chat_id,
        chat_type=chat_type,
        message_type="text",
        content=json.dumps({"text": text}, ensure_ascii=False),
        mentions=mentions or [],
    )
    return SimpleNamespace(
        header=SimpleNamespace(event_type="im.message.receive_v1"),
        event=SimpleNamespace(sender=sender, message=message),
    )


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="真实发送飞书消息")
    args = parser.parse_args()

    print("=" * 60)
    print("  飞书机器人对话承接端到端验证")
    print(f"  模式：{'LIVE（真发飞书）' if args.live else 'DRY-RUN（不发送）'}")
    print("=" * 60)

    # 注册当前事件循环为主 loop（模拟 server startup 行为）
    set_main_loop(asyncio.get_running_loop())

    # 默认注入 mock 发送器，避免误发
    if not args.live:
        async def _dry_send(receive_id, text, receive_id_type="open_id"):
            print(f"\n  ── [飞书发送] receive_id={receive_id} type={receive_id_type} ──")
            print(text)
        import feishu_sdk.dialog as dialog
        dialog._send_text = _dry_send
        print("\n[0/1] 已注入 dry-run 发送器\n")

    test_cases = [
        ("单聊-问候", dict(text="你好", chat_type="p2p")),
        ("单聊-查订单", dict(text="帮我查一下订单 1234567890 到哪了", chat_type="p2p")),
        ("群聊-@机器人", dict(
            text="@_user_1 跑一下昨天对账",
            chat_type="group",
            chat_id="oc_test_group",
            mentions=[SimpleNamespace(key="_user_1")],
        )),
    ]

    for i, (name, kw) in enumerate(test_cases, 1):
        print(f"[{i}/{len(test_cases)}] {name}: {kw['text']!r}")
        ev = _extract_event_fields(_mk_event(**kw))
        # 直接跑处理协程（同 handle_message_event 投递后的执行体）
        await _process_message(ev)
        print()

    print("验证完成。")


def _extract_event_fields(data) -> dict:
    """复用 dialog._extract_event 得到结构化事件字段"""
    from feishu_sdk.dialog import _extract_event
    ev = _extract_event(data)
    if ev is None:
        raise RuntimeError("事件解析失败")
    return ev


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(0)
