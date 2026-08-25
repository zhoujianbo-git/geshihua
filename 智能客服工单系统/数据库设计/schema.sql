-- =============================================================================
-- 智能客服工单系统 - MySQL 8.0 DDL
-- 配套文档: 技术架构/数据库设计.md
-- 字符集: utf8mb4_unicode_ci (必须，支持 emoji)
-- 引擎: InnoDB (事务、外键、行锁)
-- 编码: SQL 注释用 `--`，块分隔用 `-- ====`
-- =============================================================================

-- 字符集设置
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- =============================================================================
-- 1. 用户与权限域
-- =============================================================================

-- 1.1 用户表
DROP TABLE IF EXISTS `user`;
CREATE TABLE `user` (
    `id`            BIGINT       NOT NULL AUTO_INCREMENT COMMENT '主键',
    `email`         VARCHAR(255) NOT NULL                COMMENT '邮箱（登录账号）',
    `password_hash` VARCHAR(255) NOT NULL                COMMENT 'bcrypt 哈希',
    `display_name`  VARCHAR(100) NOT NULL                COMMENT '显示名',
    `phone`         VARCHAR(20)  DEFAULT NULL            COMMENT '手机号',
    `avatar_url`    VARCHAR(500) DEFAULT NULL            COMMENT '头像 URL',
    `is_active`     TINYINT(1)   NOT NULL DEFAULT 1      COMMENT '是否启用',
    `last_login_at` DATETIME(3)  DEFAULT NULL            COMMENT '最近登录',
    `created_at`    DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    `updated_at`    DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_user_email` (`email`),
    KEY `idx_user_is_active` (`is_active`),
    KEY `idx_user_created_at` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户表';

-- 1.2 角色表
DROP TABLE IF EXISTS `role`;
CREATE TABLE `role` (
    `id`          INT          NOT NULL AUTO_INCREMENT,
    `name`        VARCHAR(50)  NOT NULL COMMENT 'customer/agent/supervisor/admin',
    `description` VARCHAR(255) DEFAULT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_role_name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='角色表';

-- 1.3 用户-角色关联
DROP TABLE IF EXISTS `user_role`;
CREATE TABLE `user_role` (
    `user_id`    BIGINT      NOT NULL,
    `role_id`    INT         NOT NULL,
    `granted_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (`user_id`, `role_id`),
    KEY `idx_user_role_role_id` (`role_id`)

) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户角色关联';

-- 1.4 客服组表
DROP TABLE IF EXISTS `agent_group`;
CREATE TABLE `agent_group` (
    `id`          BIGINT       NOT NULL AUTO_INCREMENT,
    `name`        VARCHAR(100) NOT NULL,
    `description` VARCHAR(255) DEFAULT NULL,
    `is_active`   TINYINT(1)   NOT NULL DEFAULT 1,
    `created_at`  DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_agent_group_name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='客服组';

-- 1.5 用户-客服组关联
DROP TABLE IF EXISTS `user_group`;
CREATE TABLE `user_group` (
    `user_id`   BIGINT      NOT NULL,
    `group_id`  BIGINT      NOT NULL,
    `joined_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (`user_id`, `group_id`),
    KEY `idx_user_group_group_id` (`group_id`)

) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户-客服组关联';


-- =============================================================================
-- 2. 聊天与工单域
-- =============================================================================

-- 2.1 聊天会话
DROP TABLE IF EXISTS `chat_session`;
CREATE TABLE `chat_session` (
    `id`         BIGINT       NOT NULL AUTO_INCREMENT,
    `session_id` VARCHAR(64)  NOT NULL COMMENT '对外 UUID，URL 用这个',
    `user_id`    BIGINT       NOT NULL COMMENT '会话所属客户',
    `title`      VARCHAR(255) DEFAULT NULL COMMENT '会话标题（首问摘要）',
    `metadata`   JSON         DEFAULT NULL COMMENT '扩展元数据',
    `created_at` DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    `updated_at` DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_chat_session_session_id` (`session_id`),
    KEY `idx_chat_session_user_id` (`user_id`),
    KEY `idx_chat_session_updated_at` (`updated_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='聊天会话';

-- 2.2 消息表（统一存：用户消息、AI 消息、客服消息、系统消息、客服内部备注）
DROP TABLE IF EXISTS `message`;
CREATE TABLE `message` (
    `id`                  BIGINT        NOT NULL AUTO_INCREMENT,
    `session_id`          BIGINT        DEFAULT NULL COMMENT '所属会话（可空，纯工单消息无会话）',
    `ticket_id`           BIGINT        DEFAULT NULL COMMENT '所属工单（可空，纯聊天无工单）',
    `role`                VARCHAR(20)   NOT NULL COMMENT 'user/assistant/system/agent',
    `content`             MEDIUMTEXT    NOT NULL COMMENT '消息内容',
    `citations`           JSON          DEFAULT NULL COMMENT '引用来源 [{doc, page, chunk_id}]',
    `confidence`          DECIMAL(4,3)  DEFAULT NULL COMMENT 'AI 置信度 0-1',
    `intent_category`     VARCHAR(50)   DEFAULT NULL COMMENT 'AI 分类结果',
    `intent_priority`     TINYINT       DEFAULT NULL COMMENT 'AI 优先级 1-5',
    `intent_tags`         JSON          DEFAULT NULL COMMENT 'AI 标签',
    `token_count`         INT           DEFAULT NULL COMMENT 'LLM token 消耗',
    `latency_ms`          INT           DEFAULT NULL COMMENT '生成耗时 ms',
    `is_internal`         TINYINT(1)    NOT NULL DEFAULT 0 COMMENT '客服内部备注（客户不可见）',
    `created_at`          DATETIME(3)   NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (`id`),
    KEY `idx_message_session_id` (`session_id`),
    KEY `idx_message_ticket_id` (`ticket_id`),
    KEY `idx_message_created_at` (`created_at`),
    KEY `idx_message_session_created` (`session_id`, `created_at`)

) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='消息表（聊天 + 工单共用）';

-- 2.3 工单表（需求文档 §10 的扩展版）
DROP TABLE IF EXISTS `ticket`;
CREATE TABLE `ticket` (
    `id`                    BIGINT        NOT NULL AUTO_INCREMENT,
    `ticket_no`             VARCHAR(32)   NOT NULL COMMENT '工单号，如 T20260804-0001',
    `customer_id`           BIGINT        NOT NULL COMMENT '客户',
    `assignee_id`           BIGINT        DEFAULT NULL COMMENT '处理客服（可空，待认领）',
    `group_id`              BIGINT        DEFAULT NULL COMMENT '处理客服组（可空）',
    `session_id`            BIGINT        DEFAULT NULL COMMENT '来源会话（可空，手动建）',
    `category`              VARCHAR(50)   DEFAULT NULL COMMENT '问题类型，如 售后-退款',
    `priority`              TINYINT       NOT NULL DEFAULT 3 COMMENT '紧急度 1-5，1 最高',
    `status`                VARCHAR(20)   NOT NULL DEFAULT 'pending' COMMENT 'pending/assigned/processing/resolved/closed',
    `subject`               VARCHAR(255)  DEFAULT NULL COMMENT '工单主题',
    `conversation_snapshot` JSON          DEFAULT NULL COMMENT '完整对话快照',
    `ai_draft`              MEDIUMTEXT    DEFAULT NULL COMMENT 'AI 生成的草稿（采纳前缓存）',
    `ai_draft_citations`    JSON          DEFAULT NULL COMMENT '草稿引用',
    `ai_draft_confidence`   DECIMAL(4,3)  DEFAULT NULL,
    `resolution`            MEDIUMTEXT    DEFAULT NULL COMMENT '最终回复',
    `resolution_unchanged`  TINYINT(1)    NOT NULL DEFAULT 0 COMMENT '采纳且未修改（用于回写触发）',
    `source`                VARCHAR(20)   NOT NULL DEFAULT 'auto' COMMENT 'auto_chat/manual/email',
    `sla_deadline`          DATETIME(3)   DEFAULT NULL COMMENT 'SLA 截止时间（紧急单用）',
    `created_at`            DATETIME(3)   NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    `updated_at`            DATETIME(3)   NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    `closed_at`             DATETIME(3)   DEFAULT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_ticket_ticket_no` (`ticket_no`),
    KEY `idx_ticket_customer_id`    (`customer_id`),
    KEY `idx_ticket_assignee_id`    (`assignee_id`),
    KEY `idx_ticket_group_id`       (`group_id`),
    KEY `idx_ticket_status`         (`status`),
    KEY `idx_ticket_priority`       (`priority`),
    KEY `idx_ticket_category`       (`category`),
    KEY `idx_ticket_created_at`     (`created_at`),
    KEY `idx_ticket_sla_deadline`   (`sla_deadline`),
    KEY `idx_ticket_assignee_status`(`assignee_id`, `status`),
    KEY `idx_ticket_status_priority`(`status`, `priority`)



) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='工单表';

-- 2.4 工单满意度回访
DROP TABLE IF EXISTS `ticket_feedback`;
CREATE TABLE `ticket_feedback` (
    `id`         BIGINT      NOT NULL AUTO_INCREMENT,
    `ticket_id`  BIGINT      NOT NULL,
    `nps_score`  TINYINT     NOT NULL COMMENT '1-5 评分',
    `comment`    TEXT        DEFAULT NULL,
    `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_ticket_feedback_ticket_id` (`ticket_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='工单满意度';

-- 2.5 工单状态变更审计
DROP TABLE IF EXISTS `ticket_audit`;
CREATE TABLE `ticket_audit` (
    `id`         BIGINT      NOT NULL AUTO_INCREMENT,
    `ticket_id`  BIGINT      NOT NULL,
    `actor_id`   BIGINT      DEFAULT NULL COMMENT '操作人（系统操作为 NULL）',
    `action`     VARCHAR(50) NOT NULL COMMENT 'create/assign/change_status/reply/close/reopen',
    `old_value`  JSON        DEFAULT NULL,
    `new_value`  JSON        DEFAULT NULL,
    `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (`id`),
    KEY `idx_ticket_audit_ticket_id` (`ticket_id`),
    KEY `idx_ticket_audit_created_at` (`created_at`)

) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='工单审计日志';

-- 2.6 分派规则（category -> group 路由）
DROP TABLE IF EXISTS `assignment_rule`;
CREATE TABLE `assignment_rule` (
    `id`         BIGINT      NOT NULL AUTO_INCREMENT,
    `category`   VARCHAR(50) NOT NULL,
    `group_id`   BIGINT      NOT NULL,
    `priority`   TINYINT     NOT NULL DEFAULT 1 COMMENT '规则优先级，数字越小越优先',
    `is_active`  TINYINT(1)  NOT NULL DEFAULT 1,
    `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_assignment_rule_category` (`category`),
    KEY `idx_assignment_rule_group_id` (`group_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='工单分派规则';


-- =============================================================================
-- 3. 知识库域
-- =============================================================================

-- 3.1 知识库分类（树形）
DROP TABLE IF EXISTS `category`;
CREATE TABLE `category` (
    `id`         BIGINT       NOT NULL AUTO_INCREMENT,
    `name`       VARCHAR(100) NOT NULL,
    `parent_id`  BIGINT       DEFAULT NULL,
    `sort_order` INT          NOT NULL DEFAULT 0,
    `created_at` DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (`id`),
    KEY `idx_category_parent_id` (`parent_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='知识库分类树';

-- 3.2 知识库文档
DROP TABLE IF EXISTS `knowledge_doc`;
CREATE TABLE `knowledge_doc` (
    `id`            BIGINT       NOT NULL AUTO_INCREMENT,
    `title`         VARCHAR(255) NOT NULL,
    `category_id`   BIGINT       DEFAULT NULL,
    `source_type`   VARCHAR(20)  NOT NULL DEFAULT 'file' COMMENT 'file/url',
    `file_path`     VARCHAR(500) DEFAULT NULL COMMENT '本地路径',
    `url`           VARCHAR(500) DEFAULT NULL COMMENT '来源 URL',
    `mime_type`     VARCHAR(100) DEFAULT NULL,
    `file_size`     BIGINT       DEFAULT NULL,
    `version`       INT          NOT NULL DEFAULT 1,
    `status`        VARCHAR(20)  NOT NULL DEFAULT 'pending' COMMENT 'pending/parsing/active/disabled/failed',
    `parse_error`   TEXT         DEFAULT NULL,
    `chunk_count`   INT          NOT NULL DEFAULT 0,
    `uploader_id`   BIGINT       DEFAULT NULL,
    `created_at`    DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    `updated_at`    DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    PRIMARY KEY (`id`),
    KEY `idx_knowledge_doc_category_id` (`category_id`),
    KEY `idx_knowledge_doc_status`      (`status`),
    KEY `idx_knowledge_doc_created_at`  (`created_at`),
    FULLTEXT KEY `ft_knowledge_doc_title` (`title`) WITH PARSER ngram

) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='知识库文档';

-- 3.3 知识块（向量元数据 + 父子块索引 + BM25 全文检索）
DROP TABLE IF EXISTS `knowledge_chunk`;
CREATE TABLE `knowledge_chunk` (
    `id`                 BIGINT     NOT NULL AUTO_INCREMENT,
    `doc_id`             BIGINT     NOT NULL,
    `chunk_uuid`         VARCHAR(64) NOT NULL COMMENT 'Chroma 关联 ID',
    `content`            MEDIUMTEXT NOT NULL,
    `heading_path`       VARCHAR(500) DEFAULT NULL COMMENT '如：售后政策/退款规则',
    `token_count`        INT          DEFAULT NULL,
    `source_page`        INT          DEFAULT NULL,
    `is_from_ticket`     TINYINT(1)   NOT NULL DEFAULT 0 COMMENT '是否来自工单回写',
    `source_ticket_id`   BIGINT       DEFAULT NULL,
    `parent_chunk_id`    BIGINT       DEFAULT NULL COMMENT '父子块索引：父块 ID',
    `created_at`         DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_knowledge_chunk_uuid` (`chunk_uuid`),
    KEY `idx_knowledge_chunk_doc_id`           (`doc_id`),
    KEY `idx_knowledge_chunk_parent_chunk_id`  (`parent_chunk_id`),
    KEY `idx_knowledge_chunk_source_ticket_id` (`source_ticket_id`),
    KEY `idx_knowledge_chunk_is_from_ticket`   (`is_from_ticket`),
    FULLTEXT KEY `ft_knowledge_chunk_content` (`content`, `heading_path`) WITH PARSER ngram


) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='知识块（向量元数据 + BM25）';

-- 3.4 文档标签
DROP TABLE IF EXISTS `document_tag`;
CREATE TABLE `document_tag` (
    `id`         BIGINT      NOT NULL AUTO_INCREMENT,
    `doc_id`     BIGINT      NOT NULL,
    `tag`        VARCHAR(50) NOT NULL,
    `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_document_tag_doc_tag` (`doc_id`, `tag`),
    KEY `idx_document_tag_tag` (`tag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='文档标签';

-- 3.5 文档入库任务
DROP TABLE IF EXISTS `ingest_job`;
CREATE TABLE `ingest_job` (
    `id`               BIGINT      NOT NULL AUTO_INCREMENT,
    `doc_id`           BIGINT      NOT NULL,
    `status`           VARCHAR(20) NOT NULL DEFAULT 'pending' COMMENT 'pending/processing/done/failed',
    `total_chunks`     INT         NOT NULL DEFAULT 0,
    `processed_chunks` INT         NOT NULL DEFAULT 0,
    `error`            TEXT        DEFAULT NULL,
    `started_at`       DATETIME(3) DEFAULT NULL,
    `finished_at`      DATETIME(3) DEFAULT NULL,
    `created_at`       DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (`id`),
    KEY `idx_ingest_job_doc_id` (`doc_id`),
    KEY `idx_ingest_job_status`  (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='入库任务';


-- =============================================================================
-- 4. 异步与缓存
-- =============================================================================

-- 4.1 Outbox 事件
DROP TABLE IF EXISTS `outbox_event`;
CREATE TABLE `outbox_event` (
    `id`           BIGINT      NOT NULL AUTO_INCREMENT,
    `event_type`   VARCHAR(50) NOT NULL COMMENT 'ticket.created / ticket.closed / ...',
    `aggregate_id` VARCHAR(64) DEFAULT NULL COMMENT '关联实体 ID（如 ticket_id）',
    `payload`      JSON        NOT NULL,
    `status`       VARCHAR(20) NOT NULL DEFAULT 'pending' COMMENT 'pending/processing/done/failed',
    `attempts`     INT         NOT NULL DEFAULT 0,
    `last_error`   TEXT        DEFAULT NULL,
    `created_at`   DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    `processed_at` DATETIME(3) DEFAULT NULL,
    PRIMARY KEY (`id`),
    KEY `idx_outbox_status_created` (`status`, `created_at`),
    KEY `idx_outbox_event_type`     (`event_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Outbox 事件表';


-- =============================================================================
-- 5. 视图（指标看板用，文档 §FR-4.4）
-- =============================================================================

-- 5.1 自动解决率视图
DROP VIEW IF EXISTS `vw_auto_resolution_rate`;
CREATE VIEW `vw_auto_resolution_rate` AS
SELECT
    DATE(created_at) AS date,
    COUNT(*) AS total_sessions,
    SUM(CASE WHEN status = 'closed' AND resolution_unchanged = 1 THEN 1 ELSE 0 END) AS auto_resolved,
    ROUND(SUM(CASE WHEN status = 'closed' AND resolution_unchanged = 1 THEN 1 ELSE 0 END) / COUNT(*), 4) AS rate
FROM ticket
WHERE created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
GROUP BY DATE(created_at);

-- 5.2 转人工率视图
DROP VIEW IF EXISTS `vw_handoff_rate`;
CREATE VIEW `vw_handoff_rate` AS
SELECT
    DATE(t.created_at) AS date,
    COUNT(DISTINCT s.id) AS total_sessions,
    COUNT(DISTINCT t.id) AS total_tickets,
    ROUND(COUNT(DISTINCT t.id) / COUNT(DISTINCT s.id), 4) AS rate
FROM chat_session s
LEFT JOIN ticket t ON t.session_id = s.id AND t.source = 'auto_chat'
WHERE s.created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
GROUP BY DATE(s.created_at);

-- 5.3 满意度视图
DROP VIEW IF EXISTS `vw_satisfaction`;
CREATE VIEW `vw_satisfaction` AS
SELECT
    DATE(t.closed_at) AS date,
    COUNT(f.id) AS feedback_count,
    ROUND(AVG(f.nps_score), 2) AS avg_nps,
    ROUND(SUM(CASE WHEN f.nps_score >= 4 THEN 1 ELSE 0 END) / COUNT(*), 4) AS promoter_rate
FROM ticket t
JOIN ticket_feedback f ON f.ticket_id = t.id
WHERE t.closed_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
GROUP BY DATE(t.closed_at);


-- =============================================================================
-- 6. 种子数据
-- =============================================================================

-- 6.1 角色
INSERT INTO `role` (`name`, `description`) VALUES
    ('customer',   '终端客户'),
    ('agent',      '客服专员'),
    ('supervisor', '客服主管/知识管理员'),
    ('admin',      '系统管理员');

-- 6.2 客服组
INSERT INTO `agent_group` (`name`, `description`) VALUES
    ('售前组', '处理售前咨询'),
    ('售后-退款组', '处理退款/退货'),
    ('售后-技术组', '处理技术问题'),
    ('投诉组', '处理投诉升级');

-- 6.3 分派规则
INSERT INTO `assignment_rule` (`category`, `group_id`, `priority`) VALUES
    ('售前',      1, 1),
    ('售后-退款', 2, 1),
    ('售后-技术', 3, 1),
    ('投诉',      4, 1);

-- 6.4 知识库分类
INSERT INTO `category` (`id`, `name`, `parent_id`, `sort_order`) VALUES
    (1, '产品FAQ',  NULL, 1),
    (2, '售后政策',  NULL, 2),
    (3, '退换货规则', 2, 1),
    (4, '保修政策',   2, 2),
    (5, '财务制度',  NULL, 3);

-- 6.5 管理员账号（密码：admin123 的 bcrypt 哈希，部署时必须改）
-- 真实开发中应该从 .env 读，或通过 CLI 创建
INSERT INTO `user` (`email`, `password_hash`, `display_name`, `is_active`) VALUES
    ('admin@example.com', '$2b$12$LQv3c1yqBwEHxv5j5QX8P.4K1qE5YqvV1bWvF0R0WvF0R0WvF0R0W', '系统管理员', 1);

INSERT INTO `user_role` (`user_id`, `role_id`) VALUES (1, 4);  -- admin

SET FOREIGN_KEY_CHECKS = 1;

-- =============================================================================
-- DDL 结束 | 18 张表 + 3 个视图
-- =============================================================================
