"""Create feishu_bitable_tasks table"""
import pymysql

c = pymysql.connect(host="127.0.0.1", port=3306, user="root", password="123456", database="procurement_db")
cur = c.cursor()

sql = """
CREATE TABLE IF NOT EXISTS feishu_bitable_tasks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    record_id VARCHAR(64) DEFAULT '' COMMENT '飞书多维表格记录ID',
    task_content TEXT NOT NULL COMMENT '任务文本内容',
    task_type VARCHAR(32) DEFAULT 'inventory_adjust' COMMENT '任务类型: inventory_adjust/restock_request/stock_check',
    priority VARCHAR(16) DEFAULT 'normal' COMMENT '优先级: normal/urgent/low',
    source VARCHAR(32) DEFAULT 'feishu_bitable' COMMENT '来源',
    status ENUM('pending','processed','ignored') NOT NULL DEFAULT 'pending' COMMENT '处理状态',
    processed_review_id VARCHAR(32) DEFAULT '' COMMENT '关联的审核单号（处理后回填）',
    raw_data JSON COMMENT '飞书原始数据',
    received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMP NULL DEFAULT NULL,
    INDEX idx_status (status),
    INDEX idx_received (received_at)
) ENGINE=InnoDB COMMENT='飞书多维表格任务接收表'
"""

cur.execute(sql)
c.commit()
print("OK: feishu_bitable_tasks table created/verified")

# Check existing tables
cur.execute("SHOW TABLES")
tables = [r[0] for r in cur.fetchall()]
print(f"Tables in procurement_db: {tables}")

c.close()
