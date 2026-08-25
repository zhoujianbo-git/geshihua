"""
采购Agent数据库初始化脚本
执行: python agents/采购Agent/procurement_agent/data/init_db.py
"""
import pymysql

DB_HOST = "127.0.0.1"
DB_PORT = 3306
DB_USER = "root"
DB_PASS = "123456"
DB_NAME = "procurement_db"


def init():
    # 1. 连接MySQL（不指定数据库），创建数据库
    conn = pymysql.connect(host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASS,
                           charset="utf8mb4")
    cur = conn.cursor()
    cur.execute(f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    conn.close()

    # 2. 连接到目标数据库，执行建表和数据插入
    conn = pymysql.connect(host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASS,
                           database=DB_NAME, charset="utf8mb4")
    cur = conn.cursor()

    # ── 建表 ──
    tables = [
        """DROP TABLE IF EXISTS inventory""",
        """CREATE TABLE inventory (
            id INT AUTO_INCREMENT PRIMARY KEY,
            sku VARCHAR(64) NOT NULL UNIQUE,
            name VARCHAR(128) NOT NULL,
            category VARCHAR(64) NOT NULL DEFAULT '',
            goods_type ENUM('old','new') NOT NULL DEFAULT 'old',
            current_stock INT NOT NULL DEFAULT 0,
            in_transit INT NOT NULL DEFAULT 0,
            safety_stock INT NOT NULL DEFAULT 0,
            daily_sales_avg DECIMAL(10,2) NOT NULL DEFAULT 0,
            unit_cost DECIMAL(10,2) NOT NULL DEFAULT 0,
            warehouse VARCHAR(64) NOT NULL DEFAULT '',
            supplier VARCHAR(128) NOT NULL DEFAULT '',
            last_restock_date DATE DEFAULT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_category (category),
            INDEX idx_goods_type (goods_type),
            INDEX idx_sku (sku)
        ) ENGINE=InnoDB""",

        """DROP TABLE IF EXISTS procurement_rules""",
        """CREATE TABLE procurement_rules (
            id INT AUTO_INCREMENT PRIMARY KEY,
            rule_name VARCHAR(128) NOT NULL,
            rule_type ENUM('restock','new_product','emergency','seasonal') NOT NULL DEFAULT 'restock',
            category VARCHAR(64) DEFAULT '',
            safety_stock_days INT NOT NULL DEFAULT 7,
            min_order_qty INT NOT NULL DEFAULT 50,
            max_order_qty INT NOT NULL DEFAULT 5000,
            reorder_point_days INT NOT NULL DEFAULT 3,
            batch_round INT NOT NULL DEFAULT 50,
            description TEXT,
            is_active TINYINT(1) NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_rule_type (rule_type),
            INDEX idx_active (is_active)
        ) ENGINE=InnoDB""",

        """DROP TABLE IF EXISTS review_records""",
        """CREATE TABLE review_records (
            id INT AUTO_INCREMENT PRIMARY KEY,
            review_id VARCHAR(32) NOT NULL UNIQUE,
            status ENUM('pending','approved','rejected') NOT NULL DEFAULT 'pending',
            trigger_type ENUM('schedule','manual') NOT NULL DEFAULT 'schedule',
            workflow_run_id VARCHAR(64) DEFAULT '',
            approver VARCHAR(64) DEFAULT '',
            comment TEXT,
            suggestion_count INT NOT NULL DEFAULT 0,
            total_suggested_qty INT NOT NULL DEFAULT 0,
            total_final_qty INT NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            reviewed_at TIMESTAMP NULL DEFAULT NULL,
            INDEX idx_status (status),
            INDEX idx_created (created_at)
        ) ENGINE=InnoDB""",

        """DROP TABLE IF EXISTS review_items""",
        """CREATE TABLE review_items (
            id INT AUTO_INCREMENT PRIMARY KEY,
            review_id VARCHAR(32) NOT NULL,
            sku VARCHAR(64) NOT NULL,
            sku_name VARCHAR(128) NOT NULL DEFAULT '',
            category VARCHAR(64) DEFAULT '',
            current_stock INT NOT NULL DEFAULT 0,
            safety_stock INT NOT NULL DEFAULT 0,
            daily_sales_avg DECIMAL(10,2) DEFAULT 0,
            ai_suggested_qty INT NOT NULL DEFAULT 0,
            human_modified_qty INT DEFAULT NULL,
            reason TEXT,
            modify_reason TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_review_id (review_id),
            INDEX idx_sku (sku)
        ) ENGINE=InnoDB""",

        """DROP TABLE IF EXISTS procurement_records""",
        """CREATE TABLE procurement_records (
            id INT AUTO_INCREMENT PRIMARY KEY,
            record_id VARCHAR(32) NOT NULL UNIQUE,
            review_id VARCHAR(32) DEFAULT '',
            sku VARCHAR(64) NOT NULL,
            sku_name VARCHAR(128) NOT NULL DEFAULT '',
            category VARCHAR(64) DEFAULT '',
            quantity INT NOT NULL DEFAULT 0,
            unit_cost DECIMAL(10,2) DEFAULT 0,
            total_cost DECIMAL(12,2) DEFAULT 0,
            supplier VARCHAR(128) DEFAULT '',
            warehouse VARCHAR(64) DEFAULT '',
            trigger_type ENUM('schedule','manual') DEFAULT 'schedule',
            source VARCHAR(64) DEFAULT '工作流自动生成',
            approval_status ENUM('approved','ordered','received','cancelled') DEFAULT 'approved',
            approver VARCHAR(64) DEFAULT '',
            feishu_synced TINYINT(1) DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_sku (sku),
            INDEX idx_review_id (review_id),
            INDEX idx_created (created_at)
        ) ENGINE=InnoDB""",

        """DROP TABLE IF EXISTS workflow_logs""",
        """CREATE TABLE workflow_logs (
            id INT AUTO_INCREMENT PRIMARY KEY,
            workflow_run_id VARCHAR(64) NOT NULL,
            node_name VARCHAR(64) NOT NULL,
            action VARCHAR(32) NOT NULL,
            detail TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_run_id (workflow_run_id)
        ) ENGINE=InnoDB""",
    ]

    for sql in tables:
        cur.execute(sql)
    print("✓ 6张表创建成功")

    # ── 插入库存数据 (20个SKU) ──
    inventory_data = [
        # 护肤品（低库存，需要补货）
        ("TONER-CICA-150ML", "积雪草舒缓爽肤水 150ml", "护肤品", "old", 120, 50, 500, 15.0, 18.50, "广州白云仓", "广州美肌生物科技"),
        ("SERUM-HYALURONIC-30ML", "玻尿酸保湿精华 30ml", "护肤品", "old", 80, 0, 400, 20.0, 35.00, "广州白云仓", "深圳润泽化妆品"),
        ("CREAM-PEPTIDE-50G", "多肽抗皱面霜 50g", "护肤品", "old", 200, 100, 600, 12.0, 48.00, "广州白云仓", "广州美肌生物科技"),
        ("SUNSCREEN-SPF50-60ML", "清透防晒霜 SPF50 60ml", "护肤品", "old", 50, 0, 300, 25.0, 22.00, "广州白云仓", "上海日化集团"),
        # 面膜
        ("MASK-VITAMIN-C", "维C亮白面膜 5片装", "面膜", "old", 200, 300, 800, 25.0, 12.80, "广州白云仓", "杭州面膜工坊"),
        ("MASK-COLLAGEN-5P", "胶原蛋白补水面膜 5片装", "面膜", "old", 350, 0, 600, 18.0, 15.50, "广州白云仓", "杭州面膜工坊"),
        ("MASK-TEA-TREE-5P", "茶树控油面膜 5片装", "面膜", "old", 450, 200, 500, 10.0, 11.00, "广州白云仓", "杭州面膜工坊"),
        # 彩妆
        ("LIPSTICK-MATTE-01", "哑光口红 #01 正红色", "彩妆", "old", 80, 0, 200, 8.0, 28.00, "广州白云仓", "深圳彩妆王国"),
        ("LIPSTICK-MATTE-02", "哑光口红 #02 豆沙色", "彩妆", "old", 150, 50, 200, 10.0, 28.00, "广州白云仓", "深圳彩妆王国"),
        ("EYESHADOW-NUDE-9C", "大地色9色眼影盘", "彩妆", "old", 60, 0, 150, 6.0, 45.00, "广州白云仓", "深圳彩妆王国"),
        ("FOUNDATION-IVORY-30ML", "象牙白粉底液 30ml", "彩妆", "old", 90, 30, 180, 7.0, 52.00, "广州白云仓", "广州美肌生物科技"),
        # 洗护（库存充足）
        ("SHAMPOO-ARGAN-500ML", "摩洛哥坚果洗发水 500ml", "洗护", "old", 800, 0, 400, 8.0, 25.00, "广州白云仓", "上海日化集团"),
        ("CONDITIONER-ARGAN-500ML", "摩洛哥坚果护发素 500ml", "洗护", "old", 750, 100, 400, 7.0, 24.00, "广州白云仓", "上海日化集团"),
        ("BODY-LOTION-ROSE-300ML", "玫瑰身体乳 300ml", "洗护", "old", 600, 0, 350, 5.0, 32.00, "广州白云仓", "广州美肌生物科技"),
        # 新品
        ("NEW-SERUM-RETINOL-30ML", "视黄醇焕肤精华 30ml", "护肤品", "new", 0, 0, 500, 0.0, 42.00, "广州白云仓", "广州美肌生物科技"),
        ("NEW-MASK-CHARCOAL-5P", "竹炭清洁面膜 5片装", "面膜", "new", 0, 0, 600, 0.0, 13.00, "广州白云仓", "杭州面膜工坊"),
        ("NEW-LIPGLOSS-PLUMP", "丰唇唇釉 透明色", "彩妆", "new", 0, 0, 300, 0.0, 35.00, "广州白云仓", "深圳彩妆王国"),
        # 极低库存（紧急补货场景）
        ("TONER-ROSE-200ML", "玫瑰保湿化妆水 200ml", "护肤品", "old", 10, 0, 300, 22.0, 16.00, "广州白云仓", "广州美肌生物科技"),
        ("MASK-SNAIL-5P", "蜗牛粘液修复面膜 5片装", "面膜", "old", 15, 0, 400, 30.0, 18.00, "广州白云仓", "杭州面膜工坊"),
        ("EYELINER-WATERPROOF", "防水眼线笔 黑色", "彩妆", "old", 5, 0, 100, 12.0, 15.00, "广州白云仓", "深圳彩妆王国"),
    ]
    cur.executemany(
        "INSERT INTO inventory (sku,name,category,goods_type,current_stock,in_transit,safety_stock,daily_sales_avg,unit_cost,warehouse,supplier) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        inventory_data
    )
    print(f"✓ 库存数据插入 {len(inventory_data)} 条")

    # ── 采购规则 ──
    rules_data = [
        ("常规补货-护肤品", "restock", "护肤品", 7, 100, 3000, 3, 50, "护肤品类常规补货，安全库存7天"),
        ("常规补货-面膜", "restock", "面膜", 7, 200, 5000, 3, 100, "面膜品类常规补货，量大取整基数100"),
        ("常规补货-彩妆", "restock", "彩妆", 10, 50, 2000, 5, 50, "彩妆品类安全库存天数较高(10天)"),
        ("常规补货-洗护", "restock", "洗护", 7, 100, 3000, 3, 50, "洗护品类常规补货"),
        ("新品备货-全品类", "new_product", "", 14, 300, 5000, 0, 100, "新品首次备货，安全天数14天"),
        ("紧急补货", "emergency", "", 3, 50, 10000, 1, 10, "紧急补货，可售天数<1天触发"),
        ("季节性备货-防晒", "seasonal", "护肤品", 14, 200, 5000, 5, 100, "夏季防晒类提前备货"),
    ]
    cur.executemany(
        "INSERT INTO procurement_rules (rule_name,rule_type,category,safety_stock_days,min_order_qty,max_order_qty,reorder_point_days,batch_round,description) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        rules_data
    )
    print(f"✓ 采购规则插入 {len(rules_data)} 条")

    # ── 历史审核记录 ──
    cur.executemany(
        "INSERT INTO review_records (review_id,status,trigger_type,approver,comment,suggestion_count,total_suggested_qty,total_final_qty,created_at,reviewed_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        [
            ("REV-20260710-001", "approved", "schedule", "陈总", "审批通过，数量合理", 3, 1200, 1200, "2026-07-10 09:01:00", "2026-07-10 10:30:00"),
            ("REV-20260711-001", "approved", "schedule", "陈总", "同意补货", 2, 630, 630, "2026-07-11 09:01:00", "2026-07-11 11:00:00"),
            ("REV-20260712-001", "rejected", "manual", "陈总", "当前资金紧张，暂缓采购", 4, 2500, 0, "2026-07-12 14:30:00", "2026-07-12 16:00:00"),
        ]
    )
    print("✓ 历史审核记录插入 3 条")

    # ── 历史审核明细 ──
    cur.executemany(
        "INSERT INTO review_items (review_id,sku,sku_name,category,current_stock,safety_stock,daily_sales_avg,ai_suggested_qty,human_modified_qty,reason) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        [
            ("REV-20260710-001", "TONER-CICA-150ML", "积雪草舒缓爽肤水 150ml", "护肤品", 200, 500, 15.0, 405, 405, "库存不足，建议补货至安全水位"),
            ("REV-20260710-001", "MASK-VITAMIN-C", "维C亮白面膜 5片装", "面膜", 300, 800, 25.0, 675, 675, "日均销量高，需及时补货"),
            ("REV-20260710-001", "SERUM-HYALURONIC-30ML", "玻尿酸保湿精华 30ml", "护肤品", 150, 400, 20.0, 390, 120, "库存偏低但近期销量波动，保守补货"),
            ("REV-20260711-001", "SUNSCREEN-SPF50-60ML", "清透防晒霜 SPF50 60ml", "护肤品", 100, 300, 25.0, 375, 375, "夏季防晒需求旺盛"),
            ("REV-20260711-001", "EYESHADOW-NUDE-9C", "大地色9色眼影盘", "彩妆", 80, 150, 6.0, 112, 255, "人工调高数量，即将参加大促"),
        ]
    )
    print("✓ 历史审核明细插入 5 条")

    # ── 历史采购记录 ──
    cur.executemany(
        "INSERT INTO procurement_records (record_id,review_id,sku,sku_name,category,quantity,unit_cost,total_cost,supplier,warehouse,trigger_type,source,approver,feishu_synced,created_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        [
            ("PR-20260710-001", "REV-20260710-001", "TONER-CICA-150ML", "积雪草舒缓爽肤水 150ml", "护肤品", 405, 18.50, 7492.50, "广州美肌生物科技", "广州白云仓", "schedule", "工作流自动生成", "陈总", 1, "2026-07-10 10:31:00"),
            ("PR-20260710-002", "REV-20260710-001", "MASK-VITAMIN-C", "维C亮白面膜 5片装", "面膜", 675, 12.80, 8640.00, "杭州面膜工坊", "广州白云仓", "schedule", "工作流自动生成", "陈总", 1, "2026-07-10 10:31:00"),
            ("PR-20260710-003", "REV-20260710-001", "SERUM-HYALURONIC-30ML", "玻尿酸保湿精华 30ml", "护肤品", 120, 35.00, 4200.00, "深圳润泽化妆品", "广州白云仓", "schedule", "工作流自动生成", "陈总", 1, "2026-07-10 10:31:00"),
            ("PR-20260711-001", "REV-20260711-001", "SUNSCREEN-SPF50-60ML", "清透防晒霜 SPF50 60ml", "护肤品", 375, 22.00, 8250.00, "上海日化集团", "广州白云仓", "schedule", "工作流自动生成", "陈总", 1, "2026-07-11 11:01:00"),
            ("PR-20260711-002", "REV-20260711-001", "EYESHADOW-NUDE-9C", "大地色9色眼影盘", "彩妆", 255, 45.00, 11475.00, "深圳彩妆王国", "广州白云仓", "schedule", "工作流自动生成", "陈总", 1, "2026-07-11 11:01:00"),
        ]
    )
    print("✓ 历史采购记录插入 5 条")

    conn.commit()
    conn.close()
    print("\n═══ 数据库初始化完成 ═══")
    print(f"  数据库: {DB_NAME}")
    print(f"  表: inventory({len(inventory_data)}行), procurement_rules({len(rules_data)}行), review_records(3行), review_items(5行), procurement_records(5行), workflow_logs(0行)")


if __name__ == "__main__":
    init()
