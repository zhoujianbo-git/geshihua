"""文档解析模块：多格式 → 结构化文本。

设计（对应 ADR / 开发流程路线图 M1-Day5）：
- Markdown：直接用 langchain_text_splitters 的 MarkdownHeaderTextSplitter
  （保留标题层级 heading_path，喂给父块/子块索引）
- PDF/DOCX/TXT：unstructured 提取纯文本 + 页码 → 再用递归切块

入口统一在 chunker.py；parser 只负责"文件 → 文本段落"，不含分块逻辑。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------


@dataclass
class ParsedElement:
    """解析出的一个语义元素（标题/段落/列表项）"""

    text: str
    element_type: str = "paragraph"  # title / heading1..6 / paragraph / list_item / table
    heading_path: str = ""  # 标题层级路径，如 "云智科技售后服务政策/保修政策"
    page: int | None = None


@dataclass
class ParsedDoc:
    """一份文档的解析结果"""

    doc_id: str  # 文件名（去扩展名，唯一）
    title: str
    source_path: str
    elements: list[ParsedElement] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n\n".join(e.text for e in self.elements if e.text.strip())


SUPPORTED_EXTS = {".md", ".markdown", ".txt", ".pdf", ".docx"}


# ---------------------------------------------------------------------------
# 解析器
# ---------------------------------------------------------------------------


def parse_file(path: str | Path) -> ParsedDoc:
    """解析单份文件 → ParsedDoc。

    支持：.md/.markdown/.txt/.pdf/.docx
    """
    p = Path(path)
    ext = p.suffix.lower()
    if ext not in SUPPORTED_EXTS:
        raise ValueError(f"不支持的格式: {ext}，支持 {sorted(SUPPORTED_EXTS)}")

    doc_id = p.stem
    elements: list[ParsedElement] = []

    if ext in {".md", ".markdown"}:
        elements = _parse_markdown(p)
    else:
        elements = _parse_with_unstructured(p)

    return ParsedDoc(
        doc_id=doc_id,
        title=p.stem,
        source_path=str(p),
        elements=elements,
    )


def _parse_markdown(path: Path) -> list[ParsedElement]:
    """Markdown：按标题层级解析（不做分块，只标记 heading_path）。"""
    elements: list[ParsedElement] = []
    heading_stack: list[str] = []  # 标题栈，用于构建 heading_path

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue

        # 标题行：## 云智科技售后服务政策
        if line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            title = line.lstrip("#").strip()
            # 栈操作：level 对应层级（1-6）
            heading_stack = heading_stack[: level - 1] + [title]
            elements.append(
                ParsedElement(
                    text=title,
                    element_type=f"heading{min(level, 6)}",
                    heading_path="/".join(heading_stack),
                )
            )
        else:
            # 普通行：归入"当前标题"下的段落
            elements.append(
                ParsedElement(
                    text=line,
                    element_type="paragraph",
                    heading_path="/".join(heading_stack),
                )
            )
    return elements


def _parse_with_unstructured(path: Path) -> list[ParsedElement]:
    """PDF/DOCX/TXT：unstructured 提取元素 + 页码。"""
    try:
        from unstructured.partition.auto import partition
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("unstructured 未安装，请先 `uv add unstructured`") from e

    elements: list[ParsedElement] = []
    try:
        raw_elements = partition(filename=str(path))
    except Exception as e:  # unstructured 抛的异常类型多，统一兜底
        raise RuntimeError(f"unstructured 解析失败 {path.name}: {e}") from e

    for el in raw_elements:
        text = str(getattr(el, "text", "") or "").strip()
        if not text:
            continue
        meta = getattr(el, "metadata", None) or {}
        page = getattr(meta, "page_number", None)
        el_type = getattr(el, "category", "paragraph") or "paragraph"
        elements.append(
            ParsedElement(
                text=text,
                element_type=el_type,
                page=int(page) if page else None,
            )
        )
    return elements


def parse_directory(src_dir: str | Path) -> list[ParsedDoc]:
    """解析目录下所有支持的文件（递归）。"""
    src = Path(src_dir)
    docs: list[ParsedDoc] = []
    for p in sorted(src.rglob("*")):
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTS:
            try:
                docs.append(parse_file(p))
            except Exception as e:
                print(f"  ⚠ 跳过 {p.name}: {e}")
    return docs
