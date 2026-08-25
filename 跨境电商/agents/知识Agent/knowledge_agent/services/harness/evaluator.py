"""
RAG 评估框架
构建测试集，量化衡量召回准确率（Recall@K）、排序质量（MRR）
"""

import json
import time
from typing import List, Dict
from pathlib import Path

# 测试集路径
EVAL_DATA_FILE = Path(__file__).parent.parent.parent.parent.parent.parent / "data" / "eval_qa_pairs.json"


def load_eval_data(file_path: str = None) -> List[Dict]:
    """
    加载评估测试集
    
    eval_qa_pairs.json 格式：
    [
      {
        "question": "亚马逊广告预算超标的预警阈值是多少",
        "expected_source": "广告投放SOP.pdf",
        "expected_keywords": ["ACOS", "预警", "预算上限"],
        "category": "运营"
      }
    ]
    """
    path = Path(file_path) if file_path else EVAL_DATA_FILE
    if not path.exists():
         print(f"[Evaluator] 测试集不存在: {path}，请先创建")
         return []
    with open(path, "r", encoding="utf-8") as f:
         return json.load(f)

def evaluate_rag(rag_fn, qa_pairs: List[Dict] = None) -> Dict:
    """
    运行完整评估
    
    Args:
        rag_fn:   问答函数（接收 question，返回含 reference_docs 的结果）
                  可以是 rag_chat_harness 或旧的 rag_chat
        qa_pairs: 测试集，不传则从文件加载
    
    Returns:
        {
            "recall@4": 0.85,    # Top-4 结果命中正确答案的比例
            "recall@8": 0.92,    # Top-8 结果命中正确答案的比例
            "mrr": 0.75,         # 正确答案排名倒数的均值
            "total": 50,         # 测试条数
            "elapsed_sec": 120   # 总耗时（秒）
        }
    """  
    if qa_pairs is None:
        qa_pairs = load_eval_data() 

    if not qa_pairs:
        return {"error": "测试集为空"} 
    metrics = {"recall@4": 0.0, "recall@8": 0.0, "mrr": 0.0, "total": len(qa_pairs)}
    start_time = time.time()

    for i, qa in enumerate(qa_pairs):
        question = qa["question"]
        expected_source = qa.get("expected_source", "")

        try:
            result = rag_fn(question)
            ref_docs = result.get("reference_docs", [])
            sources = [doc.get("source_file", "") for doc in ref_docs]

            # Recall@4：Top-4 中是否包含期望文档
            if expected_source and expected_source in sources[:4]:
                metrics["recall@4"] += 1.0

            # Recall@8：Top-8 中是否包含期望文档
            if expected_source and expected_source in sources[:8]:
                metrics["recall@8"] += 1.0

            # MRR：第一个匹配结果的排名倒数
            if expected_source:
                for rank, src in enumerate(sources, start=1):
                    if src == expected_source:
                        metrics["mrr"] += 1.0 / rank
                        break

            print(f"  [{i+1}/{len(qa_pairs)}] Q: {question[:20]}...  ✅" if expected_source in sources[:4] else
                  f"  [{i+1}/{len(qa_pairs)}] Q: {question[:20]}...  ❌ 未命中")

        except Exception as e:
            print(f"  [{i+1}/{len(qa_pairs)}] Q: {question[:20]}...  ⚠️ 异常: {e}")

    # 取均值
    for key in ["recall@4", "recall@8", "mrr"]:
        metrics[key] = round(metrics[key] / metrics["total"], 3)

    metrics["elapsed_sec"] = round(time.time() - start_time, 1)

    print("\n" + "=" * 50)
    print("RAG 评估结果")
    print(f"  测试条数  : {metrics['total']}")
    print(f"  Recall@4  : {metrics['recall@4']:.1%}")
    print(f"  Recall@8  : {metrics['recall@8']:.1%}")
    print(f"  MRR       : {metrics['mrr']:.3f}")
    print(f"  总耗时    : {metrics['elapsed_sec']}s")
    print("=" * 50)

    return metrics


def build_eval_template():
    """生成评估测试集模板文件（手动填充后使用）"""
    template = [
        {
            "question": "亚马逊广告预算超标的预警阈值是多少",
            "expected_source": "广告投放SOP.pdf",
            "expected_keywords": ["ACOS", "预警", "预算"],
            "category": "运营"
        },
        {
            "question": "采购补货量是怎么计算的",
            "expected_source": "采购补货规则说明.docx",
            "expected_keywords": ["补货量", "安全库存", "销售预测"],
            "category": "采购"
        },
        {
            "question": "退货运费谁承担",
            "expected_source": "售后退货政策.md",
            "expected_keywords": ["退货运费", "承担方", "7天无理由"],
            "category": "客服"
        }
    ]
    EVAL_DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(EVAL_DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(template, f, ensure_ascii=False, indent=2)
    print(f"[Evaluator] 模板已生成: {EVAL_DATA_FILE}")
    print("请手动扩充到 50 条以上，覆盖各业务板块")

