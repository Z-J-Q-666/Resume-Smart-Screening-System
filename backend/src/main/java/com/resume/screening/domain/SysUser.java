package com.resume.screening.domain;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

/**
 * 后台用户。
 *
 * <p>只做认证与角色，不做数据分租——全公司的岗位和候选人本来就是共享的，
 * 硬造一个 tenant_id 反而让查询复杂一倍。
 */
@Data
@TableName("sys_user")
public class SysUser {

    @TableId(type = IdType.AUTO)
    private Long id;

    private String username;

    /** BCrypt 哈希。这个字段永远不出现在任何响应体里，DTO 也不带它 */
    private String passwordHash;

    private String displayName;

    /** ADMIN / HR */
    private String role;

    /** 1 启用 0 禁用 */
    private Integer status;

    /**
     * token 版本。改密码时 +1，所有已签发 token 立即作废。
     *
     * <p>JWT 是无状态的，签发后服务端管不着，所以用"签发时的版本 vs 库里的版本"
     * 来判断这张票还有没有效——代价是每个带 token 的请求多一次主键查询。
     */
    private Integer tokenVersion;

    private LocalDateTime lastLoginAt;
    private LocalDateTime createdAt;
    private LocalDateTime updatedAt;
}
