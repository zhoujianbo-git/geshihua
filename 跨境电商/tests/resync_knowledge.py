"""触发知识库全量重新同步 - 清除MD5记录后重新同步所有文档"""
import sys
sys.path.insert(0, r"d:\跨境电商全域业务智能 Agent")
sys.path.insert(0, r"d:\跨境电商全域业务智能 Agent\agents\知识Agent")

import json
from pathlib import Path

# 清除MD5记录，让所有文件被视为"新增"
md5_record_path = Path(r"d:\跨境电商全域业务智能 Agent\data\knowledge\logs\file_md5_record.json")
if md5_record_path.exists():
    # 备份原记录
    backup_path = md5_record_path.with_suffix('.json.bak')
    backup_path.write_text(md5_record_path.read_text(encoding='utf-8'), encoding='utf-8')
    print(f"已备份原MD5记录到: {backup_path}")
    # 清空记录
    md5_record_path.write_text('{}', encoding='utf-8')
    print("已清除MD5记录，所有文件将被重新处理")
else:
    print("MD5记录不存在，无需清除")

# 删除旧的向量库数据
import tempfile
faiss_dir = Path(tempfile.gettempdir()) / "cross_border_agent_vector_db"
faiss_index = faiss_dir / "faiss_index.bin"
if faiss_index.exists():
    faiss_index.unlink()
    print(f"已删除旧FAISS索引: {faiss_index}")

# 删除SQLite元数据
sqlite_db = Path(r"d:\跨境电商全域业务智能 Agent\data\knowledge\vector_db\metadata.db")
if sqlite_db.exists():
    sqlite_db.unlink()
    print(f"已删除旧SQLite元数据: {sqlite_db}")

print("\n清理完成！请重启知识Agent服务以触发全量重新同步。")
print("或通过API调用同步接口。")
