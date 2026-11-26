-- ============================================================
-- 简历智能筛选与岗位匹配系统 —— 建库建表脚本
-- MySQL 8.0+  字符集 utf8mb4
-- ============================================================

-- 必须显式声明：Docker 官方镜像执行 /docker-entrypoint-initdb.d 下的 .sql 时
-- 不指定客户端字符集，中文种子数据会被按 latin1 解释，写进库就是乱码
-- （实测 display_name 变成 "HR ä¸­å‘˜"）。这一行必须在任何中文 INSERT 之前。
SET NAMES utf8mb4;

CREATE DATABASE IF NOT EXISTS `resume_screening`
  DEFAULT CHARACTER SET utf8mb4
  COLLATE utf8mb4_general_ci;

USE `resume_screening`;

DROP TABLE IF EXISTS `sys_user`;
DROP TABLE IF EXISTS `job_application`;
DROP TABLE IF EXISTS `resume`;
DROP TABLE IF EXISTS `job`;

CREATE TABLE `job` (
  `id`             BIGINT       NOT NULL AUTO_INCREMENT,
  `title`          VARCHAR(100) NOT NULL COMMENT '岗位名称',
  `department`     VARCHAR(100)          DEFAULT NULL,
  `education_req`  VARCHAR(10)  NOT NULL DEFAULT '不限' COMMENT '不限/大专/本科/硕士/博士',
  `exp_years_req`  INT          NOT NULL DEFAULT 0,
  `must_skills`    JSON         NOT NULL COMMENT '必备技能，字符串数组',
  `plus_skills`    JSON                  DEFAULT NULL COMMENT '加分技能',
  `jd_text`        TEXT                  DEFAULT NULL COMMENT 'JD 原文',
  `status`         TINYINT      NOT NULL DEFAULT 1 COMMENT '1 开放 0 关闭',
  `created_at`     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at`     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='岗位';

CREATE TABLE `resume` (
  `id`             BIGINT       NOT NULL AUTO_INCREMENT,
  `candidate_name` VARCHAR(50)           DEFAULT NULL COMMENT '抽取得到，解析前为空',
  `phone`          VARCHAR(20)           DEFAULT NULL,
  `email`          VARCHAR(100)          DEFAULT NULL,
  `file_name`      VARCHAR(255) NOT NULL COMMENT '原始文件名',
  `file_path`      VARCHAR(500) NOT NULL COMMENT '相对 uploads 根的路径',
  `file_hash`      CHAR(64)     NOT NULL COMMENT '文件内容 SHA-256，去重',
  `raw_text`       MEDIUMTEXT            DEFAULT NULL COMMENT 'PDF 文本层原文',
  `parsed_json`    JSON                  DEFAULT NULL COMMENT 'LLM 抽取的结构化 Profile',
  `status`         VARCHAR(20)  NOT NULL DEFAULT 'PENDING'
                   COMMENT 'PENDING/PARSING/EXTRACTED/FAILED',
  `error_msg`      VARCHAR(500)          DEFAULT NULL,
  `cost_ms`        INT                   DEFAULT NULL COMMENT '解析耗时',
  `prompt_version` VARCHAR(16)           DEFAULT NULL COMMENT '抽取所用 prompt 版本，评估对比与缓存失效的依据',
  `created_at`     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at`     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_file_hash` (`file_hash`),
  KEY `idx_status` (`status`),
  KEY `idx_created` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='简历';

CREATE TABLE `job_application` (
  `id`              BIGINT       NOT NULL AUTO_INCREMENT,
  `job_id`          BIGINT       NOT NULL,
  `resume_id`       BIGINT       NOT NULL,
  `rule_score`      DECIMAL(5,2)          DEFAULT NULL COMMENT '0-100 确定性分数',
  `semantic_score`  DECIMAL(5,2)          DEFAULT NULL COMMENT '0-100 LLM 分数',
  `score`           DECIMAL(5,2)          DEFAULT NULL COMMENT '综合分',
  `hit_skills`      JSON                  DEFAULT NULL,
  `miss_skills`     JSON                  DEFAULT NULL,
  `reason`          VARCHAR(500)          DEFAULT NULL COMMENT '推荐理由',
  `status`          VARCHAR(20)  NOT NULL DEFAULT 'WAITING'
                    COMMENT 'WAITING/SCORING/SCORED/FAILED',
  `error_msg`       VARCHAR(500)          DEFAULT NULL,
  `created_at`      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at`      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_job_resume` (`job_id`, `resume_id`),
  KEY `idx_job_score` (`job_id`, `score` DESC)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='投递记录';

-- ------------------------------------------------------------
-- AI 调用流水：每次调 LLM 落一行，用于统计 token / 成本 / 缓存命中率
-- 命中语义分缓存时也落一行（cache_hit=1，tokens=0），否则算不出命中率
-- ------------------------------------------------------------
CREATE TABLE `ai_call_log` (
  `id`                BIGINT      NOT NULL AUTO_INCREMENT,
  `task`              VARCHAR(20) NOT NULL COMMENT 'EXTRACT / MATCH',
  `resume_id`         BIGINT               DEFAULT NULL,
  `application_id`    BIGINT               DEFAULT NULL,
  `job_id`            BIGINT               DEFAULT NULL,
  `model`             VARCHAR(60) NOT NULL COMMENT '如 deepseek-chat',
  `prompt_version`    VARCHAR(16) NOT NULL DEFAULT 'unknown' COMMENT 'prompt 版本，评估对比的锚点',
  `prompt_tokens`     INT         NOT NULL DEFAULT 0,
  `completion_tokens` INT         NOT NULL DEFAULT 0,
  `cost_ms`           INT         NOT NULL DEFAULT 0 COMMENT '本次调用总耗时（含网络与重试）',
  `cache_hit`         TINYINT     NOT NULL DEFAULT 0 COMMENT '1=命中语义分缓存，未真正调用 LLM',
  `success`           TINYINT     NOT NULL DEFAULT 1,
  `error_code`        INT                  DEFAULT NULL COMMENT '失败时的 AI 错误码，2001/2002/2003',
  `created_at`        DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_task_created` (`task`, `created_at`),
  KEY `idx_resume` (`resume_id`),
  KEY `idx_application` (`application_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI 调用流水';

-- ------------------------------------------------------------
-- 录用决策：语义分校准的锚点。没有"什么算好"，模型只能凭感觉打分
-- ------------------------------------------------------------
CREATE TABLE `hiring_decision` (
  `id`             BIGINT      NOT NULL AUTO_INCREMENT,
  `application_id` BIGINT      NOT NULL,
  `job_id`         BIGINT      NOT NULL COMMENT '冗余，检索时免 join',
  `resume_id`      BIGINT      NOT NULL COMMENT '冗余，检索时免 join',
  `outcome`        VARCHAR(16) NOT NULL COMMENT 'HIRED / REJECTED',
  `note`           VARCHAR(500) DEFAULT NULL,
  `decided_by`     VARCHAR(50)  DEFAULT NULL,
  `decided_at`     DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_application` (`application_id`),
  KEY `idx_job_outcome` (`job_id`, `outcome`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='录用决策，语义分校准的锚点';

-- ------------------------------------------------------------
-- 简历向量：只存 profile 的向量，不存原文。
-- 校准要的是"这个人像不像被录取过的那批人"，不是"文字像不像"
-- ------------------------------------------------------------
CREATE TABLE `resume_embedding` (
  `id`          BIGINT      NOT NULL AUTO_INCREMENT,
  `resume_id`   BIGINT      NOT NULL,
  `model`       VARCHAR(60) NOT NULL COMMENT '嵌入模型名，换模型要重新算',
  `dim`         INT         NOT NULL,
  `vector`      JSON        NOT NULL COMMENT 'float 数组',
  `source_hash` CHAR(64)    NOT NULL COMMENT 'profile JSON 的 sha256：profile 重抽过才需要重算',
  `created_at`  DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_resume_model` (`resume_id`, `model`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='简历 profile 向量，用于检索相似的历史录用者';

-- ------------------------------------------------------------
-- 后台用户：JWT 认证的身份来源。只做认证与角色，不做数据分租
-- 密码用 BCrypt，任何地方都不存明文
-- ------------------------------------------------------------
CREATE TABLE `sys_user` (
  `id`            BIGINT       NOT NULL AUTO_INCREMENT,
  `username`      VARCHAR(50)  NOT NULL COMMENT '登录名',
  `password_hash` CHAR(60)     NOT NULL COMMENT 'BCrypt，$2a$/$2b$ 前缀均可',
  `display_name`  VARCHAR(50)           DEFAULT NULL COMMENT '显示名',
  `role`          VARCHAR(16)  NOT NULL DEFAULT 'HR' COMMENT 'ADMIN / HR',
  `status`        TINYINT      NOT NULL DEFAULT 1 COMMENT '1 启用 0 禁用',
  `token_version` INT          NOT NULL DEFAULT 0 COMMENT 'token 版本，改密码时 +1 使旧 token 全部失效',
  `last_login_at` DATETIME              DEFAULT NULL,
  `created_at`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='后台用户';

-- 种子账号（演示用，上线前必须改密码）
--   admin / admin123    ADMIN
--   hr    / hr123456    HR
INSERT INTO `sys_user` (`username`, `password_hash`, `display_name`, `role`)
VALUES
  ('admin', '$2b$10$0tf2w3oHYrViklR/vhYRBeTf4N2urLMDw8pkhOzerXo2nkKwbpHYu', '系统管理员', 'ADMIN'),
  ('hr',    '$2b$10$0RpivT7dG8ZEXW2UdP1JMeudCjcn1rt09GFPC5FV1Cim7VHfBjYkO', 'HR 专员', 'HR');
