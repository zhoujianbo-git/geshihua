"""
Harness 集成测试脚本
对比旧版 rag_chat 与新版 rag_chat_harness 的召回效果
"""

import sys
import os

# 设置 PYTHONPATH
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "agents", "知识Agent"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from knowledge_agent.services.rag_chain import rag_chat, rag_chat_harness


# ── 测试问题集（可替换为 data/eval_qa_pairs.json）──────────────
TEST_QUESTIONS = [
    "亚马逊新品上架广告预算投放标准与预警规则",
    "采购补货量是怎么计算的",
    "退货运费谁承担",
    "物流异常怎么处理",
    "财务审批流程是什么",
]


def run_comparison():
    """对比旧版和新版的检索结果"""
    print("\n" + "=" * 70)
    print("  RAG Harness 整改对比测试")
    print("  旧版 = rag_chat (单向量检索)  |  新版 = rag_chat_harness (全管线)")
    print("=" * 70)

    for i, question in enumerate(TEST_QUESTIONS, 1):
        print(f"\n{'─' * 70}")
        print(f"[问题 {i}] {question}")
        print(f"{'─' * 70}")

        # 旧版
        print("\n  【旧版 rag_chat】")
        try:
            old_result = rag_chat(question, user_id="admin")
            old_refs = old_result.get("reference_docs", [])
            print(f"    引用文档数: {len(old_refs)}")
            for ref in old_refs:
                print(f"    - {ref['source_file']}  (sim={ref['similarity']:.4f})")
            print(f"    AI回答前80字: {old_result['ai_answer'][:80]}...")
        except Exception as e:
            print(f"    ❌ 异常: {e}")

        # 新版
        print("\n  【新版 rag_chat_harness】")
        try:
            new_result = rag_chat_harness(question, user_id="admin")
            new_refs = new_result.get("reference_docs", [])
            intent = new_result.get("intent", "unknown")
            trace = new_result.get("pipeline_trace", {})
            print(f"    意图: {intent}")
            print(f"    检索路数: {len(trace.get('rewrite', []))}")
            print(f"    融合候选: {trace.get('recall_count', 0)} 条")
            print(f"    精排保留: {trace.get('rerank_kept', 0)} 条")
            print(f"    引用文档数: {len(new_refs)}")
            for ref in new_refs:
                print(f"    - {ref['source_file']}  (score={ref['similarity']:.4f})")
            print(f"    AI回答前80字: {new_result['ai_answer'][:80]}...")
        except Exception as e:
            print(f"    ❌ 异常: {e}")

    print("\n" + "=" * 70)
    print("  测试完成，对比上方结果判断 Harness 是否提升召回质量")
    print("=" * 70)


if __name__ == "__main__":
    run_comparison()
