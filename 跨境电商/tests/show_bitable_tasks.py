import sys
sys.path.insert(0, r"d:\跨境电商全域业务智能 Agent")
sys.path.insert(0, r"d:\跨境电商全域业务智能 Agent\agents\采购Agent")

from procurement_agent.core.db import execute_query

# Show all tasks
result = execute_query(
    "SELECT id, task_content, task_type, priority, status, received_at FROM feishu_bitable_tasks ORDER BY id DESC LIMIT 10"
)
print("当前飞书任务列表:")
print("-" * 80)
for row in result:
    print(f"  id={row['id']}, content='{row['task_content']}', type={row['task_type']}, priority={row['priority']}, status={row['status']}, time={row['received_at']}")
print("-" * 80)
print(f"共 {len(result)} 条记录")
