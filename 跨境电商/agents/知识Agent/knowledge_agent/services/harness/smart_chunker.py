"""
智能切片模块
文本清洗 + 语义感知切片，替代固定大小切片，保留文档结构完整性
"""

import re
import uuid
from typing import List, Dict


# ── 切片参数 ──────────────────────────────────────────────────
MAX_CHUNK_CHARS = 512        # 单 chunk 最大字符数
MIN_CHUNK_CHARS = 80         # 单 chunk 最小字符数（太短没有语义价值）
CONTEXT_WINDOW = 100         # 相邻 chunk 重叠字符数（保证上下文连续）

# ── 清洗规则：需要删除的噪声模式 ─────────────────────────────
_NOISE_PATTERNS = [
    # PDF 常见页眉页脚
    re.compile(r'^\s*第?\s*\d+\s*页\s*(?:共\s*\d+\s*页)?\s*$', re.MULTILINE),
    re.compile(r'^\s*Page\s+\d+\s*(?:of\s+\d+)?\s*$', re.MULTILINE | re.IGNORECASE),
    # 水印文字（重复出现的短句）
    re.compile(r'^(.{2,10})\s*\1\s*\1\s*$', re.MULTILINE),
    # 连续空行（超过 2 个）
    re.compile(r'\n{4,}'),
    # 连续空格（超过 2 个，但保留换行）
    re.compile(r'[ \t]{3,}'),
    # 零宽字符和不可见控制字符（保留换行和制表符）
    re.compile(r'[\u200b-\u200f\u202a-\u202e\u2060-\u206f\x00-\x08\x0b\x0c\x0e-\x1f]'),
    # Markdown 图片引用（检索无意义）
    re.compile(r'!\[[^\]]*\]\([^)]+\)'),
    # HTML 标签残留
    re.compile(r'<[^>]{1,100}>'),
]

# 需要归一化的字符映射
_CHAR_NORMALIZE = {
    '\u3000': ' ',   # 全角空格 → 半角
    '\xa0': ' ',     # 不换行空格 → 普通空格
    '\u2028': '\n',  # Unicode 行分隔符
    '\u2029': '\n',  # Unicode 段分隔符
}


def clean_text(text: str) -> str:
    """
    文本清洗（在切片前调用）
    
    清洗步骤：
    1. 字符归一化（全角空格、特殊换行符等）
    2. 删除 PDF 页眉页脚噪声
    3. 删除零宽字符、HTML 残留、图片引用
    4. 压缩多余空行和空格
    5. 去除首尾空白
    
    Args:
        text: 原始文档文本（通常来自 PDF/Word 解析）
    
    Returns:
        清洗后的干净文本
    """
    if not text:
        return ""

    # Step 1：字符归一化
    for char, replacement in _CHAR_NORMALIZE.items():
        text = text.replace(char, replacement)

    # Step 2：按规则逐一清洗噪声
    for pattern in _NOISE_PATTERNS:
        text = pattern.sub(' ' if pattern.pattern.startswith(r'[ \t]') else '\n', text)

    # Step 3：压缩连续换行（保留最多 2 个）
    text = re.sub(r'\n{3,}', '\n\n', text)

    # Step 4：去除每行首尾多余空白
    lines = [line.strip() for line in text.split('\n')]
    text = '\n'.join(lines)

    return text.strip()


# ── 切片主逻辑 ────────────────────────────────────────────────

def semantic_chunk(text: str, file_name: str, category: str) -> List[Dict]:
    """
    语义感知切片（替代 vector_db.py 中的固定 RecursiveCharacterTextSplitter）
    
    完整流程：
    原始文本 → clean_text() 清洗 → 按标题分段 → 按段落分段 → 超长二次切分 → 过滤过短 chunk
    
    Args:
        text:      文档全文（PDF/Word 解析结果）
        file_name: 文件名（写入元数据）
        category:  知识分类（写入元数据）
    
    Returns:
        chunk 列表，每个 chunk 含 chunk_id、content、metadata
    """
    # ── Step 0：文本清洗 ─────────────────────────────────────
    text = clean_text(text)
    if not text:
        return []

    # ── Step 1：按 Markdown 标题切分段落 ─────────────────────
    sections = re.split(r'\n(?=#{1,4}\s)', text)

    raw_chunks = []
    for section in sections:
        # 提取当前章节标题
        title_match = re.match(r'^(#{1,4})\s+(.+)', section)
        section_title = title_match.group(2).strip() if title_match else ""
        section_body = section[title_match.end():] if title_match else section

        # ── Step 2：按双换行（自然段落）切分 ─────────────────
        paragraphs = re.split(r'\n\s*\n', section_body.strip())

        current_chunk = ""
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            if len(current_chunk) + len(para) > MAX_CHUNK_CHARS:
                if current_chunk:
                    raw_chunks.append(_build_chunk(current_chunk, file_name, category, section_title))
                current_chunk = para
            else:
                current_chunk = current_chunk + "\n\n" + para if current_chunk else para

        if current_chunk:
            raw_chunks.append(_build_chunk(current_chunk, file_name, category, section_title))

    # ── Step 3：超长 chunk 按句子边界二次切分 ─────────────────
    final_chunks = []
    for chunk in raw_chunks:
        if len(chunk["content"]) > MAX_CHUNK_CHARS:
            sub_chunks = _split_by_sentence(chunk["content"])
            for sub in sub_chunks:
                final_chunks.append(
                    _build_chunk(sub, file_name, category, chunk["metadata"]["section_title"])
                )
        else:
            final_chunks.append(chunk)

    # ── Step 4：过滤过短的无意义 chunk ────────────────────────
    final_chunks = [c for c in final_chunks if len(c["content"]) >= MIN_CHUNK_CHARS]

    return final_chunks


def _split_by_sentence(text: str) -> List[str]:
    """
    按中文句子边界切分超长段落
    相邻 chunk 之间有 CONTEXT_WINDOW 字符重叠，保证上下文连续
    """
    sentences = re.split(r'(?<=[。！？；\n])', text)
    sentences = [s.strip() for s in sentences if s.strip()]

    result = []
    current = ""
    for sentence in sentences:
        if len(current) + len(sentence) > MAX_CHUNK_CHARS:
            if current:
                result.append(current)
            # 上下文窗口：新 chunk 开头带上旧 chunk 末尾若干字符
            if current and len(current) > CONTEXT_WINDOW:
                current = current[-CONTEXT_WINDOW:] + sentence
            else:
                current = sentence
        else:
            current += sentence

    if current:
        result.append(current)

    return result


def _build_chunk(content: str, file_name: str, category: str, section_title: str) -> Dict:
    """构建带完整元数据的 chunk 字典"""
    return {
        "chunk_id": str(uuid.uuid4()),
        "content": content,
        "metadata": {
            "filename": file_name,
            "category": category,
            "section_title": section_title,   # 所属章节标题
            "char_count": len(content),        # 字符数
        }
    }