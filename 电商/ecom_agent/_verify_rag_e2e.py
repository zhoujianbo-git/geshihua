"""RAG 端到端真实链路验证（临时脚本，跑完即删）

启动真实 MCP dispatch center + rag_server 子进程，模拟 3 轮对话：
1. "怎么退货"        → aftersale → RAG 退货政策
2. "配送要多久"      → service     → RAG 配送说明
3. "支持哪些支付方式" → service     → RAG FAQ
"""
from __future__ import annotations

import asyncio
import json

from agents.base_agent import _normalize_msg
from config.log_config import get_logger
from core.graph_registry import get_default_graph, shutdown
from core.state_schema import EcomState, default_state

logger = get_logger("verify_rag_e2e")

TEST_MESSAGES = [
    "怎么退货",
    "配送要多久",
    "支持哪些支付方式",
]


async def run_one_turn(graph, state: EcomState, user_input: str) -> EcomState:
    messages = list(state.get("messages") or [])
    messages.append({"role": "user", "content": user_input})
    state["messages"] = messages
    return await graph.ainvoke(state)


def _format_reply(state: EcomState) -> str:
    for m in reversed(state.get("messages") or []):
        d = _normalize_msg(m)
        if d["role"] == "assistant":
            return d["content"]
    return ""


async def main() -> None:
    print("=" * 70)
    print("  RAG 端到端真实链路验证（启动真实 MCP + rag_server 子进程）")
    print("=" * 70)

    print("\n[1/4] 初始化图与 MCP 调度中心（首次会启动 rag_server + 加载 BGE 模型，约 15-30s）...")
    try:
        graph = await get_default_graph()
    except Exception as e:
        print(f"[错误] 图初始化失败：{e}")
        return
    print("      图初始化完成")

    # 等待 RAG 后台预热完成（硅基流动 API + chroma 预热约 2s）
    print("      等待 RAG 后台预热完成（约 3s）...")
    await asyncio.sleep(3)
    print("      等待完成，开始测试")

    session_id = "sess_verify_rag"
    state: EcomState = default_state(user_id="U_VERIFY", session_id=session_id)

    for i, msg in enumerate(TEST_MESSAGES, start=1):
        print(f"\n[{i+1}/4] 用户: {msg}")
        try:
            state = await run_one_turn(graph, state, msg)
            routed = state.get("routed_agent", "?")
            reply = _format_reply(state)
            print(f"      [路由→{routed}] 小E: {reply}")
        except Exception as e:
            print(f"      [错误] 对话失败：{e}")
            import traceback
            traceback.print_exc()

    print("\n[4/4] 关闭 MCP 调度中心...")
    try:
        await shutdown()
    except (Exception, asyncio.CancelledError) as e:
        print(f"      (shutdown 警告，不影响验证结果：{type(e).__name__})")
    print("\n验证完成。")


if __name__ == "__main__":
    asyncio.run(main())
