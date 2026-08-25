"""直接触发知识库全量同步（绕过RabbitMQ）"""
import sys
sys.path.insert(0, r"d:\跨境电商全域业务智能 Agent")
sys.path.insert(0, r"d:\跨境电商全域业务智能 Agent\agents\知识Agent")

from knowledge_agent.services.vector_writer import _handle_sync

print("开始全量知识库同步（使用新的文本清洗逻辑）...")
print("=" * 60)
try:
    _handle_sync()
    print("=" * 60)
    print("同步完成！所有文档已使用新清洗逻辑重新入库。")
except Exception as e:
    print(f"同步出错: {e}")
    import traceback
    traceback.print_exc()
