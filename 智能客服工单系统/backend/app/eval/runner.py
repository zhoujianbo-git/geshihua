#!/usr/bin/env python3
"""M2+ 评测运行器：golden_qa 检索评测

用法：
    python -m app.eval.runner --task retrieval
    python -m app.eval.runner --task retrieval --limit 10

评测指标（对每条 golden_qa）：
    Recall@5：检索 Top5 中是否命中 doc_title 对应文档的块
    KeywordHit：答案是否包含 expected_keywords（M2 生成答案后跑）

当前 M1 阶段：检索服务未实现，跑一个"文档存在性"预检，
确保数据集本身完整（文档文件都在、QA 引用的文档存在）。
"""
import argparse
import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"


def norm(s: str) -> str:
    """空白归一化：去掉所有空白字符（中文检索关键词匹配的标准预处理）。

    '12 个月' == '12个月'，避免 QA 关键词因空格差异误报 miss。
    """
    return re.sub(r"\s+", "", s)


def load_jsonl(path: Path) -> list[dict]:
    items = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                items.append(json.loads(line))
    return items


def precheck_dataset() -> dict:
    """M1 预检：数据集完整性"""
    results = {"checks": [], "passed": True}

    # 1. golden_qa
    qa_path = DATA_DIR / "eval" / "golden_qa.jsonl"
    if not qa_path.exists():
        results["checks"].append(("golden_qa.jsonl 存在", False, "文件不存在"))
        results["passed"] = False
    else:
        qa = load_jsonl(qa_path)
        results["checks"].append(("golden_qa.jsonl 存在", True, f"{len(qa)} 条"))
        if len(qa) != 100:
            results["checks"].append(("golden_qa 数量 = 100", False, f"实际 {len(qa)}"))
            results["passed"] = False

        # 字段完整性
        bad = [q["id"] for q in qa if not q.get("question") or not q.get("doc_title")]
        results["checks"].append(("golden_qa 字段完整", len(bad) == 0,
                                  f"{len(bad)} 条缺字段" if bad else "OK"))

        # 引用的文档是否存在
        raw = DATA_DIR / "raw"
        missing = set()
        for q in qa:
            doc = q["doc_title"]
            hits = list(raw.rglob(doc))
            if not hits:
                missing.add(doc)
        results["checks"].append(("golden_qa 引用文档全部存在", len(missing) == 0,
                                  f"缺失: {missing}" if missing else "OK"))

    # 2. golden_intent
    intent_path = DATA_DIR / "eval" / "golden_intent.jsonl"
    if not intent_path.exists():
        results["checks"].append(("golden_intent.jsonl 存在", False, "文件不存在"))
        results["passed"] = False
    else:
        intent = load_jsonl(intent_path)
        results["checks"].append(("golden_intent.jsonl 存在", True, f"{len(intent)} 条"))

    # 3. 原始文档统计
    md_files = list(DATA_DIR.rglob("*.md"))
    results["checks"].append(("原始文档数量 = 20", len(md_files) == 20,
                              f"实际 {len(md_files)}"))

    return results


def cmd_retrieval(limit: int | None = None) -> int:
    """检索评测：对 golden_qa 跑 hybrid_retrieve，计算 Recall@5。

    判定：Top5 中是否有块来自 expected doc_title 对应文档。
    """
    try:
        from app.core.rag.retrieval.retriever import hybrid_retrieve
    except ImportError as e:
        print(f"检索模块未就绪: {e}")
        return 1

    qa_path = DATA_DIR / "eval" / "golden_qa.jsonl"
    qa = load_jsonl(qa_path)
    if limit:
        qa = qa[:limit]

    hits = 0
    misses: list[tuple] = []
    for q in qa:
        results = hybrid_retrieve(q["question"], top_k=5)
        expected = q["doc_title"].replace(".md", "")
        # Top5 中任意一块属于期望文档即算命中
        hit = any(r.doc_title == expected for r in results)
        if hit:
            hits += 1
        else:
            got = [r.doc_title for r in results[:3]]
            misses.append((q["id"], q["question"][:20], expected, got))

    recall = hits / len(qa) if qa else 0
    print(f"Recall@5 = {recall:.3f} ({hits}/{len(qa)})")
    if misses:
        print(f"\nmiss 明细（前 10）:")
        for mid, q, exp, got in misses[:10]:
            print(f"  #{mid} [{q}] 期望:{exp} 实际:{got}")
    return 0 if recall >= 0.85 else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="评测运行器")
    parser.add_argument("--task", choices=["retrieval", "precheck"], default="precheck")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    if args.task == "precheck":
        res = precheck_dataset()
        print("=" * 56)
        print("M1 数据集预检")
        print("=" * 56)
        for name, ok, detail in res["checks"]:
            print(f"[{'OK  ' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""))
        total = len(res["checks"])
        passed = sum(1 for _, ok, _ in res["checks"] if ok)
        print(f"\n通过: {passed}/{total}")
        sys.exit(0 if res["passed"] else 1)
    elif args.task == "retrieval":
        sys.exit(cmd_retrieval(args.limit))
    else:
        print("未知任务")
        sys.exit(1)


if __name__ == "__main__":
    main()
