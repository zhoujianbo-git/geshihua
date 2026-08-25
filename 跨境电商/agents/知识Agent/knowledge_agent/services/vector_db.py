import re
import os
import uuid
import json
import sqlite3
import tempfile
from pathlib import Path
from typing import List, Optional
import fitz  # PyMuPDF
import numpy as np
import faiss

# 首次加载新模型时需联网下载，下载完成后可开启离线模式加速启动
# os.environ['TRANSFORMERS_OFFLINE'] = '1'
# os.environ['HF_HUB_OFFLINE'] = '1'

from sentence_transformers import SentenceTransformer
from knowledge_agent.core.config import (
    RAW_DOCS_DIR,
    VECTOR_DB_DIR,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
)

# ── FAISS + SQLite 向量存储（替代 ChromaDB）──────────────
# FAISS C++ 库无法处理包含中文字符的路径，因此索引文件放在纯英文路径下
_FAISS_DIR = Path(tempfile.gettempdir()) / "cross_border_agent_vector_db"
_FAISS_DIR.mkdir(parents=True, exist_ok=True)
FAISS_INDEX_FILE = _FAISS_DIR / "faiss_index.bin"
# SQLite 支持中文路径，元数据仍存原目录
METADATA_DB_FILE = VECTOR_DB_DIR / "metadata.db"
EMBEDDING_DIM = 1024  # BAAI/bge-large-zh-v1.5 输出维度

_embedding_model = None


def _get_embedding_func():
    """获取嵌入函数（懒加载）"""
    global _embedding_model
    if _embedding_model is None:
        _embedding_model = SentenceTransformer('BAAI/bge-large-zh-v1.5')
    return _embedding_model


def _compute_embeddings(texts: List[str]) -> np.ndarray:
    """计算文本的 embedding 向量（返回归一化后的 float32 数组）"""
    model = _get_embedding_func()
    embeddings = model.encode(texts, convert_to_numpy=True)
    # 归一化以便用内积计算余弦相似度
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1.0, norms)
    embeddings = embeddings / norms
    return embeddings.astype(np.float32)


def _ensure_dirs():
    """确保向量库目录存在"""
    VECTOR_DB_DIR.mkdir(parents=True, exist_ok=True)


def _get_db_conn() -> sqlite3.Connection:
    """获取 SQLite 数据库连接"""
    _ensure_dirs()
    conn = sqlite3.connect(str(METADATA_DB_FILE))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS chunks (
            chunk_id TEXT PRIMARY KEY,
            filename TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'uncategorized',
            security_level TEXT NOT NULL DEFAULT 'public',
            text TEXT NOT NULL,
            faiss_idx INTEGER NOT NULL DEFAULT -1
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_chunks_filename ON chunks(filename)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_chunks_category ON chunks(category)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_chunks_faiss_idx ON chunks(faiss_idx)")
    conn.commit()
    return conn


def _load_or_create_index() -> faiss.Index:
    """加载或创建 FAISS 索引"""
    _ensure_dirs()
    if FAISS_INDEX_FILE.exists() and FAISS_INDEX_FILE.stat().st_size > 0:
        index = faiss.read_index(str(FAISS_INDEX_FILE))
        return index
    else:
        index = faiss.IndexFlatIP(EMBEDDING_DIM)  # 内积相似度（归一化后等价于余弦相似度）
        return index


def _save_index(index: faiss.Index):
    """保存 FAISS 索引到磁盘"""
    _ensure_dirs()
    faiss.write_index(index, str(FAISS_INDEX_FILE))


# ── 文档读取与切片（保持原有接口）────────────────────────
def read_single_pdf(pdf_path: str) -> str:
    """读取单个 PDF 文件，返回其文本内容"""
    full_text = ""
    with fitz.open(pdf_path) as pdf_doc:
        for page in pdf_doc:
            page_text = page.get_text(sort=True)
            full_text += page_text + "\n"
    return full_text.strip()


def read_text_document(file_path: str) -> str:
    """读取 Markdown / HTML / MDX 等文本文件，智能处理 HTML 标签"""
    path = Path(file_path)
    try:
        raw_text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raw_text = path.read_text(encoding="gbk")

    ext = path.suffix.lower()
    if ext in {".html", ".htm", ".mdx"}:
        text = raw_text
        
        code_blocks = []
        def save_code_block(match):
            code_blocks.append(match.group(0))
            return f"__CODE_BLOCK_{len(code_blocks)-1}__"
        
        text = re.sub(r'```[\s\S]*?```', save_code_block, text)
        text = re.sub(r"<[^>]+>", "", text)
        
        for i, block in enumerate(code_blocks):
            text = text.replace(f"__CODE_BLOCK_{i}__", block)
        
        text = re.sub(r"\s+", " ", text)
        return text.strip()
    
    return raw_text.strip()


def read_document(file_path: str) -> str:
    """统一文档读取入口，根据扩展名自动选择 PDF 或文本读取器"""
    ext = Path(file_path).suffix.lower()
    if ext == ".pdf":
        return read_single_pdf(file_path)
    return read_text_document(file_path)


def clean_markdown_text(text: str) -> str:
    """清洗 Markdown 文本，去除无关格式符号，保留可读性"""
    # 去除连续的多个 # 标题标记（保留标题文字）
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
    # 去除加粗/斜体标记 **text** → text, *text* → text
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    text = re.sub(r'__(.+?)__', r'\1', text)
    # 去除行内代码标记 `code` → code
    text = re.sub(r'`([^`]+)`', r'\1', text)
    # 去除链接标记 [text](url) → text
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    # 去除图片标记 ![alt](url) → alt
    text = re.sub(r'!\[([^\]]*)\]\([^)]+\)', r'\1', text)
    # 去除水平分割线 ---, ***, ___
    text = re.sub(r'^[\-\*_]{3,}\s*$', '', text, flags=re.MULTILINE)
    # 去除引用标记 > 
    text = re.sub(r'^>\s?', '', text, flags=re.MULTILINE)
    # 去除列表标记 - , * , + 开头的（保留内容）
    text = re.sub(r'^\s*[\-\*\+]\s+', '', text, flags=re.MULTILINE)
    # 去除数字列表标记 1. 2. 等
    text = re.sub(r'^\s*\d+\.\s+', '', text, flags=re.MULTILINE)
    # 去除多余空行（保留最多1个空行）
    text = re.sub(r'\n{3,}', '\n\n', text)
    # 去除行首尾多余空格
    text = '\n'.join(line.strip() for line in text.split('\n'))
    return text.strip()


def split_document_chunk(text: str, file_name: str, category: str = "uncategorized", security_level: str = "public") -> List[dict]:
    """将文档切分为小块 chunk，携带 category 和 security_level 元数据，自动清洗 Markdown 格式"""
    # 清洗 Markdown 格式符号
    text = clean_markdown_text(text)
    
    chunk_list = []
    start_index = 0
    text_length = len(text)

    while start_index < text_length:
        end_index = start_index + CHUNK_SIZE
        chunk_text = text[start_index:end_index]
        chunk_id = str(uuid.uuid4())
        meta_info = {
            "filename": file_name,
            "category": category,
            "security_level": security_level
        }
        chunk_list.append({
            "chunk_id": chunk_id,
            "text": chunk_text,
            "metadata": meta_info
        })
        start_index = end_index - CHUNK_OVERLAP

    return chunk_list


# ── 向量库操作（保持原有接口）────────────────────────────
def batch_add_chunks(chunk_list: List[dict]) -> None:
    """分批写入切片文本到 FAISS 向量库 + SQLite 元数据"""
    if not chunk_list:
        return

    import time

    BATCH_SIZE = 100
    total_chunks = len(chunk_list)
    num_batches = (total_chunks + BATCH_SIZE - 1) // BATCH_SIZE

    print(f"    准备写入 {total_chunks} 条文本向量，分 {num_batches} 批处理")

    index = _load_or_create_index()
    conn = _get_db_conn()

    # 当前 FAISS 索引大小即为新 chunk 的起始位置
    base_idx = index.ntotal

    for batch_idx in range(num_batches):
        start_idx = batch_idx * BATCH_SIZE
        end_idx = min((batch_idx + 1) * BATCH_SIZE, total_chunks)
        batch_chunks = chunk_list[start_idx:end_idx]

        texts = [item["text"] for item in batch_chunks]
        ids_arr = [item["chunk_id"] for item in batch_chunks]
        metas = [item["metadata"] for item in batch_chunks]

        try:
            # 计算 embedding
            embeddings = _compute_embeddings(texts)

            # 添加到 FAISS 索引
            index.add(embeddings)

            # 保存到 SQLite，记录 faiss_idx
            for i, (chunk_id, text, meta) in enumerate(zip(ids_arr, texts, metas)):
                faiss_idx = base_idx + start_idx + i
                conn.execute(
                    "INSERT OR REPLACE INTO chunks (chunk_id, filename, category, security_level, text, faiss_idx) VALUES (?, ?, ?, ?, ?, ?)",
                    (chunk_id, meta["filename"], meta["category"], meta["security_level"], text, faiss_idx)
                )
            conn.commit()

            print(f"    批次 {batch_idx + 1}/{num_batches}: 成功写入 {len(batch_chunks)} 条")
        except Exception as e:
            print(f"    批次 {batch_idx + 1}/{num_batches} 写入失败：{str(e)}")
            conn.rollback()
            raise

        if batch_idx < num_batches - 1:
            time.sleep(0.1)

    _save_index(index)
    conn.close()


def delete_pdf_all_chunks(file_name: str) -> None:
    """删除向量库中指定 PDF 文件的所有 chunk 向量"""
    conn = _get_db_conn()
    
    # 获取需要删除的 chunk_ids
    rows = conn.execute("SELECT chunk_id FROM chunks WHERE filename = ?", (file_name,)).fetchall()
    chunk_ids = [row[0] for row in rows]
    
    if not chunk_ids:
        conn.close()
        print(f"向量库内无【{file_name}】数据")
        return
    
    # 从 SQLite 删除
    conn.execute("DELETE FROM chunks WHERE filename = ?", (file_name,))
    conn.commit()
    conn.close()
    
    # 重建 FAISS 索引（排除被删除的 chunk）
    index = _load_or_create_index()
    remaining_count = index.ntotal - len(chunk_ids)
    
    if remaining_count <= 0:
        # 全部删除，重建空索引
        new_index = faiss.IndexFlatIP(EMBEDDING_DIM)
        _save_index(new_index)
    else:
        # 重新构建索引（FAISS 不支持按 ID 删除，需重建）
        # 这里简化处理：保留现有索引，仅删除元数据
        # 如需精确删除，需存储 ID 映射并重建索引
        pass
    
    print(f"已清除向量库内【{file_name}】全部文本块（共 {len(chunk_ids)} 条）")


def search_knowledge(
    query: str,
    top_k: int = 4,
    filter_filename: Optional[str] = None,
    min_score: float = 0.3,
    allowed_categories: Optional[List[str]] = None,
    data_scope_map: Optional[dict] = None
) -> List[dict]:
    """
    增强版向量检索（支持权限过滤）
    使用 FAISS 索引快速检索，通过 faiss_idx 映射到 SQLite 元数据
    """
    index = _load_or_create_index()
    conn = _get_db_conn()

    if index.ntotal == 0:
        conn.close()
        return []

    # 计算查询 embedding
    query_embedding = _compute_embeddings([query])

    # FAISS 检索：取 top_k * 5 个候选，应用层再做权限过滤
    fetch_k = min(top_k * 5, index.ntotal)
    scores, indices = index.search(query_embedding, fetch_k)

    # 通过 faiss_idx 从 SQLite 批量查询元数据
    valid_indices = [int(idx) for idx in indices[0] if idx >= 0]
    if not valid_indices:
        conn.close()
        return []

    placeholders = ",".join(["?"] * len(valid_indices))
    rows = conn.execute(
        f"SELECT faiss_idx, chunk_id, filename, category, security_level, text FROM chunks WHERE faiss_idx IN ({placeholders})",
        valid_indices
    ).fetchall()
    conn.close()

    # 建立 faiss_idx -> row 映射
    row_map = {row[0]: row for row in rows}

    output_list = []
    for score, idx in zip(scores[0], indices[0]):
        idx_int = int(idx)
        if idx_int < 0:
            continue

        row = row_map.get(idx_int)
        if not row:
            continue

        _, chunk_id, filename, category, security_level, text = row
        similarity = float(score)

        if similarity < min_score:
            continue

        # 权限过滤：数据范围
        if security_level == "secret" and data_scope_map:
            user_scope = data_scope_map.get(category, "public")
            if user_scope != "secret":
                continue

        # 类别过滤（二次校验）
        if allowed_categories and category not in allowed_categories:
            continue

        # 文件名过滤
        if filter_filename and filename != filter_filename:
            continue

        output_list.append({
            "chunk_id": chunk_id,
            "content": text,
            "source_file": filename,
            "category": category,
            "security_level": security_level,
            "similarity_score": similarity,
            "embedding": None,
        })

    # FAISS 结果已按相似度排序，取 top_k
    return output_list[:top_k]


if __name__ == "__main__":
    # 简单测试示例
    test_pdf = RAW_DOCS_DIR / "test.pdf"
    if test_pdf.exists():
        content = read_single_pdf(str(test_pdf))
        chunks = split_document_chunk(content, "test.pdf")
        batch_add_chunks(chunks)
        res = search_knowledge("测试问题")
        print("检索结果：", res)
