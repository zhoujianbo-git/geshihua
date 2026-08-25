from pathlib import Path
# 导入MD5公共工具
from common.md5_utils import (
    RAW_DOCS_DIR,
    load_md5_record,
    save_md5_record,
    get_file_md5,
    get_file_changes
)
from vector_store_server.vector_db_api import (
    read_single_pdf,
    split_document_chunk,
    batch_add_chunks,
    delete_pdf_all_chunks
)
def sync_knowledge_base():
    """
    增量同步原始PDF文件夹与向量库
    1. 读取上一次保存的md5记录
    2. 扫描当前所有PDF，对比得出新增/修改/删除文件
    3. 新增/修改：解析PDF、切片、写入向量库
    4. 已删除文件：清除向量库内对应所有文本块
    5. 更新本地md5记录json文件
    """
    # ========== 第一步：加载历史MD5记录 ==========
    old_record=load_md5_record()
    print("当前已有文件MD5记录：", old_record)
    # ========== 第二步：对比当前PDF与历史记录 ==========
    new, modify, delete = get_file_changes(old_record)
    print("新增文件：", new)
    print("修改文件：", modify)
    print("已删除文件：", delete)
    # ========== 第三步：处理新增、修改的PDF（需要写入向量库） ==========
    process_files = add_files + modify_files
    for file_name in process_files:
        pdf_path = RAW_DOCS_DIR / file_name
        print(f"正在处理文档：{file_name}")
     # 1. 如果是修改过的文件，先删除旧向量，避免重复
        if file_name in modify_files:
            delete_pdf_all_chunks(file_name)
            print(f"已删除 {file_name} 旧向量数据")

        # 2. 读取单份PDF全文内容
        pdf_content = read_single_pdf(pdf_path)
        # 3. 文本语义切片生成chunk
        chunk_list = split_document_chunk(pdf_content, file_name)
        batch_add_chunks(chunk_list)
          # ========== 第四步：处理已删除的PDF（清理向量库） ==========
    for del_file_name in del_files:
        delete_pdf_all_chunks(del_file_name)
        print(f"文档 {del_file_name} 已从本地删除，同步清理对应向量")

    # ========== 第五步：同步完成，保存最新MD5记录到logs/json ==========
    save_md5_record(new_record)
    print("===== 知识库增量同步全部完成 =====")
    return {
        "add_file_count": len(add_files),
        "modify_file_count": len(modify_files),
        "delete_file_count": len(del_files)
    }
if __name__ == "__main__":
    # 执行增量同步
  result = sync_knowledge_base()
  print("同步统计结果：", result)