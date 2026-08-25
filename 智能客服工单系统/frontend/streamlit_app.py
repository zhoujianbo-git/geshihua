"""M2 端到端 demo：上传文档 → 入库 → 提问 → 看引用。

运行：streamlit run frontend/streamlit_app.py
（backend 目录下执行，确保 .env 与 app 包可导入）
"""
import sys
from pathlib import Path

# 确保能 import app 包（backend 目录）
BACKEND = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND))

import streamlit as st  # noqa: E402

st.set_page_config(page_title="云智智能客服 MVP", page_icon="🤖", layout="wide")

st.title("🤖 云智智能客服 MVP")
st.caption("RAG 问答原型：知识库 → 检索 → 生成 → 引用溯源")


# ---------------------------------------------------------------------------
# 侧边栏：知识库状态 + 上传
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("📚 知识库")

    try:
        from app.core.rag.pipeline.vector_store import get_vector_store
        store = get_vector_store()
        st.metric("向量块数", store.count())
    except Exception as e:
        st.error(f"向量库加载失败: {e}")
        store = None

    st.divider()
    st.subheader("上传文档")
    uploaded = st.file_uploader(
        "选择 .md / .pdf / .docx 文件", type=["md", "markdown", "pdf", "docx"]
    )
    if uploaded and st.button("入库", type="primary"):
        # 保存到临时目录 → 解析分块 → 向量化入库
        import tempfile
        from app.core.rag.pipeline.parser import parse_file
        from app.core.rag.pipeline.chunker import chunk_doc
        from app.core.rag.pipeline.embedder import get_embedder

        tmp = Path(tempfile.gettempdir()) / uploaded.name
        tmp.write_bytes(uploaded.getbuffer())
        try:
            doc = parse_file(tmp)
            chunks = chunk_doc(doc)
            embedder = get_embedder()
            store.add_chunks(
                [c.chunk_id for c in chunks],
                embedder.embed_texts([c.content for c in chunks]),
                [c.content for c in chunks],
                [
                    {
                        "doc_id": c.doc_id,
                        "doc_title": c.doc_title,
                        "heading_path": c.heading_path,
                        "source_page": c.source_page or 0,
                    }
                    for c in chunks
                ],
            )
            st.success(f"入库成功：{len(chunks)} 块（总计 {store.count()}）")
            st.rerun()
        except Exception as e:
            st.error(f"入库失败: {e}")

# ---------------------------------------------------------------------------
# 主区：聊天
# ---------------------------------------------------------------------------
from app.core.rag.rag_service import ask  # noqa: E402

if "history" not in st.session_state:
    st.session_state.history = []

# 清空按钮
col1, col2 = st.columns([6, 1])
with col2:
    if st.button("🗑 清空对话"):
        st.session_state.history = []
        st.rerun()

# 历史消息
for msg in st.session_state.history:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        for cit in msg.get("citations", []):
            st.caption(f"📄 {cit['doc_title']} §{cit['heading_path']}")

# 输入
if prompt := st.chat_input("请输入您的问题，例如：如何申请退款？"):
    st.session_state.history.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("正在检索知识库并生成回答..."):
            try:
                res = ask(prompt)
                answer = res.answer

                if answer.is_refused:
                    st.warning(answer.content)
                else:
                    st.markdown(answer.content)
                    # 置信度指示
                    if answer.confidence >= 0.75:
                        st.caption(f"✅ 置信度 {answer.confidence:.0%}")
                    else:
                        st.caption(f"⚠️ 置信度 {answer.confidence:.0%}（较低，建议人工确认）")
                    # 引用
                    if answer.citations:
                        st.divider()
                        st.caption("📎 参考资料：")
                        for cit in answer.citations:
                            with st.expander(f"📄 {cit.doc_title} §{cit.heading_path}"):
                                for c in res.retrieved:
                                    if c.chunk_id == cit.chunk_id:
                                        st.write(c.content)
                                        break

                st.session_state.history.append(
                    {
                        "role": "assistant",
                        "content": answer.content,
                        "citations": answer.citations,
                    }
                )
            except Exception as e:
                st.error(f"回答失败: {e}")
                st.session_state.history.append({"role": "assistant", "content": f"⚠️ 出错了: {e}"})
