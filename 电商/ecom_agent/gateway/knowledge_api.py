"""知识库管理接口

对接前端"知识库"页面：
    GET    /api/knowledge/documents        浏览文档列表
    POST   /api/knowledge/documents        上传文档（落盘 + 索引）
    DELETE /api/knowledge/documents/{id}    删除文档（删文件 + 清向量）
    POST   /api/knowledge/search           RAG 检索测试

KnowledgeDocument 元数据映射：
    id=文件名、title=md首行#标题或去后缀、fileName=文件名、
    category=按文件名语义映射、description=md首段前80字、
    updatedAt=mtime→ISO、size=getsize、chunks=chromadb per-source、
    tags=[category]、consumers=["客服","售后"]
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from config.log_config import get_logger
from config.path_config import STORAGE_KNOWLEDGE_DIR
from tools.rag.doc_loader import DocLoader
from tools.rag.knowledge_db import KnowledgeDB

logger = get_logger("gateway.knowledge")

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])

# 文件名 → 分类 映射（按文件名 stem 包含关键词）
_CATEGORY_MAP = {
    "faq": "常见问题",
    "return_policy": "售后政策",
    "shipping": "物流配送",
}
# RAG 宽松/严格两模式分别被 service/aftersale 消费
_CONSUMERS = ["客服", "售后"]
# DocLoader 支持的扩展名（纯文本 + MinerU 复杂格式）
_ALLOWED_EXT = DocLoader._TEXT_EXTENSIONS | DocLoader._MINERU_EXTENSIONS


def _category_for(filename: str) -> str:
    stem = Path(filename).stem.lower()
    for key, label in _CATEGORY_MAP.items():
        if key in stem:
            return label
    return "其他"


def _read_title_desc(filepath: Path) -> tuple[str, str]:
    """从 md/txt 读标题（首行 # 标题）和描述（首段前 80 字）"""
    title = filepath.stem
    description = ""
    ext = filepath.suffix.lower()
    if ext in DocLoader._TEXT_EXTENSIONS:
        try:
            text = filepath.read_text(encoding="utf-8").strip()
            for line in text.split("\n"):
                line = line.strip()
                if line.startswith("# "):
                    title = line[2:].strip()
                    break
            # 描述：去掉首个标题行后的第一段非空文本
            body = re.sub(r"^# .*$", "", text, count=1, flags=re.MULTILINE).strip()
            for para in body.split("\n\n"):
                para = re.sub(r"[#*\n]", " ", para).strip()
                if para:
                    description = para[:80]
                    break
        except Exception:
            pass
    elif ext in DocLoader._MINERU_EXTENSIONS:
        description = "MinerU 解析文档"
    return title, description


def _to_document(filename: str, chunks_by_source: dict[str, int]) -> dict[str, Any]:
    filepath = STORAGE_KNOWLEDGE_DIR / filename
    title, description = _read_title_desc(filepath)
    category = _category_for(filename)
    stat = filepath.stat()
    return {
        "id": filename,
        "title": title,
        "fileName": filename,
        "category": category,
        "description": description,
        "updatedAt": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
        "size": stat.st_size,
        "chunks": chunks_by_source.get(filename, 0),
        "tags": [category],
        "consumers": list(_CONSUMERS),
    }


def _db() -> KnowledgeDB:
    return KnowledgeDB()


def _rebuild_bm25() -> None:
    """全量重建 BM25 索引（上传/删除后保持一致）"""
    try:
        from tools.rag.bm25_retriever import get_bm25_retriever

        all_chunks = DocLoader().load_all()
        get_bm25_retriever().build(all_chunks)
    except Exception as e:
        logger.warning("BM25 rebuild failed: %s", e)


@router.get("/documents")
async def list_documents() -> dict:
    """列出知识库全部文档"""
    if not STORAGE_KNOWLEDGE_DIR.exists():
        return {"items": []}
    try:
        chunks = _db().count_by_source()
    except Exception as e:
        logger.error("count_by_source failed: %s", e, exc_info=True)
        chunks = {}
    files = sorted(
        f.name
        for f in STORAGE_KNOWLEDGE_DIR.iterdir()
        if f.is_file() and f.suffix.lower() in _ALLOWED_EXT
    )
    items = [_to_document(name, chunks) for name in files]
    return {"items": items}


class SearchRequest(BaseModel):
    query: str


@router.post("/search")
async def search(req: SearchRequest) -> dict:
    """RAG 检索测试：query → 混合检索 + rerank → top 片段"""
    q = (req.query or "").strip()
    if not q:
        return {"query": req.query, "results": []}
    try:
        from tools.rag.retriever import Retriever

        retriever = Retriever()
        results = await retriever.search_pipeline(q)
        items = [
            {
                "content": r.get("content", ""),
                "source": r.get("source", ""),
                "score": r.get("rerank_score", r.get("score", 0.0)),
            }
            for r in results[:5]
        ]
        return {"query": q, "results": items}
    except Exception as e:
        logger.error("knowledge search failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=f"检索失败: {e}")


@router.post("/documents")
async def upload_document(file: UploadFile = File(...)) -> dict:
    """上传文档：落盘 + 切分 + 向量入库 + BM25 重建"""
    filename = file.filename or "upload.txt"
    ext = Path(filename).suffix.lower()
    if ext not in _ALLOWED_EXT:
        raise HTTPException(status_code=400, detail=f"不支持的文件类型: {ext}")
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="文件为空")

    dest = STORAGE_KNOWLEDGE_DIR / filename
    dest.write_bytes(content)

    try:
        loader = DocLoader()
        text = loader._read_file(dest)
        chunks = loader._split_text(text, filename) if text else []
        if chunks:
            await _db().add_documents(chunks)
        _rebuild_bm25()
    except Exception as e:
        logger.error("index failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=f"索引失败: {e}")

    chunks_map = _db().count_by_source()
    return {"item": _to_document(filename, chunks_map)}


@router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str) -> dict:
    """删除文档：删文件 + 清向量 + BM25 重建"""
    filepath = STORAGE_KNOWLEDGE_DIR / doc_id
    if not filepath.is_file():
        raise HTTPException(status_code=404, detail=f"文档不存在: {doc_id}")
    try:
        _db().delete_by_source(doc_id)
    except Exception as e:
        logger.warning("delete_by_source failed: %s", e)
    filepath.unlink()
    _rebuild_bm25()
    return {"deleted": True, "id": doc_id}
