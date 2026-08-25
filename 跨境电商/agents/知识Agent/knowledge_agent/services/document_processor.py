from pathlib import Path
from typing import List
from langchain_community.document_loaders import PyPDFLoader
from langchain.schema import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter
from knowledge_agent.core.config import RAW_DOCS_DIR, CHUNK_SIZE, CHUNK_OVERLAP


def load_all_pdf_as_single_doc() -> List[Document]:
    """遍历 raw_docs 所有 PDF，一个 PDF 输出 1 个 Document（合并全部页面）"""
    all_pdf_docs = []
    # 递归扫描子目录下的所有 PDF
    pdf_paths = list(RAW_DOCS_DIR.rglob("*.pdf"))

    for pdf_path in pdf_paths:
        loader = PyPDFLoader(str(pdf_path))
        page_list = loader.load()

        full_text = "\n".join([page.page_content for page in page_list])
        doc = Document(
            page_content=full_text,
            metadata={
                "source_file": str(pdf_path),
                "file_name": pdf_path.name
            }
        )
        all_pdf_docs.append(doc)

    return all_pdf_docs


def split_document_to_chunk(
    docs: List[Document],
    chunk_size: int = None,
    chunk_overlap: int = None
) -> List[Document]:
    """把整份 PDF 文档切分为适合向量库的小块"""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size or CHUNK_SIZE,
        chunk_overlap=chunk_overlap or CHUNK_OVERLAP
    )
    return splitter.split_documents(docs)


if __name__ == "__main__":
    pdf_docs = load_all_pdf_as_single_doc()
    print(f"读取到 PDF 总数：{len(pdf_docs)}")
    chunk_result = split_document_to_chunk(pdf_docs)
    print(f"切分后文本块总数：{len(chunk_result)}")