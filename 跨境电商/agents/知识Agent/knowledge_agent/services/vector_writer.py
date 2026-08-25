"""
向量库写入服务（RabbitMQ 消费者）
所有对 FAISS + SQLite 向量库的写操作统一由此模块串行处理，
通过 RabbitMQ 消息队列保证同一时间只有一个写操作在执行，彻底避免并发锁冲突。
"""

import json
import threading
import time
from pathlib import Path

import pika

from knowledge_agent.core.config import (
    RABBITMQ_HOST,
    RABBITMQ_PORT,
    RABBITMQ_USER,
    RABBITMQ_PASSWORD,
    RABBITMQ_VHOST,
    RABBITMQ_QUEUE,
    RAW_DOCS_DIR,
)
from knowledge_agent.services.vector_db import (
    batch_add_chunks,
    delete_pdf_all_chunks,
    read_document,
    split_document_chunk,
)
from knowledge_agent.services.md5_utils import (
    load_md5_record,
    save_md5_record,
    get_file_changes,
    build_new_record,
)

# ── 消费者线程状态 ──────────────────────────────────────────
_consumer_thread: threading.Thread | None = None
_stop_event = threading.Event()


# ── 任务处理函数 ────────────────────────────────────────────

def _handle_sync():
    """
    增量同步原始文档文件夹与向量库
    1. 读取上一次保存的 md5 记录
    2. 扫描当前所有支持文件，对比得出新增/修改/删除文件
    3. 新增/修改：逐个文件处理，解析文档、切片、分批写入向量库
    4. 已删除文件：清除向量库内对应所有文本块
    5. 更新本地 md5 记录 json 文件
    """
    old_record = load_md5_record()
    print("[Sync] 当前已有文件 MD5 记录：", old_record)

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


def _handle_delete_file(file_name: str):
    """删除向量库中指定文件的全部 chunk"""
    print(f"[Writer] 删除文件向量数据：{file_name}")
    try:
        delete_pdf_all_chunks(file_name)
        print(f"[Writer] ✓ 已删除：{file_name}")
    except Exception as e:
        print(f"[Writer] ✗ 删除失败 {file_name}：{e}")


# ── 消息分发 ────────────────────────────────────────────────

def _dispatch(message_body: bytes):
    """根据 task_type 分发到对应处理函数"""
    try:
        task = json.loads(message_body)
    except json.JSONDecodeError as e:
        print(f"[Writer] 消息解析失败：{e}")
        return

    task_type = task.get("task_type")
    print(f"[Writer] 收到任务：{task_type}")

    if task_type == "sync":
        _handle_sync()
    elif task_type == "delete_file":
        _handle_delete_file(task.get("file_name", ""))
    else:
        print(f"[Writer] 未知任务类型：{task_type}")


# ── RabbitMQ 消费者主循环 ──────────────────────────────────

def _consumer_loop():
    """在独立线程中运行的消费者主循环"""
    print("[Writer] 消费者线程启动，等待任务...")
    while not _stop_event.is_set():
        try:
            credentials = pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PASSWORD)
            params = pika.ConnectionParameters(
                host=RABBITMQ_HOST,
                port=RABBITMQ_PORT,
                virtual_host=RABBITMQ_VHOST,
                credentials=credentials,
                heartbeat=60,
                blocked_connection_timeout=300,
            )
            conn = pika.BlockingConnection(params)
            channel = conn.channel()
            channel.queue_declare(queue=RABBITMQ_QUEUE, durable=True)

            # prefetch_count=1 保证同一时刻只处理一条消息
            channel.basic_qos(prefetch_count=1)
            channel.basic_consume(
                queue=RABBITMQ_QUEUE,
                on_message_callback=_on_message,
                auto_ack=False,
            )

            print("[Writer] 已连接 RabbitMQ，监听队列中...")
            channel.start_consuming()

        except pika.exceptions.AMQPConnectionError as e:
            if _stop_event.is_set():
                break
            print(f"[Writer] RabbitMQ 连接失败：{e}，5 秒后重试...")
            time.sleep(5)
        except Exception as e:
            if _stop_event.is_set():
                break
            print(f"[Writer] 消费者异常：{e}，5 秒后重试...")
            time.sleep(5)

    print("[Writer] 消费者线程已停止")


def _on_message(channel, method, properties, body):
    """消息回调：处理完成后 ACK"""
    try:
        _dispatch(body)
    except Exception as e:
        print(f"[Writer] 任务处理异常：{e}")
    finally:
        channel.basic_ack(delivery_tag=method.delivery_tag)


# ── 生命周期管理 ────────────────────────────────────────────

def start_consumer():
    """启动后台消费者线程（在 FastAPI 启动时调用）"""
    global _consumer_thread
    if _consumer_thread is not None and _consumer_thread.is_alive():
        print("[Writer] 消费者线程已在运行")
        return
    _stop_event.clear()
    _consumer_thread = threading.Thread(target=_consumer_loop, daemon=True, name="vector-writer")
    _consumer_thread.start()
    print("[Writer] 消费者线程已启动")


def stop_consumer():
    """停止消费者线程（在 FastAPI 关闭时调用）"""
    print("[Writer] 正在停止消费者线程...")
    _stop_event.set()
    if _consumer_thread is not None:
        _consumer_thread.join(timeout=10)
    print("[Writer] 消费者线程已停止")
