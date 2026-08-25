"""
知识库同步模块（CLI 入口）
直接调用时走本地同步（不经 MQ），适用于脚本手动执行场景。
后端服务内的同步请通过 MQ 发布任务（见 mq_producer.publish_sync_task）。
"""

import time
from pathlib import Path
from knowledge_agent.core.config import RAW_DOCS_DIR
from knowledge_agent.services.md5_utils import (
    load_md5_record,
    save_md5_record,
    get_file_changes,
    build_new_record,
)
from knowledge_agent.services.vector_db import (
    read_document,
    split_document_chunk,
    batch_add_chunks,
    delete_pdf_all_chunks,
)


def sync_knowledge_base():
    """
    增量同步原始文档文件夹与向量库（分批处理，避免卡死）
    1. 读取上一次保存的 md5 记录
    2. 扫描当前所有支持文件，对比得出新增/修改/删除文件
    3. 新增/修改：逐个文件处理，解析文档、切片、分批写入向量库
    4. 已删除文件：清除向量库内对应所有文本块
    5. 更新本地 md5 记录 json 文件

    注意：此函数直接执行写操作，仅供 CLI 脚本调用。
    后端服务内请通过 mq_producer.publish_sync_task() 发布任务。
    """
    old_record = load_md5_record()
    print("当前已有文件 MD5 记录：", old_record)

    new, modify, delete = get_file_changes(old_record)
    print(f"\n===== 开始知识库同步 =====")
    print(f"新增文件：{len(new)} 个")
    print(f"修改文件：{len(modify)} 个")
    print(f"已删除文件：{len(delete)} 个")

    process_files = new + modify
    total_files = len(process_files)
    success_count = 0
    failed_files = []

    for idx, rel_path in enumerate(process_files, 1):
        print(f"\n[{idx}/{total_files}] 处理文档：{rel_path}")
        start_time = time.time()

        try:
            pdf_path = RAW_DOCS_DIR / rel_path
            file_name = pdf_path.name

            parent_dir = Path(rel_path).parent
            category = parent_dir.name if str(parent_dir) != "." else "uncategorized"
            print(f"  分类：{category}")

            if rel_path in modify:
                delete_pdf_all_chunks(file_name)
                print(f"  已删除旧向量数据")

            print(f"  读取文档内容...")
            doc_content = read_document(str(pdf_path))
            print(f"  文档长度：{len(doc_content)} 字符")

            print(f"  切分文档块...")
            chunk_list = split_document_chunk(doc_content, file_name, category=category)
            print(f"  切分为 {len(chunk_list)} 个文本块")

            print(f"  写入向量库...")
            batch_add_chunks(chunk_list)

            elapsed = time.time() - start_time
            print(f"  ✓ 完成，耗时 {elapsed:.2f} 秒")
            success_count += 1

        except Exception as e:
            print(f"  ✗ 处理失败：{str(e)}")
            failed_files.append(rel_path)
            continue

    if delete:
        print(f"\n===== 清理已删除文档 =====")
        for del_file_name in delete:
            try:
                delete_pdf_all_chunks(Path(del_file_name).name)
                print(f"  ✓ 已清理：{del_file_name}")
            except Exception as e:
                print(f"  ✗ 清理失败 {del_file_name}：{str(e)}")

    new_record = build_new_record()
    save_md5_record(new_record)

    print(f"\n===== 知识库同步完成 =====")
    print(f"成功处理：{success_count}/{total_files} 个文件")
    if failed_files:
        print(f"失败文件：{len(failed_files)} 个")
        for f in failed_files:
            print(f"  - {f}")

    return {
        "add_file_count": len(new),
        "modify_file_count": len(modify),
        "delete_file_count": len(delete),
        "success_count": success_count,
        "failed_files": failed_files
    }


if __name__ == "__main__":
    result = sync_knowledge_base()
    print("同步统计结果：", result)
import socket
from pathlib import Path
from knowledge_agent.core.config import RAW_DOCS_DIR
from knowledge_agent.services.md5_utils import (
    load_md5_record,
    save_md5_record,
    get_file_changes,
    build_new_record,
)
from knowledge_agent.services.vector_db import (
    read_document,
    split_document_chunk,
    batch_add_chunks,
    delete_pdf_all_chunks,
)


def _check_backend_running() -> bool:
    """检查后端服务是否正在运行（端口9000被占用）"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(1)
    try:
        result = sock.connect_ex(('127.0.0.1', 9000))
        return result == 0
    finally:
        sock.close()


def sync_knowledge_base():
    """
    增量同步原始文档文件夹与向量库（分批处理，避免卡死）
    1. 读取上一次保存的 md5 记录
    2. 扫描当前所有支持文件，对比得出新增/修改/删除文件
    3. 新增/修改：逐个文件处理，解析文档、切片、分批写入向量库
    4. 已删除文件：清除向量库内对应所有文本块
    5. 更新本地 md5 记录 json 文件
    """
    import time

    # 预检：后端服务运行时禁止同步，避免 ChromaDB 文件锁冲突导致 HNSW 索引损坏
    if _check_backend_running():
        print("===== 错误：后端服务正在运行（端口9000）=====")
        print("请先停止后端服务，再执行同步脚本。")
        print("正确顺序：停止后端 → 执行同步 → 启动后端")
        return {
            "add_file_count": 0,
            "modify_file_count": 0,
            "delete_file_count": 0,
            "success_count": 0,
            "failed_files": [],
            "error": "后端服务正在运行，请先停止"
        }

    old_record = load_md5_record()
    print("当前已有文件 MD5 记录：", old_record)

    new, modify, delete = get_file_changes(old_record)
    print(f"\n===== 开始知识库同步 =====")
    print(f"新增文件：{len(new)} 个")
    print(f"修改文件：{len(modify)} 个")
    print(f"已删除文件：{len(delete)} 个")

    process_files = new + modify
    total_files = len(process_files)
    success_count = 0
    failed_files = []
    
    for idx, rel_path in enumerate(process_files, 1):
        print(f"\n[{idx}/{total_files}] 处理文档：{rel_path}")
        start_time = time.time()
        
        try:
            pdf_path = RAW_DOCS_DIR / rel_path
            file_name = pdf_path.name
            
            parent_dir = Path(rel_path).parent
            category = parent_dir.name if str(parent_dir) != "." else "uncategorized"
            print(f"  分类：{category}")

            if rel_path in modify:
                delete_pdf_all_chunks(file_name)
                print(f"  已删除旧向量数据")

            print(f"  读取文档内容...")
            doc_content = read_document(str(pdf_path))
            print(f"  文档长度：{len(doc_content)} 字符")
            
            print(f"  切分文档块...")
            chunk_list = split_document_chunk(doc_content, file_name, category=category)
            print(f"  切分为 {len(chunk_list)} 个文本块")
            
            print(f"  写入向量库...")
            batch_add_chunks(chunk_list)
            
            elapsed = time.time() - start_time
            print(f"  ✓ 完成，耗时 {elapsed:.2f} 秒")
            success_count += 1
            
        except Exception as e:
            print(f"  ✗ 处理失败：{str(e)}")
            failed_files.append(rel_path)
            continue

    if delete:
        print(f"\n===== 清理已删除文档 =====")
        for del_file_name in delete:
            try:
                delete_pdf_all_chunks(Path(del_file_name).name)
                print(f"  ✓ 已清理：{del_file_name}")
            except Exception as e:
                print(f"  ✗ 清理失败 {del_file_name}：{str(e)}")

    new_record = build_new_record()
    save_md5_record(new_record)
    
    print(f"\n===== 知识库同步完成 =====")
    print(f"成功处理：{success_count}/{total_files} 个文件")
    if failed_files:
        print(f"失败文件：{len(failed_files)} 个")
        for f in failed_files:
            print(f"  - {f}")

    return {
        "add_file_count": len(new),
        "modify_file_count": len(modify),
        "delete_file_count": len(delete),
        "success_count": success_count,
        "failed_files": failed_files
    }


if __name__ == "__main__":
    result = sync_knowledge_base()
    print("同步统计结果：", result)
