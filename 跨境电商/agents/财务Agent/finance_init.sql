-- ============================================================
-- 财务Agent 数据库表初始化脚本
-- 在已有 procurement_db 基础上追加财务相关表
-- 执行方式: mysql -u root -p123456 < agents/财务Agent/finance_init.sql
-- ============================================================

USE procurement_db;

-- ── 1. 修改已有表：添加缺失列 ──────────────────────────
-- review_records 添加 human_modifications / source_review_id / reject_reason
ALTER TABLE review_records
  ADD COLUMN IF NOT EXISTS human_modifications TEXT COMMENT '人工修改建议JSON' AFTER comment,
  ADD COLUMN IF NOT EXISTS source_review_id VARCHAR(32) DEFAULT '' COMMENT '来源审核单号' AFTER human_modifications,
  ADD COLUMN IF NOT EXISTS reject_reason TEXT COMMENT '驳回原因' AFTER source_review_id;

-- 修改 trigger_type 枚举添加 'retrigger'
ALTER TABLE review_records
  MODIFY COLUMN trigger_type ENUM('schedule','manual','retrigger') NOT NULL DEFAULT 'schedule';
ALTER TABLE procurement_records
  MODIFY COLUMN trigger_type ENUM('schedule','manual','retrigger') DEFAULT 'schedule';

-- ── 2. 财务采购收件箱 ────────────────────────────────────
CREATE TABLE IF NOT EXISTS finance_procurement_inbox (
    id INT AUTO_INCREMENT PRIMARY KEY,
    review_id VARCHAR(32) NOT NULL UNIQUE COMMENT '关联采购审核单号',
    approver VARCHAR(64) DEFAULT '' COMMENT '采购审批人',
    comment TEXT COMMENT '备注',
    total_qty INT NOT NULL DEFAULT 0 COMMENT '总采购数量',
    total_cost DECIMAL(12,2) NOT NULL DEFAULT 0 COMMENT '总采购金额',
    item_count INT NOT NULL DEFAULT 0 COMMENT 'SKU数量',
    budget_check_passed TINYINT(1) DEFAULT 1 COMMENT '采购预算校验是否通过',
    purchase_order_id VARCHAR(64) DEFAULT '' COMMENT '采购单号',
    trigger_type VARCHAR(32) DEFAULT 'manual' COMMENT '触发方式',
    status ENUM('received','budget_checked','reviewing','approved','rejected','paid','archived') NOT NULL DEFAULT 'received',
    budget_status VARCHAR(32) DEFAULT '' COMMENT '预算状态: passed/exceeded',
    payment_status VARCHAR(32) DEFAULT '' COMMENT '拨款状态: paid/pending',
    payment_id VARCHAR(64) DEFAULT '' COMMENT '拨款单号',
    ledger_status VARCHAR(32) DEFAULT '' COMMENT '记账状态: recorded/pending',
    voucher_no VARCHAR(64) DEFAULT '' COMMENT '会计凭证号',
    received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    reviewed_at TIMESTAMP NULL DEFAULT NULL,
    archived_at TIMESTAMP NULL DEFAULT NULL,
    INDEX idx_status (status),
    INDEX idx_review_id (review_id)
) ENGINE=InnoDB COMMENT='财务采购收件箱';

-- ── 3. 财务拨款流水表 ────────────────────────────────────
CREATE TABLE IF NOT EXISTS finance_payments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    payment_id VARCHAR(64) NOT NULL UNIQUE COMMENT '拨款单号 PAY-xxx',
    review_id VARCHAR(32) NOT NULL COMMENT '关联采购审核单号',
    amount DECIMAL(12,2) NOT NULL DEFAULT 0 COMMENT '拨款金额',
    payment_method VARCHAR(32) DEFAULT 'bank_transfer' COMMENT '拨款方式',
    status ENUM('pending','paid','failed','cancelled') NOT NULL DEFAULT 'pending',
    note TEXT COMMENT '备注',
    paid_at TIMESTAMP NULL DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_review_id (review_id),
    INDEX idx_status (status)
) ENGINE=InnoDB COMMENT='财务拨款流水';

-- ── 4. 财务记账凭证表（借贷双录） ────────────────────────
CREATE TABLE IF NOT EXISTS finance_ledger (
    id INT AUTO_INCREMENT PRIMARY KEY,
    voucher_no VARCHAR(64) NOT NULL COMMENT '会计凭证号',
    review_id VARCHAR(32) NOT NULL COMMENT '关联采购审核单号',
    account VARCHAR(64) NOT NULL COMMENT '科目名称',
    direction ENUM('debit','credit') NOT NULL COMMENT '借方/贷方',
    amount DECIMAL(12,2) NOT NULL DEFAULT 0 COMMENT '金额',
    entry_type VARCHAR(32) DEFAULT 'procurement' COMMENT '业务类型',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_voucher (voucher_no),
    INDEX idx_review_id (review_id)
) ENGINE=InnoDB COMMENT='财务记账凭证';

-- ── 5. 飞书多维表格任务表 ───────────────────────────────
CREATE TABLE IF NOT EXISTS feishu_bitable_tasks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    record_id VARCHAR(64) DEFAULT '' COMMENT '飞书多维表格记录ID',
    task_content TEXT NOT NULL COMMENT '任务文本内容',
    task_type VARCHAR(32) DEFAULT 'inventory_adjust' COMMENT '任务类型',
    priority VARCHAR(16) DEFAULT 'normal' COMMENT '优先级',
    source VARCHAR(32) DEFAULT 'feishu_bitable' COMMENT '来源',
    status ENUM('pending','processed','ignored') NOT NULL DEFAULT 'pending',
    processed_review_id VARCHAR(32) DEFAULT '',
    raw_data JSON COMMENT '飞书原始数据',
    received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMP NULL DEFAULT NULL,
    INDEX idx_status (status),
    INDEX idx_received (received_at)
) ENGINE=InnoDB COMMENT='飞书多维表格任务接收表';

SELECT '✅ 财务Agent表初始化完成' AS result;
