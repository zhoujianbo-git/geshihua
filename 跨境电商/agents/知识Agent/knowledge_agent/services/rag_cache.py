"""
Redis 向量缓存模块
- 使用 Redis Stack (RediSearch) 的向量索引做近似检索
- 权限标签(TAG) + 向量(HNSW) 联合过滤
- Key 为 chunk 内容的 SHA256 哈希，Value 为 Hash 结构存储 chunk_id/text/meta/embedding
- 一级缓存走 Redis，未命中回源 ChromaDB 并回写
"""

import hashlib
import json
import os
import struct
import time
from typing import Optional, List, Dict

import redis
from config.config import redis_config

_REDIS_SEARCH_AVAILABLE = False
try:
    from redis.commands.search.field import VectorField, TagField, TextField
    from redis.commands.search.indexDefinition import IndexDefinition, IndexType
    from redis.commands.search.query import Query
    _REDIS_SEARCH_AVAILABLE = True
except ImportError:
    pass

# ── 配置 ──────────────────────────────────────────────
# 向量检索配置
REDIS_ENABLED = os.getenv("KNOWLEDGE_REDIS_ENABLED", "auto").lower() not in ("0", "false", "no", "off")
REDIS_HOST = os.getenv("KNOWLEDGE_REDIS_HOST") or redis_config.HOST
REDIS_PORT = int(os.getenv("KNOWLEDGE_REDIS_PORT") or redis_config.PORT)
REDIS_PASSWORD = os.getenv("KNOWLEDGE_REDIS_PASSWORD")
if REDIS_PASSWORD is None:
    REDIS_PASSWORD = redis_config.PASSWORD or None
REDIS_DB = int(os.getenv("KNOWLEDGE_REDIS_DB") or redis_config.DB)
CACHE_EXPIRE_SEC = 3600          # 缓存 TTL 1小时
VECTOR_DIM = 1024                # embedding 维度（BAAI/bge-large-zh-v1.5 输出维度）
INDEX_NAME = "idx:chunk_vector"
CACHE_PREFIX = "chunk:"
QUERY_CACHE_PREFIX = "qcache:"

# ── Redis 连接 ────────────────────────────────────────
redis_client = redis.Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    db=REDIS_DB,
    password=REDIS_PASSWORD,
    decode_responses=True,
    socket_timeout=5,
    socket_connect_timeout=5,
    retry_on_timeout=True,
)


def is_redis_available() -> bool:
    if not REDIS_ENABLED:
        return False
    try:
        redis_client.ping()
        return True
    except Exception:
        return False


# ── 索引管理 ─────────────────────────────────────────
def ensure_vector_index():
    """创建向量索引（如已存在则跳过）"""
    if not is_redis_available() or not _REDIS_SEARCH_AVAILABLE:
        return
    try:
        redis_client.ft(INDEX_NAME).info()
        return  # 索引已存在
    except Exception:
        pass

    definition = IndexDefinition(prefix=[CACHE_PREFIX], index_type=IndexType.HASH)

    schema = (
        TagField("category", separator=","),
        TagField("security_level"),
        TagField("filename"),
        TextField("chunk_id"),
        TextField("text", no_stem=True),
        VectorField(
            "embedding",
            "HNSW",
            {
                "TYPE": "FLOAT32",
                "DIM": VECTOR_DIM,
                "DISTANCE_METRIC": "COSINE",
                "INITIAL_CAP": 5000,
                "M": 16,
                "EF_CONSTRUCTION": 200,
            },
        ),
    )

    redis_client.ft(INDEX_NAME).create_index(fields=schema, definition=definition)
    print(f"[RedisCache] 向量索引 {INDEX_NAME} 创建成功")


# ── 工具函数 ──────────────────────────────────────────
def _embedding_to_bytes(embedding: List[float]) -> bytes:
    """float 列表 → FLOAT32 字节流（Redis 向量索引要求）"""
    return struct.pack(f"{len(embedding)}f", *embedding)


def _chunk_hash(text: str) -> str:
    """文本内容 SHA256 哈希，用作 Redis Key 后缀"""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


# ─ 写入操作 ──────────────────────────────────────────
def store_chunks(chunks: List[Dict]) -> int:
    """
    批量写入 chunk 到 Redis（含 embedding 向量）
    :param chunks: [{"chunk_id", "text", "metadata": {"category","security_level","filename"}, "embedding": [...]}]
    :return: 成功写入数量
    """
    if not chunks or not is_redis_available():
        return 0

    ensure_vector_index()
    pipe = redis_client.pipeline(transaction=False)
    count = 0

    for chunk in chunks:
        meta = chunk.get("metadata", {})
        key = f"{CACHE_PREFIX}{_chunk_hash(chunk['text'])}"
        fields = {
            "chunk_id": chunk["chunk_id"],
            "text": chunk["text"],
            "category": meta.get("category", "uncategorized"),
            "security_level": meta.get("security_level", "public"),
            "filename": meta.get("filename", ""),
            "embedding": _embedding_to_bytes(chunk["embedding"]),
        }
        pipe.hset(key, mapping=fields)
        pipe.expire(key, CACHE_EXPIRE_SEC)
        count += 1

    pipe.execute()
    print(f"[RedisCache] 写入 {count} 条向量缓存")
    return count


# ── 查询缓存（完全相同的 query + 权限 → 直接返回上次结果）──
def get_query_cache(query_text: str, allowed_categories: Optional[List[str]]) -> Optional[List[Dict]]:
    """精确 query 缓存：同一问题同一权限直接返回"""
    if not is_redis_available():
        return None
    cat_key = ",".join(sorted(allowed_categories)) if allowed_categories else "*"
    cache_key = f"{QUERY_CACHE_PREFIX}{hashlib.md5(f'{query_text}|{cat_key}'.encode()).hexdigest()}"
    raw = redis_client.get(cache_key)
    if raw:
        return json.loads(raw)
    return None


def set_query_cache(query_text: str, allowed_categories: Optional[List[str]], results: List[Dict]):
    """写入 query 缓存，TTL 10 分钟"""
    if not is_redis_available():
        return
    cat_key = ",".join(sorted(allowed_categories)) if allowed_categories else "*"
    cache_key = f"{QUERY_CACHE_PREFIX}{hashlib.md5(f'{query_text}|{cat_key}'.encode()).hexdigest()}"
    redis_client.setex(cache_key, 600, json.dumps(results, ensure_ascii=False))


# ── 向量近似检索 ──────────────────────────────────────
def vector_search(
    query_embedding: List[float],
    top_k: int = 8,
    allowed_categories: Optional[List[str]] = None,
    data_scope_map: Optional[Dict[str, str]] = None,
) -> List[Dict]:
    """
    Redis 向量近似检索（HNSW + TAG 权限过滤）
    :param query_embedding: 查询文本的 embedding 向量
    :param top_k: 返回条数
    :param allowed_categories: 用户可访问板块白名单
    :param data_scope_map: {category: "public"/"secret"}
    :return: 检索结果列表
    """
    if not _REDIS_SEARCH_AVAILABLE:
        return []

    query_vec = _embedding_to_bytes(query_embedding)

    # 构建 TAG 过滤条件
    filter_parts = []
    if allowed_categories:
        cats = "|".join(allowed_categories)
        filter_parts.append(f"@category:{{{cats}}}")

    filter_str = " ".join(filter_parts) if filter_parts else "*"

    # 多取一些候选，应用层再做 data_scope 过滤
    fetch_k = top_k * 3

    q = (
        Query(f"({filter_str})=>[KNN {fetch_k} @embedding $vec AS score]")
        .sort_by("score")
        .no_content()
        .paging(0, fetch_k)
        .dialect(2)
    )

    try:
        results = redis_client.ft(INDEX_NAME).search(q, query_params={"vec": query_vec})
    except Exception as e:
        print(f"[RedisCache] 向量检索失败: {e}")
        return []

    if not results.docs:
        return []

    keys_with_scores = [(doc.id, float(doc.score)) for doc in results.docs]
    pipe = redis_client.pipeline(transaction=False)
    for key, _ in keys_with_scores:
        pipe.hgetall(key)
    all_hashes = pipe.execute()

    output = []
    for (key, score), h in zip(keys_with_scores, all_hashes):
        if not h:
            continue

        category = h.get("category", "uncategorized")
        security = h.get("security_level", "public")

        if security == "secret" and data_scope_map:
            user_scope = data_scope_map.get(category, "public")
            if user_scope != "secret":
                continue

        output.append({
            "chunk_id": h.get("chunk_id", ""),
            "content": h.get("text", ""),
            "source_file": h.get("filename", ""),
            "category": category,
            "security_level": security,
            "similarity_distance": score,
            "_from_redis": True,
        })

    return output[:top_k]


# ── 缓存清理 ──────────────────────────────────────────
def invalidate_by_category(category: str):
    """按板块清理缓存（文档更新时调用）"""
    if not is_redis_available():
        return
    cursor = 0
    while True:
        cursor, keys = redis_client.scan(cursor, match=f"{CACHE_PREFIX}*", count=200)
        if not keys:
            if cursor == 0:
                break
            continue
        for key in keys:
            cat = redis_client.hget(key, "category")
            if cat == category:
                redis_client.delete(key)
        if cursor == 0:
            break
    print(f"[RedisCache] 已清理板块 [{category}] 的缓存")


def clear_all():
    """清空所有向量缓存"""
    if not is_redis_available():
        return
    cursor = 0
    while True:
        cursor, keys = redis_client.scan(cursor, match=f"{CACHE_PREFIX}*", count=500)
        if keys:
            redis_client.delete(*keys)
        if cursor == 0:
            break
    print("[RedisCache] 已清空全部缓存")


# ── 主入口：带缓存的检索 ─────────────────────────────
def search_with_cache(
    query: str,
    query_embedding: List[float],
    top_k: int = 4,
    allowed_categories: Optional[List[str]] = None,
    data_scope_map: Optional[Dict[str, str]] = None,
    chroma_search_fn=None,
) -> Dict:
    """
    带 Redis 缓存的向量检索主入口
    流程：query缓存 → Redis向量检索 → ChromaDB兜底 → 回写缓存
    :param chroma_search_fn: ChromaDB 检索函数，返回 List[Dict] 且每项含 "embedding" 字段
    :return: {"results": [...], "source": "redis"|"chromadb"|"query_cache"}
    """
    redis_ok = is_redis_available()

    if redis_ok:
        # 1. 精确 query 缓存
        cached = get_query_cache(query, allowed_categories)
        if cached is not None:
            return {"results": cached, "source": "query_cache"}

        # 2. Redis 向量近似检索
        redis_results = vector_search(
            query_embedding=query_embedding,
            top_k=top_k,
            allowed_categories=allowed_categories,
            data_scope_map=data_scope_map,
        )
        if redis_results:
            set_query_cache(query, allowed_categories, redis_results)
            return {"results": redis_results, "source": "redis"}

    # 3. Redis 不可用或未命中 → ChromaDB 兜底
    if chroma_search_fn is None:
        return {"results": [], "source": "unavailable"}

    chroma_results = chroma_search_fn(
        query=query,
        top_k=top_k,
        allowed_categories=allowed_categories,
        data_scope_map=data_scope_map,
    )

    # 4. 回写 Redis（需要 embedding 信息）
    if redis_ok and chroma_results:
        chunks_to_cache = []
        for item in chroma_results:
            if item.get("embedding") is not None:
                chunks_to_cache.append({
                    "chunk_id": item.get("chunk_id", ""),
                    "text": item["content"],
                    "metadata": {
                        "category": item.get("category", "uncategorized"),
                        "security_level": item.get("security_level", "public"),
                        "filename": item.get("source_file", ""),
                    },
                    "embedding": item["embedding"],
                })
        if chunks_to_cache:
            store_chunks(chunks_to_cache)

    if redis_ok:
        set_query_cache(query, allowed_categories, chroma_results)
    return {"results": chroma_results, "source": "chromadb"}
