package com.resume.screening.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

/**
 * 登录相关的跨端契约。
 *
 * <p>UserView 故意不含 passwordHash —— DTO 就没有这个字段，
 * 以后谁想"顺手把实体返回去"也漏不出来。
 */
public final class AuthDtos {

    private AuthDtos() {
    }

    public record LoginRequest(
            @NotBlank(message = "用户名不能为空") String username,
            // BCrypt 只取前 72 字节，超长密码直接拒掉，避免"看起来能登其实被截断"
            @NotBlank(message = "密码不能为空")
            @Size(max = 72, message = "密码过长") String password) {
    }

    public record UserView(String username, String displayName, String role) {
    }

    /**
     * 改密码。新密码下限 8 位——这是唯一的强度要求，
     * 不想在演示项目里堆"必须含大小写+符号"的规则，那种规则通常只会逼出 Abc123!@# 这种弱密码。
     */
    public record ChangePasswordRequest(
            @NotBlank(message = "原密码不能为空") String oldPassword,
            @NotBlank(message = "新密码不能为空")
            @Size(min = 8, max = 72, message = "新密码长度需在 8-72 位之间") String newPassword) {
    }

    /** expiresIn 单位秒，前端据此决定什么时候提示重新登录 */
    public record LoginResponse(String token, String tokenType, long expiresIn, UserView user) {
    }
}
