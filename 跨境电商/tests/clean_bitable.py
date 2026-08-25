import sys
sys.path.insert(0, r"d:\跨境电商全域业务智能 Agent")
sys.path.insert(0, r"d:\跨境电商全域业务智能 Agent\agents\采购Agent")

from procurement_agent.core.db import engine
from sqlalchemy import text

with engine.connect() as conn:
    # Delete garbage records
    conn.execute(text("DELETE FROM feishu_bitable_tasks WHERE id IN (3, 4)"))
    conn.commit()
    print("已删除 id=3, id=4 的垃圾记录")

# Show remaining
from procurement_agent.core.db import execute_query
result = execute_query(
    "SELECT id, task_content, task_type, priority, status FROM feishu_bitable_tasks ORDER BY id DESC"
)
print(f"\n剩余 {len(result)} 条有效记录:")
for row in result:
    print(f"  id={row['id']}, content='{row['task_content']}', status={row['status']}")
