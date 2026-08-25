-- ============================================================
-- 跨境电商全域业务智能 Agent — 全局数据库初始化脚本
-- ============================================================
-- 数据库: procurement_db
-- 包含: 采购Agent(1-6) + 财务Agent(7-9) + 飞书多维表格(10)
-- 共10张表 + 测试数据
-- 
-- 执行方式:
--   HeidiSQL: 右键连接 → 运行SQL文件 → 选择本文件
--   命令行:   mysql -u root -p < db/init_db.sql
--   执行后按 F5 刷新左侧数据库列表即可看到 procurement_db
-- ============================================================

CREATE DATABASE IF NOT EXISTS procurement_db
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE procurement_db;

-- ── 1. 商品库存表（本地仓库） ──────────────────────────
DROP TABLE IF EXISTS inventory;
CREATE TABLE inventory (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE COMMENT '商品SKU',
    name VARCHAR(128) NOT NULL COMMENT '商品名称',
    category VARCHAR(64) NOT NULL DEFAULT '' COMMENT '品类',
    goods_type ENUM('old','new') NOT NULL DEFAULT 'old' COMMENT 'old=在售老品 new=待上架新品',
    current_stock INT NOT NULL DEFAULT 0 COMMENT '当前库存',
    in_transit INT NOT NULL DEFAULT 0 COMMENT '在途数量',
    safety_stock INT NOT NULL DEFAULT 0 COMMENT '安全库存量',
    daily_sales_avg DECIMAL(10,2) NOT NULL DEFAULT 0 COMMENT '日均销量',
    unit_cost DECIMAL(10,2) NOT NULL DEFAULT 0 COMMENT '单位成本(元)',
    warehouse VARCHAR(64) NOT NULL DEFAULT '' COMMENT '仓库',
    supplier VARCHAR(128) NOT NULL DEFAULT '' COMMENT '供应商',
    last_restock_date DATE DEFAULT NULL COMMENT '最近一次补货日期',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_category (category),
    INDEX idx_goods_type (goods_type),
    INDEX idx_sku (sku)
) ENGINE=InnoDB COMMENT='商品库存表';

-- ── 2. 采购规则表 ────────────────────────────────────
DROP TABLE IF EXISTS procurement_rules;
CREATE TABLE procurement_rules (
    id INT AUTO_INCREMENT PRIMARY KEY,
    rule_name VARCHAR(128) NOT NULL COMMENT '规则名称',
    rule_type ENUM('restock','new_product','emergency','seasonal') NOT NULL DEFAULT 'restock'
        COMMENT 'restock=常规补货 new_product=新品备货 emergency=紧急补货 seasonal=季节性备货',
    category VARCHAR(64) DEFAULT '' COMMENT '适用品类，空=全品类',
    safety_stock_days INT NOT NULL DEFAULT 7 COMMENT '安全库存天数',
    min_order_qty INT NOT NULL DEFAULT 50 COMMENT '最小起订量',
    max_order_qty INT NOT NULL DEFAULT 5000 COMMENT '最大订购量',
    reorder_point_days INT NOT NULL DEFAULT 3 COMMENT '触发补货的可售天数阈值',
    batch_round INT NOT NULL DEFAULT 50 COMMENT '订购量向上取整基数',
    description TEXT COMMENT '规则说明',
    is_active TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否启用',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_rule_type (rule_type),
    INDEX idx_active (is_active)
) ENGINE=InnoDB COMMENT='采购规则配置表';

-- ── 3. 审核记录主表 ──────────────────────────────────
DROP TABLE IF EXISTS review_records;
CREATE TABLE review_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    review_id VARCHAR(32) NOT NULL UNIQUE COMMENT '审核单号 REV-xxx',
    status ENUM('pending','approved','rejected') NOT NULL DEFAULT 'pending' COMMENT '审核状态',
    trigger_type ENUM('schedule','manual','retrigger') NOT NULL DEFAULT 'schedule' COMMENT '触发方式',
    workflow_run_id VARCHAR(64) DEFAULT '' COMMENT 'n8n执行ID',
    approver VARCHAR(64) DEFAULT '' COMMENT '审批人',
    comment TEXT COMMENT '审批备注/拒绝原因',
    human_modifications TEXT COMMENT '人工修改建议JSON',
    source_review_id VARCHAR(32) DEFAULT '' COMMENT '来源审核单号（驳回重触发时关联）',
    reject_reason TEXT COMMENT '驳回原因',
    suggestion_count INT NOT NULL DEFAULT 0 COMMENT '建议条数',
    total_suggested_qty INT NOT NULL DEFAULT 0 COMMENT 'AI建议总数量',
    total_final_qty INT NOT NULL DEFAULT 0 COMMENT '最终确认总数量',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    reviewed_at TIMESTAMP NULL DEFAULT NULL,
    INDEX idx_status (status),
    INDEX idx_created (created_at)
) ENGINE=InnoDB COMMENT='审核记录主表';

-- ── 4. 审核明细表（AI建议 + 人工修改） ──────────────
DROP TABLE IF EXISTS review_items;
CREATE TABLE review_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    review_id VARCHAR(32) NOT NULL COMMENT '关联审核单号',
    sku VARCHAR(64) NOT NULL,
    sku_name VARCHAR(128) NOT NULL DEFAULT '',
    category VARCHAR(64) DEFAULT '',
    current_stock INT NOT NULL DEFAULT 0,
    safety_stock INT NOT NULL DEFAULT 0,
    daily_sales_avg DECIMAL(10,2) DEFAULT 0,
    ai_suggested_qty INT NOT NULL DEFAULT 0 COMMENT 'AI建议采购量',
    human_modified_qty INT DEFAULT NULL COMMENT '人工修改后采购量(NULL=未修改)',
    reason TEXT COMMENT 'AI建议理由',
    modify_reason TEXT COMMENT '人工修改原因',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_review_id (review_id),
    INDEX idx_sku (sku)
) ENGINE=InnoDB COMMENT='审核明细表';

-- ── 5. 采购记录表（审批通过后写入） ──────────────────
DROP TABLE IF EXISTS procurement_records;
CREATE TABLE procurement_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    record_id VARCHAR(32) NOT NULL UNIQUE COMMENT '采购记录编号 PR-xxx',
    review_id VARCHAR(32) DEFAULT '' COMMENT '关联审核单号',
    sku VARCHAR(64) NOT NULL,
    sku_name VARCHAR(128) NOT NULL DEFAULT '',
    category VARCHAR(64) DEFAULT '',
    quantity INT NOT NULL DEFAULT 0 COMMENT '采购数量',
    unit_cost DECIMAL(10,2) DEFAULT 0 COMMENT '单价',
    total_cost DECIMAL(12,2) DEFAULT 0 COMMENT '总金额',
    supplier VARCHAR(128) DEFAULT '' COMMENT '供应商',
    warehouse VARCHAR(64) DEFAULT '' COMMENT '仓库',
    trigger_type ENUM('schedule','manual','retrigger') DEFAULT 'schedule',
    source VARCHAR(64) DEFAULT '工作流自动生成',
    approval_status ENUM('approved','ordered','received','cancelled') DEFAULT 'approved',
    approver VARCHAR(64) DEFAULT '',
    feishu_synced TINYINT(1) DEFAULT 0 COMMENT '是否已同步飞书多维表格',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_sku (sku),
    INDEX idx_review_id (review_id),
    INDEX idx_created (created_at)
) ENGINE=InnoDB COMMENT='采购记录表';

-- ── 6. 工作流执行日志表 ──────────────────────────────
DROP TABLE IF EXISTS workflow_logs;
CREATE TABLE workflow_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    workflow_run_id VARCHAR(64) NOT NULL COMMENT 'n8n执行ID',
    node_name VARCHAR(64) NOT NULL COMMENT '节点名称',
    action VARCHAR(32) NOT NULL COMMENT '动作: start/success/error',
    detail TEXT COMMENT '详情JSON',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_run_id (workflow_run_id)
) ENGINE=InnoDB COMMENT='工作流执行日志';


-- ============================================================
-- 测试数据
-- ============================================================

-- ── 库存数据：20个SKU，覆盖多品类 ────────────────────
INSERT INTO inventory (sku, name, category, goods_type, current_stock, in_transit, safety_stock, daily_sales_avg, unit_cost, warehouse, supplier) VALUES
-- 护肤品（低库存，需要补货）
('TONER-CICA-150ML', '积雪草舒缓爽肤水 150ml', '护肤品', 'old', 120, 50, 500, 15.0, 18.50, '广州白云仓', '广州美肌生物科技'),
('SERUM-HYALURONIC-30ML', '玻尿酸保湿精华 30ml', '护肤品', 'old', 80, 0, 400, 20.0, 35.00, '广州白云仓', '深圳润泽化妆品'),
('CREAM-PEPTIDE-50G', '多肽抗皱面霜 50g', '护肤品', 'old', 200, 100, 600, 12.0, 48.00, '广州白云仓', '广州美肌生物科技'),
('SUNSCREEN-SPF50-60ML', '清透防晒霜 SPF50 60ml', '护肤品', 'old', 50, 0, 300, 25.0, 22.00, '广州白云仓', '上海日化集团'),
-- 面膜（中等库存）
('MASK-VITAMIN-C', '维C亮白面膜 5片装', '面膜', 'old', 200, 300, 800, 25.0, 12.80, '广州白云仓', '杭州面膜工坊'),
('MASK-COLLAGEN-5P', '胶原蛋白补水面膜 5片装', '面膜', 'old', 350, 0, 600, 18.0, 15.50, '广州白云仓', '杭州面膜工坊'),
('MASK-TEA-TREE-5P', '茶树控油面膜 5片装', '面膜', 'old', 450, 200, 500, 10.0, 11.00, '广州白云仓', '杭州面膜工坊'),
-- 彩妆（部分低库存）
('LIPSTICK-MATTE-01', '哑光口红 #01 正红色', '彩妆', 'old', 80, 0, 200, 8.0, 28.00, '广州白云仓', '深圳彩妆王国'),
('LIPSTICK-MATTE-02', '哑光口红 #02 豆沙色', '彩妆', 'old', 150, 50, 200, 10.0, 28.00, '广州白云仓', '深圳彩妆王国'),
('EYESHADOW-NUDE-9C', '大地色9色眼影盘', '彩妆', 'old', 60, 0, 150, 6.0, 45.00, '广州白云仓', '深圳彩妆王国'),
('FOUNDATION-IVORY-30ML', '象牙白粉底液 30ml', '彩妆', 'old', 90, 30, 180, 7.0, 52.00, '广州白云仓', '广州美肌生物科技'),
-- 洗护（库存充足）
('SHAMPOO-ARGAN-500ML', '摩洛哥坚果洗发水 500ml', '洗护', 'old', 800, 0, 400, 8.0, 25.00, '广州白云仓', '上海日化集团'),
('CONDITIONER-ARGAN-500ML', '摩洛哥坚果护发素 500ml', '洗护', 'old', 750, 100, 400, 7.0, 24.00, '广州白云仓', '上海日化集团'),
('BODY-LOTION-ROSE-300ML', '玫瑰身体乳 300ml', '洗护', 'old', 600, 0, 350, 5.0, 32.00, '广州白云仓', '广州美肌生物科技'),
-- 新品（待上架）
('NEW-SERUM-RETINOL-30ML', '视黄醇焕肤精华 30ml', '护肤品', 'new', 0, 0, 500, 0.0, 42.00, '广州白云仓', '广州美肌生物科技'),
('NEW-MASK-CHARCOAL-5P', '竹炭清洁面膜 5片装', '面膜', 'new', 0, 0, 600, 0.0, 13.00, '广州白云仓', '杭州面膜工坊'),
('NEW-LIPGLOSS-PLUMP', '丰唇唇釉 透明色', '彩妆', 'new', 0, 0, 300, 0.0, 35.00, '广州白云仓', '深圳彩妆王国'),
-- 极低库存（紧急补货场景）
('TONER-ROSE-200ML', '玫瑰保湿化妆水 200ml', '护肤品', 'old', 10, 0, 300, 22.0, 16.00, '广州白云仓', '广州美肌生物科技'),
('MASK-SNAIL-5P', '蜗牛粘液修复面膜 5片装', '面膜', 'old', 15, 0, 400, 30.0, 18.00, '广州白云仓', '杭州面膜工坊'),
('EYELINER-WATERPROOF', '防水眼线笔 黑色', '彩妆', 'old', 5, 0, 100, 12.0, 15.00, '广州白云仓', '深圳彩妆王国');

-- ── 采购规则数据 ─────────────────────────────────────
INSERT INTO procurement_rules (rule_name, rule_type, category, safety_stock_days, min_order_qty, max_order_qty, reorder_point_days, batch_round, description) VALUES
('常规补货-护肤品', 'restock', '护肤品', 7, 100, 3000, 3, 50, '护肤品类常规补货，安全库存7天，最小起订100件'),
('常规补货-面膜', 'restock', '面膜', 7, 200, 5000, 3, 100, '面膜品类常规补货，量大取整基数100'),
('常规补货-彩妆', 'restock', '彩妆', 10, 50, 2000, 5, 50, '彩妆品类安全库存天数较高(10天)'),
('常规补货-洗护', 'restock', '洗护', 7, 100, 3000, 3, 50, '洗护品类常规补货'),
('新品备货-全品类', 'new_product', '', 14, 300, 5000, 0, 100, '新品首次备货，安全天数14天，起订300件'),
('紧急补货', 'emergency', '', 3, 50, 10000, 1, 10, '紧急补货规则，可售天数<1天触发，起订量低'),
('季节性备货-防晒', 'seasonal', '护肤品', 14, 200, 5000, 5, 100, '夏季防晒类提前备货，安全天数14天');

-- ── 历史审核记录（模拟已有数据） ─────────────────────
INSERT INTO review_records (review_id, status, trigger_type, approver, comment, suggestion_count, total_suggested_qty, total_final_qty, created_at, reviewed_at) VALUES
('REV-20260710-001', 'approved', 'schedule', '陈总', '审批通过，数量合理', 3, 1200, 1200, '2026-07-10 09:01:00', '2026-07-10 10:30:00'),
('REV-20260711-001', 'approved', 'schedule', '陈总', '同意补货', 2, 630, 630, '2026-07-11 09:01:00', '2026-07-11 11:00:00'),
('REV-20260712-001', 'rejected', 'manual', '陈总', '当前资金紧张，暂缓采购', 4, 2500, 0, '2026-07-12 14:30:00', '2026-07-12 16:00:00');

-- ── 历史审核明细 ────────────────────────────────────
INSERT INTO review_items (review_id, sku, sku_name, category, current_stock, safety_stock, daily_sales_avg, ai_suggested_qty, human_modified_qty, reason) VALUES
('REV-20260710-001', 'TONER-CICA-150ML', '积雪草舒缓爽肤水 150ml', '护肤品', 200, 500, 15.0, 405, 405, '库存不足，建议补货至安全水位'),
('REV-20260710-001', 'MASK-VITAMIN-C', '维C亮白面膜 5片装', '面膜', 300, 800, 25.0, 675, 675, '日均销量高，需及时补货'),
('REV-20260710-001', 'SERUM-HYALURONIC-30ML', '玻尿酸保湿精华 30ml', '护肤品', 150, 400, 20.0, 390, 120, '库存偏低但近期销量波动，保守补货'),
('REV-20260711-001', 'SUNSCREEN-SPF50-60ML', '清透防晒霜 SPF50 60ml', '护肤品', 100, 300, 25.0, 375, 375, '夏季防晒需求旺盛'),
('REV-20260711-001', 'EYESHADOW-NUDE-9C', '大地色9色眼影盘', '彩妆', 80, 150, 6.0, 112, 255, '人工调高数量，即将参加大促');

-- ── 历史采购记录 ────────────────────────────────────
INSERT INTO procurement_records (record_id, review_id, sku, sku_name, category, quantity, unit_cost, total_cost, supplier, warehouse, trigger_type, source, approver, feishu_synced, created_at) VALUES
('PR-20260710-001', 'REV-20260710-001', 'TONER-CICA-150ML', '积雪草舒缓爽肤水 150ml', '护肤品', 405, 18.50, 7492.50, '广州美肌生物科技', '广州白云仓', 'schedule', '工作流自动生成', '陈总', 1, '2026-07-10 10:31:00'),
('PR-20260710-002', 'REV-20260710-001', 'MASK-VITAMIN-C', '维C亮白面膜 5片装', '面膜', 675, 12.80, 8640.00, '杭州面膜工坊', '广州白云仓', 'schedule', '工作流自动生成', '陈总', 1, '2026-07-10 10:31:00'),
('PR-20260710-003', 'REV-20260710-001', 'SERUM-HYALURONIC-30ML', '玻尿酸保湿精华 30ml', '护肤品', 120, 35.00, 4200.00, '深圳润泽化妆品', '广州白云仓', 'schedule', '工作流自动生成', '陈总', 1, '2026-07-10 10:31:00'),
('PR-20260711-001', 'REV-20260711-001', 'SUNSCREEN-SPF50-60ML', '清透防晒霜 SPF50 60ml', '护肤品', 375, 22.00, 8250.00, '上海日化集团', '广州白云仓', 'schedule', '工作流自动生成', '陈总', 1, '2026-07-11 11:01:00'),
('PR-20260711-002', 'REV-20260711-001', 'EYESHADOW-NUDE-9C', '大地色9色眼影盘', '彩妆', 255, 45.00, 11475.00, '深圳彩妆王国', '广州白云仓', 'schedule', '工作流自动生成', '陈总', 1, '2026-07-11 11:01:00');

-- ============================================================
-- 财务Agent 表结构
-- ============================================================

-- ── 7. 财务采购收件箱（接收采购审批通过后的数据） ──────
DROP TABLE IF EXISTS finance_procurement_inbox;
CREATE TABLE finance_procurement_inbox (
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

-- ── 8. 财务拨款流水表 ────────────────────────────────
DROP TABLE IF EXISTS finance_payments;
CREATE TABLE finance_payments (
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

-- ── 9. 财务记账凭证表（借贷双录） ──────────────────────
DROP TABLE IF EXISTS finance_ledger;
CREATE TABLE finance_ledger (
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

-- ── 10. 飞书多维表格任务表（接收飞书Bitable Webhook推送） ──
DROP TABLE IF EXISTS feishu_bitable_tasks;
CREATE TABLE feishu_bitable_tasks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    record_id VARCHAR(64) DEFAULT '' COMMENT '飞书多维表格记录ID',
    task_content TEXT NOT NULL COMMENT '任务文本内容（如：减少某某商品库存）',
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
) ENGINE=InnoDB COMMENT='飞书多维表格任务接收表';
