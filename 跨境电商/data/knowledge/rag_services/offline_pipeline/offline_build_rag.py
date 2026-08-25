from langchain_community.document_loaders import PyPDFLoader
from pathlib import Path

def load_all_pdf_as_single_doc():
    """遍历raw_docs所有PDF，一个PDF输出1个Document（合并全部页面）"""
    all_pdf_docs = []
    # 获取文件夹下所有pdf文件
    pdf_paths = list(RAW_DOCS_PATH.glob("*.pdf"))

    for pdf_path in pdf_paths:
        # 加载当前pdf所有页
        loader = PyPDFLoader(str(pdf_path))
        page_list = loader.load()

        # 把该pdf所有页面文字拼接成一整段
        full_text = "\n".join([page.page_content for page in page_list])
        # 把该pdf所有页面文字拼接成一整段，作为该pdf的文档内容
        doc = Document(
            page_content=full_text,
            metadata={
                "source_file": str(pdf_path),
                "file_name": pdf_path.name
            })
        all_pdf_docs.append(doc)
        return all_pdf_docs

def split_document_to_chunk(docs):
    """把整份PDF文档切分为适合向量库的小块"""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=100
    )
    return splitter.split_documents(docs)

if __name__=="__mian__":
    pdf_docs = load_all_pdf_as_single_doc()
    print(f"读取到PDF总数：{len(pdf_docs)}")
    # 第二步：语义切片，存入向量库使用
    chunk_result = split_document_to_chunk(pdf_docs)
    print(f"切分后文本块总数：{len(chunk_result)}")

