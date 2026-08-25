"""文档加载与切分

支持 txt/markdown/pdf/doc 等文件，按段落 + 字数切分为 chunk。
纯文本格式直接读取；PDF/DOC 等复杂格式通过 MinerU API 解析为 Markdown。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from config.log_config import get_logger
from config.path_config import STORAGE_KNOWLEDGE_DIR

logger = get_logger("rag.doc_loader")

# 默认切分参数
CHUNK_SIZE = 500  # 每个 chunk 最大字符数
CHUNK_OVERLAP = 50  # chunk 之间重叠字符数


@dataclass
class DocChunk:
    """切分后的文档片段"""

    id: str
    content: str
    source: str  # 文件名
    chunk_index: int  # 在原文中的片段序号

    def to_metadata(self) -> dict:
        return {
            "source": self.source,
            "chunk_index": self.chunk_index,
        }


class DocLoader:
    """从知识库目录加载文档并切分"""

    # 纯文本格式（直接读取）
    _TEXT_EXTENSIONS = {".txt", ".md", ".markdown"}
    # MinerU 支持的复杂格式（调 API 解析为 Markdown）
    _MINERU_EXTENSIONS = {".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx"}

    def __init__(
        self,
        knowledge_dir: Optional[Path] = None,
        chunk_size: int = CHUNK_SIZE,
        chunk_overlap: int = CHUNK_OVERLAP,
    ) -> None:
        self.knowledge_dir = knowledge_dir or STORAGE_KNOWLEDGE_DIR
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        # 支持的文件扩展名（纯文本 + MinerU 复杂格式）
        self.extensions = self._TEXT_EXTENSIONS | self._MINERU_EXTENSIONS

    def load_all(self) -> list[DocChunk]:
        """加载知识库目录下所有支持的文档，切分后返回"""
        if not self.knowledge_dir.exists():
            logger.warning(f"知识库目录不存在: {self.knowledge_dir}")
            return []

        chunks: list[DocChunk] = []
        files = sorted(
            f
            for f in self.knowledge_dir.iterdir()
            if f.is_file() and f.suffix.lower() in self.extensions
        )

        if not files:
            logger.warning(f"知识库目录为空: {self.knowledge_dir}")
            return []

        for filepath in files:
            try:
                text = self._read_file(filepath)
                if not text:
                    continue
                file_chunks = self._split_text(text, filepath.name)
                chunks.extend(file_chunks)
                logger.info(
                    f"已加载 {filepath.name}: {len(file_chunks)} 个片段"
                )
            except Exception as e:
                logger.error(f"加载文件失败 {filepath.name}: {e}")

        logger.info(f"知识库总计 {len(chunks)} 个文档片段")
        return chunks

    def _read_file(self, filepath: Path) -> str:
        """读取文件内容，返回纯文本

        纯文本格式直接读取；PDF/DOC 等复杂格式调 MinerU API 解析为 Markdown。
        """
        ext = filepath.suffix.lower()
        if ext in self._TEXT_EXTENSIONS:
            return filepath.read_text(encoding="utf-8").strip()

        # MinerU 格式：调 API 解析为 Markdown（有缓存，首次解析后后续直接读缓存）
        from tools.rag.mineru_client import get_mineru_client

        client = get_mineru_client()
        if not client.available:
            logger.warning(
                f"跳过 {filepath.name}: MinerU Token 未配置 "
                f"（在 .env.dev 中设置 MINERU_TOKEN 以启用 PDF/DOC 解析）"
            )
            return ""
        markdown = client.parse_file(filepath).strip()
        # 清理 MinerU 输出的 HTML 标签（表格转纯文本行，提升检索效果）
        return self._clean_html(markdown)

    @staticmethod
    def _clean_html(text: str) -> str:
        """清理 MinerU 输出的 HTML 标签，转换为纯文本

        <table><tr><td>A</td><td>B</td></tr><tr><td>C</td><td>D</td></tr></table>
        →
        A | B
        C | D
        """
        # </tr> → 换行
        text = re.sub(r"</tr>\s*", "\n", text)
        # <td>/</td> → 分隔符
        text = re.sub(r"</?td>", " | ", text)
        # 去掉其他 HTML 标签
        text = re.sub(r"<[^>]+>", "", text)
        # 清理行首多余的 | 和空行
        lines = []
        for line in text.split("\n"):
            line = line.strip()
            if line.startswith("|"):
                line = line[1:].strip()
            if line:
                lines.append(line)
        return "\n".join(lines)

    def _split_text(self, text: str, source: str) -> list[DocChunk]:
        """将文本切分为 chunk

        策略：先按双换行（段落）分割，再按 chunk_size 二次切分，保持 overlap。
        """
        # 按段落分割
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

        chunks: list[DocChunk] = []
        current = ""
        idx = 0

        for para in paragraphs:
            # 如果加上这段不超过 chunk_size，拼接到 current
            if len(current) + len(para) + 1 <= self.chunk_size:
                current = f"{current}\n{para}".strip() if current else para
            else:
                # 先保存 current
                if current:
                    chunks.append(
                        DocChunk(
                            id=f"{source}#{idx}",
                            content=current,
                            source=source,
                            chunk_index=idx,
                        )
                    )
                    idx += 1
                    # 保留 overlap
                    overlap_text = current[-self.chunk_overlap :] if len(current) > self.chunk_overlap else current
                    # overlap + para 超过 chunk_size 时，硬切 para（避免 chunk 过长）
                    if len(overlap_text) + len(para) + 1 > self.chunk_size:
                        for i in range(0, len(para), self.chunk_size - self.chunk_overlap):
                            piece = para[i : i + self.chunk_size]
                            if piece.strip():
                                chunks.append(
                                    DocChunk(
                                        id=f"{source}#{idx}",
                                        content=piece.strip(),
                                        source=source,
                                        chunk_index=idx,
                                    )
                                )
                                idx += 1
                        current = ""
                    else:
                        current = overlap_text + "\n" + para
                else:
                    # 单段超过 chunk_size，硬切
                    for i in range(0, len(para), self.chunk_size - self.chunk_overlap):
                        piece = para[i : i + self.chunk_size]
                        if piece.strip():
                            chunks.append(
                                DocChunk(
                                    id=f"{source}#{idx}",
                                    content=piece.strip(),
                                    source=source,
                                    chunk_index=idx,
                                )
                            )
                            idx += 1
                    current = ""

        # 最后一段
        if current.strip():
            chunks.append(
                DocChunk(
                    id=f"{source}#{idx}",
                    content=current.strip(),
                    source=source,
                    chunk_index=idx,
                )
            )

        return chunks
