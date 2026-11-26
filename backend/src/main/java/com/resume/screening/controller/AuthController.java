package com.resume.screening.controller;

import com.resume.screening.common.ApiResponse;
import com.resume.screening.dto.AuthDtos;
import com.resume.screening.security.CurrentUser;
import com.resume.screening.service.AuthService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * 登录入口。只有 /login 是匿名可达的，/me 要带 token。
 */
@RestController
@RequestMapping("/api/auth")
@RequiredArgsConstructor
public class AuthController {

    private final AuthService authService;

    @PostMapping("/login")
    public ApiResponse<AuthDtos.LoginResponse> login(@Valid @RequestBody AuthDtos.LoginRequest req) {
        return ApiResponse.ok(authService.login(req.username().trim(), req.password()));
    }

    /**
     * 前端刷新页面后用它校验本地 token 还有效，顺便拿到显示名和角色。
     * token 里虽然有角色，但账号可能已被禁用——这里查库才能反映最新状态。
     */
    @GetMapping("/me")
    public ApiResponse<AuthDtos.UserView> me() {
        return ApiResponse.ok(authService.me(CurrentUser.username()));
    }

    /**
     * 修改当前登录用户的密码。
     *
     * <p>成功后该用户所有已签发的 token 立即失效（含发起这次请求的 token），
     * 前端必须清掉本地登录态重新登录。响应体不带新 token，就是这个原因。
     */
    @PutMapping("/password")
    public ApiResponse<Void> changePassword(@Valid @RequestBody AuthDtos.ChangePasswordRequest req) {
        authService.changePassword(CurrentUser.username(), req.oldPassword(), req.newPassword());
        return ApiResponse.ok();
    }
}
