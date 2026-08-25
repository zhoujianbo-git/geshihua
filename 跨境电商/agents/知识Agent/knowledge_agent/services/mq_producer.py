"""
RabbitMQ 生产者 —— 发布向量库写任务到消息队列
所有对向量库的增删改操作统一通过此模块发布，由单一消费者串行处理，避免并发锁冲突。
"""

import json
import pika
from knowledge_agent.core.config import (
    RABBITMQ_HOST,
    RABBITMQ_PORT,
    RABBITMQ_USER,
    RABBITMQ_PASSWORD,
    RABBITMQ_VHOST,
    RABBITMQ_QUEUE,
)


def _get_connection():
    """创建 RabbitMQ 连接"""
    credentials = pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PASSWORD)
    params = pika.ConnectionParameters(
        host=RABBITMQ_HOST,
        port=RABBITMQ_PORT,
        virtual_host=RABBITMQ_VHOST,
        credentials=credentials,
    )
    return pika.BlockingConnection(params)


def _publish(task: dict):
    """发布一条任务消息到队列"""
    conn = _get_connection()
    try:
        channel = conn.channel()
        channel.queue_declare(queue=RABBITMQ_QUEUE, durable=True)
        channel.basic_publish(
            exchange="",
            routing_key=RABBITMQ_QUEUE,
            body=json.dumps(task, ensure_ascii=False),
            properties=pika.BasicProperties(delivery_mode=2),  # 消息持久化
        )
    finally:
        conn.close()


# ── 对外发布接口 ─────────────────────────────────────────

def publish_sync_task():
    """发布「增量同步」任务：扫描 raw_docs 目录，对比 MD5 后增删改向量库"""
    _publish({"task_type": "sync"})
    print("[MQ] 已发布增量同步任务")


def publish_delete_file_task(file_name: str):
    """发布「删除单文件」任务：清除向量库中指定文件的全部 chunk"""
    _publish({"task_type": "delete_file", "file_name": file_name})
    print(f"[MQ] 已发布删除文件任务：{file_name}")
