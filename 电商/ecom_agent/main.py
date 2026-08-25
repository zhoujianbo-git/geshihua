"""电商 Agent CLI 交互式入口

启动后进入控制台对话模式，输入文字即可测试完整工作流。

用法：
    

命令：
    /exit 或 /quit  退出
    /reset          清空当前会话历史
    /history        查看消息历史
    /state          查看完整状态

参考 docs/大纲.md 阶段 3.3。
"""

from __future__ import annotations

import asyncio
import sys
import uuid

from agents.base_agent import _normalize_msg
from config.log_config import get_logger
from core.graph_registry import get_default_graph, shutdown
from core.state_schema import EcomState, default_state


logger = get_logger("main")


HELP_TEXT = """
可用命令：
  /exit, /quit  退出
  /reset        清空当前会话历史
  /history      查看消息历史
  /state        查看完整状态
  /help         显示此帮助
"""


def _print_banner() -> None:
    print("=" * 60)
    print("  电商客服 Agent - 交互式控制台")
    print("=" * 60)
    print("输入消息开始对话，输入 /exit 退出，/help 查看命令")
    print("-" * 60)


def _format_reply(state: EcomState) -> str:
    """从状态中提取最后一条 assistant 消息"""
    messages = state.get("messages") or []
    for m in reversed(messages):
        d = _normalize_msg(m)
        if d["role"] == "assistant":
            return d["content"]
    return ""


def _print_history(state: EcomState) -> None:
    messages = state.get("messages") or []
    if not messages:
        print("  （无历史消息）")
        return
    for m in messages:
        d = _normalize_msg(m)
        role = d["role"] or "?"
        content = d["content"]
        label = {"user": "你", "assistant": "小E"}.get(role, role)
        print(f"  [{label}] {content}")


def _print_state(state: EcomState) -> None:
    import json
    # 只打印关键字段，messages 单独显示
    snapshot = {k: v for k, v in state.items() if k != "messages"}
    print("  状态摘要：")
    print(json.dumps(snapshot, ensure_ascii=False, indent=2, default=str))


async def chat_turn(graph, state: EcomState, user_input: str) -> EcomState:
    """单轮对话：把用户消息加入 state，跑图，返回新 state"""
    # 追加用户消息
    messages = list(state.get("messages") or [])
    messages.append({"role": "user", "content": user_input})
    state["messages"] = messages

    # 调用图
    result = await graph.ainvoke(state)
    return result


async def run_repl() -> None:
    """启动交互式控制台"""
    _print_banner()

    # 初始化图（async）
    try:
        graph = await get_default_graph()
        logger.info("graph_initialized")
    except Exception as e:
        logger.error(f"graph_init_failed: {e}")
        print(f"[错误] 图初始化失败：{e}")
        print("提示：请检查 .env.dev 中 LLM 配置与 mcp/mcp_config.yaml。")
        return

    # 初始化会话状态
    session_id = f"sess_{uuid.uuid4().hex[:8]}"
    user_id = "U_CLI"
    state: EcomState = default_state(user_id=user_id, session_id=session_id)
    print(f"  会话已建立：{session_id}")
    print()

    try:
        while True:
            try:
                user_input = input("你: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n再见！")
                break

            if not user_input:
                continue

            # 命令处理
            if user_input.startswith("/"):
                cmd = user_input.lower()
                if cmd in ("/exit", "/quit"):
                    print("小E: 感谢您的咨询，再见！")
                    break
                if cmd == "/reset":
                    state = default_state(user_id=user_id, session_id=session_id)
                    print("  （会话已重置）")
                    continue
                if cmd == "/history":
                    _print_history(state)
                    continue
                if cmd == "/state":
                    _print_state(state)
                    continue
                if cmd == "/help":
                    print(HELP_TEXT)
                    continue
                print(f"  未知命令：{user_input}，输入 /help 查看可用命令")
                continue

            # 正常对话
            try:
                state = await chat_turn(graph, state, user_input)
                reply = _format_reply(state)
                routed = state.get("routed_agent", "?")
                print(f"[{routed}] 小E: {reply}")
            except Exception as e:
                logger.error(f"chat_turn_failed: {e}", exc_info=True)
                print(f"[错误] 对话失败：{e}")
                print("  输入 /reset 可重置会话")

            print()
    finally:
        # 关闭 MCP 调度中心
        await shutdown()
        logger.info("shutdown_complete")


def main() -> None:
    """入口函数"""
    try:
        asyncio.run(run_repl())
    except KeyboardInterrupt:
        print("\n已退出")


if __name__ == "__main__":
    main()
