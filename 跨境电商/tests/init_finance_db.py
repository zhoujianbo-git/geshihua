"""执行财务Agent数据库初始化SQL"""
import pymysql

conn = pymysql.connect(host="127.0.0.1", port=3306, user="root", password="123456", database="procurement_db", charset="utf8mb4")
cursor = conn.cursor()

sqls = [
    # 1. ALTER review_records - 添加缺失列
    """ALTER TABLE review_records
       ADD COLUMN human_modifications TEXT COMMENT '人工修改建议JSON' AFTER comment""",
    """ALTER TABLE review_records
       ADD COLUMN source_review_id VARCHAR(32) DEFAULT '' COMMENT '来源审核单号' AFTER human_modifications""",
    """ALTER TABLE review_records
       ADD COLUMN reject_reason TEXT COMMENT '驳回原因' AFTER source_review_id""",
    # 修改 trigger_type 枚举
    """ALTER TABLE review_records
       MODIFY COLUMN trigger_type ENUM('schedule','manual','retrigger') NOT NULL DEFAULT 'schedule'""",
    """ALTER TABLE procurement_records
       MODIFY COLUMN trigger_type ENUM('schedule','manual','retrigger') DEFAULT 'schedule'""",

    # 2. 财务采购收件箱
    """CREATE TABLE IF NOT EXISTS finance_procurement_inbox (
        id INT AUTO_INCREMENT PRIMARY KEY,
        review_id VARCHAR(32) NOT NULL UNIQUE COMMENT '关联采购审核单号',
        approver VARCHAR(64) DEFAULT '' COMMENT '采购审批人',
        comment TEXT COMMENT '备注',
        total_qty INT NOT NULL DEFAULT 0,
        total_cost DECIMAL(12,2) NOT NULL DEFAULT 0,
        item_count INT NOT NULL DEFAULT 0,
        budget_check_passed TINYINT(1) DEFAULT 1,
        purchase_order_id VARCHAR(64) DEFAULT '',
        trigger_type VARCHAR(32) DEFAULT 'manual',
        status ENUM('received','budget_checked','reviewing','approved','rejected','paid','archived') NOT NULL DEFAULT 'received',
        budget_status VARCHAR(32) DEFAULT '',
        payment_status VARCHAR(32) DEFAULT '',
        payment_id VARCHAR(64) DEFAULT '',
        ledger_status VARCHAR(32) DEFAULT '',
        voucher_no VARCHAR(64) DEFAULT '',
        received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        reviewed_at TIMESTAMP NULL DEFAULT NULL,
        archived_at TIMESTAMP NULL DEFAULT NULL,
        INDEX idx_status (status),
        INDEX idx_review_id (review_id)
    ) ENGINE=InnoDB COMMENT='财务采购收件箱'""",

    # 3. 财务拨款流水
    """CREATE TABLE IF NOT EXISTS finance_payments (
        id INT AUTO_INCREMENT PRIMARY KEY,
        payment_id VARCHAR(64) NOT NULL UNIQUE,
        review_id VARCHAR(32) NOT NULL,
        amount DECIMAL(12,2) NOT NULL DEFAULT 0,
        payment_method VARCHAR(32) DEFAULT 'bank_transfer',
        status ENUM('pending','paid','failed','cancelled') NOT NULL DEFAULT 'pending',
        note TEXT,
        paid_at TIMESTAMP NULL DEFAULT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_review_id (review_id),
        INDEX idx_status (status)
    ) ENGINE=InnoDB COMMENT='财务拨款流水'""",

    # 4. 财务记账凭证
    """CREATE TABLE IF NOT EXISTS finance_ledger (
        id INT AUTO_INCREMENT PRIMARY KEY,
        voucher_no VARCHAR(64) NOT NULL,
        review_id VARCHAR(32) NOT NULL,
        account VARCHAR(64) NOT NULL,
        direction ENUM('debit','credit') NOT NULL,
        amount DECIMAL(12,2) NOT NULL DEFAULT 0,
        entry_type VARCHAR(32) DEFAULT 'procurement',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_voucher (voucher_no),
        INDEX idx_review_id (review_id)
    ) ENGINE=InnoDB COMMENT='财务记账凭证'""",
]

for i, sql in enumerate(sqls):
    try:
        cursor.execute(sql)
        conn.commit()
        print(f"[{i+1}/{len(sqls)}] OK: {sql[:60]}...")
    except Exception as e:
        if "Duplicate column" in str(e):
            print(f"[{i+1}/{len(sqls)}] SKIP (already exists): {str(e)[:80]}")
        else:
            print(f"[{i+1}/{len(sqls)}] ERROR: {str(e)[:100]}")

# 验证
cursor.execute("SHOW TABLES")
tables = [r[0] for r in cursor.fetchall()]
print(f"\n当前数据库表: {tables}")

cursor.close()
conn.close()
print("\n✅ 财务表初始化完成")
