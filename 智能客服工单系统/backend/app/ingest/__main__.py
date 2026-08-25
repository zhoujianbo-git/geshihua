"""入库 CLI（M1 验收：python -m app.ingest parse data/raw data/parsed）。

子命令：
    parse   解析 raw 目录 → parsed 目录（JSON 缓存，供 embed 阶段复用）
    chunks  解析 + 分块，输出统计（M1 验收用）
    embed   解析 → 分块 → 向量化 → Chroma 入库（M2 主链路）
    reset   清空向量库（重建索引用）
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.core.rag.pipeline.chunker import chunk_docs, stats
from app.core.rag.pipeline.embedder import get_embedder
from app.core.rag.pipeline.parser import parse_directory
from app.core.rag.pipeline.vector_store import get_vector_store


def _default_dirs() -> tuple[Path, Path]:
    """项目根 data/raw 与 data/parsed（与 scripts 生成脚本一致）。"""
    root = Path(__file__).resolve().parent.parent.parent.parent  # backend -> 项目根
    return root / "data" / "raw", root / "data" / "parsed"


def cmd_parse(src_dir: str, dst_dir: str) -> int:
    src = Path(src_dir)
    dst = Path(dst_dir)
    dst.mkdir(parents=True, exist_ok=True)

    print(f"解析目录: {src}")
    docs = parse_directory(src)
    print(f"共解析 {len(docs)} 份文档")

    for doc in docs:
        out = dst / f"{doc.doc_id}.json"
        out.write_text(
            json.dumps(
                {
                    "doc_id": doc.doc_id,
                    "title": doc.title,
                    "source_path": doc.source_path,
                    "elements": [
                        {
                            "text": e.text,
                            "element_type": e.element_type,
                            "heading_path": e.heading_path,
                            "page": e.page,
                        }
                        for e in doc.elements
                    ],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"  ✓ {doc.doc_id}.json ({len(doc.elements)} 元素)")

    print(f"\n输出目录: {dst}")
    return 0


def cmd_chunks(src_dir: str) -> int:
    src = Path(src_dir)
    docs = parse_directory(src)
    chunks = chunk_docs(docs)
    s = stats(chunks)
    print(f"文档: {len(docs)} 份")
    print(f"块数: {s['total']} 块")
    print(f"token: avg={s['avg_tokens']} min={s['min_tokens']} max={s['max_tokens']}")
    print(f"平均每文档: {s['total'] / len(docs):.1f} 块" if docs else "")
    return 0


def cmd_embed(src_dir: str, batch_size: int = 50) -> int:
    """解析 → 分块 → 向量化 → Chroma 入库（M2 主链路）。"""
    src = Path(src_dir)
    print(f"解析目录: {src}")
    docs = parse_directory(src)
    chunks = chunk_docs(docs)
    s = stats(chunks)
    print(f"文档: {len(docs)} 份，块: {s['total']} 个（avg {s['avg_tokens']} token）")

    if not chunks:
        print("无块可入库")
        return 1

    store = get_vector_store()
    embedder = get_embedder()

    # 元数据：doc_id / doc_title / heading_path / page / chunk_seq
    metadatas = [
        {
            "doc_id": c.doc_id,
            "doc_title": c.doc_title,
            "heading_path": c.heading_path,
            "source_page": c.source_page or 0,
        }
        for c in chunks
    ]
    ids = [c.chunk_id for c in chunks]
    texts = [c.content for c in chunks]

    # 分批向量化（避免单次请求过大）
    for i in range(0, len(chunks), batch_size):
        batch_ids = ids[i : i + batch_size]
        batch_texts = texts[i : i + batch_size]
        batch_metas = metadatas[i : i + batch_size]
        print(f"  向量化 {i + 1}-{min(i + batch_size, len(chunks))}/{len(chunks)} ...")
        embeddings = embedder.embed_texts(batch_texts)
        store.add_chunks(batch_ids, embeddings, batch_texts, batch_metas)

    print(f"\n入库完成：Chroma 现有 {store.count()} 块")
    return 0


def cmd_reset() -> int:
    """清空向量库（重建索引用）。"""
    store = get_vector_store()
    before = store.count()
    store.reset()
    print(f"已清空向量库（{before} → 0）")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.ingest", description="知识库入库 CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_parse = sub.add_parser("parse", help="解析 raw → parsed JSON")
    p_parse.add_argument("src", nargs="?", help="源目录（默认 data/raw）")
    p_parse.add_argument("dst", nargs="?", help="输出目录（默认 data/parsed）")

    p_chunks = sub.add_parser("chunks", help="解析 + 分块统计")
    p_chunks.add_argument("src", nargs="?", help="源目录（默认 data/raw）")

    p_embed = sub.add_parser("embed", help="解析 → 分块 → 向量化 → Chroma 入库")
    p_embed.add_argument("src", nargs="?", help="源目录（默认 data/raw）")
    p_embed.add_argument("--batch-size", type=int, default=50, help="向量化批大小")

    sub.add_parser("reset", help="清空向量库")

    args = parser.parse_args(argv)
    raw_dir, parsed_dir = _default_dirs()

    if args.command == "parse":
        return cmd_parse(args.src or str(raw_dir), args.dst or str(parsed_dir))
    if args.command == "chunks":
        return cmd_chunks(args.src or str(raw_dir))
    if args.command == "embed":
        return cmd_embed(args.src or str(raw_dir), args.batch_size)
    if args.command == "reset":
        return cmd_reset()
    return 1


if __name__ == "__main__":
    sys.exit(main())
