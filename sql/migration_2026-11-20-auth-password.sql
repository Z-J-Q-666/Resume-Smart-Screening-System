-- ============================================================
-- 修改密码：token 版本号
-- 日期：2026-11-20
-- 只跑一次（MySQL 8 的 ADD COLUMN 没有 IF NOT EXISTS）
-- ============================================================

USE `resume_screening`;

-- 改密码时 +1，已签发的 token 全部失效。
-- 没有这个字段的话，改完密码旧 token 还能一直用到过期（最长 8 小时）——
-- 密码泄露后改密码等于没改。
ALTER TABLE `sys_user`
  ADD COLUMN `token_version` INT NOT NULL DEFAULT 0
    COMMENT 'token 版本，改密码时 +1 使旧 token 全部失效'
    AFTER `status`;
