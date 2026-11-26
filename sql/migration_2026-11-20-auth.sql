-- ============================================================
-- 鉴权：后台用户表
-- 日期：2026-11-20
-- 适用：已有库增量升级；全新环境请直接跑 schema.sql（已包含本表）
-- ============================================================

USE `resume_screening`;

CREATE TABLE IF NOT EXISTS `sys_user` (
  `id`            BIGINT       NOT NULL AUTO_INCREMENT,
  `username`      VARCHAR(50)  NOT NULL COMMENT '登录名',
  `password_hash` CHAR(60)     NOT NULL COMMENT 'BCrypt，$2a$/$2b$ 前缀均可',
  `display_name`  VARCHAR(50)           DEFAULT NULL COMMENT '显示名',
  `role`          VARCHAR(16)  NOT NULL DEFAULT 'HR' COMMENT 'ADMIN / HR',
  `status`        TINYINT      NOT NULL DEFAULT 1 COMMENT '1 启用 0 禁用',
  `last_login_at` DATETIME              DEFAULT NULL,
  `created_at`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='后台用户';

-- ------------------------------------------------------------
-- 种子账号（演示用，上线前必须改密码）
--   admin / admin123    ADMIN
--   hr    / hr123456    HR
-- 幂等：重复执行不会覆盖已改过的密码
-- ------------------------------------------------------------
INSERT INTO `sys_user` (`username`, `password_hash`, `display_name`, `role`)
VALUES
  ('admin', '$2b$10$0tf2w3oHYrViklR/vhYRBeTf4N2urLMDw8pkhOzerXo2nkKwbpHYu', '系统管理员', 'ADMIN'),
  ('hr',    '$2b$10$0RpivT7dG8ZEXW2UdP1JMeudCjcn1rt09GFPC5FV1Cim7VHfBjYkO', 'HR 专员', 'HR')
ON DUPLICATE KEY UPDATE `updated_at` = `updated_at`;
