"""M5 数据同步 Agent 端到端验证"""
import asyncio
from core.graph_registry import get_default_graph, shutdown
from core.state_schema import default_state
from business.sync_data.gen_mock_data import main as gen_mock
from business.sync_data.db import init_db


async def main():
    print("=" * 60)
    print("  M5 数据同步 Agent 端到端验证")
    print("=" * 60)

    print("[1/4] 生成 mock 数据（3 天）...")
    gen_mock(days=3)

    print("[2/4] 初始化 SQLite...")
    init_db()

    print("[3/4] 启动对话图...")
    graph = await get_default_graph()
    state = default_state(user_id="U_TEST", session_id="sess_sync")

    test_cases = [
        "跑一下昨天对账",
        "昨天销售额多少",
        "刚才那个异常给我看看",
    ]

    for i, msg in enumerate(test_cases, 1):
        print(f"\n[{i}/3] 用户: {msg}")
        messages = list(state.get("messages") or [])
        messages.append({"role": "user", "content": msg})
        state["messages"] = messages
        state = await graph.ainvoke(state)
        routed = state.get("routed_agent", "?")
        from agents.base_agent import _normalize_msg
        reply = ""
        for m in reversed(state.get("messages") or []):
            d = _normalize_msg(m)
            if d["role"] == "assistant":
                reply = d["content"]
                break
        print(f"      [路由→{routed}] 小E: {reply[:150]}")

    print("\n[4/4] 关闭调度中心...")
    try:
        await shutdown()
    except (Exception, asyncio.CancelledError) as e:
        print(f"      (shutdown 警告: {type(e).__name__})")
    print("\n验证完成。")


if __name__ == "__main__":
    asyncio.run(main())
