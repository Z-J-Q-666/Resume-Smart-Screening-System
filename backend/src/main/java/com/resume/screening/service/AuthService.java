package com.resume.screening.service;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.resume.screening.common.BizException;
import com.resume.screening.common.ErrorCode;
import com.resume.screening.domain.SysUser;
import com.resume.screening.dto.AuthDtos;
import com.resume.screening.mapper.SysUserMapper;
import com.resume.screening.security.JwtService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;

@Slf4j
@Service
@RequiredArgsConstructor
public class AuthService {

    /**
     * 用户不存在时拿它空跑一次 BCrypt。
     *
     * <p>BCrypt 校验要几十毫秒，"用户不存在直接返回"和"密码错误"的响应时间会差一个量级，
     * 攻击者据此就能枚举出哪些账号真实存在。用一个固定的合法哈希空跑，两条路径耗时接近。
     */
    private static final String DUMMY_HASH =
            "$2b$10$0RpivT7dG8ZEXW2UdP1JMeudCjcn1rt09GFPC5FV1Cim7VHfBjYkO";

    private final SysUserMapper userMapper;
    private final PasswordEncoder passwordEncoder;
    private final JwtService jwtService;

    public AuthDtos.LoginResponse login(String username, String password) {
        SysUser user = userMapper.selectOne(
                Wrappers.<SysUser>lambdaQuery().eq(SysUser::getUsername, username));

        // 用户不存在与密码错误返回同一句：不告诉对方"这个账号是存在的"。
        // 两条路径都真的跑一次 BCrypt，耗时也接近。
        boolean passwordOk = passwordEncoder.matches(
                password, user == null ? DUMMY_HASH : user.getPasswordHash());
        if (user == null || !passwordOk) {
            throw new BizException(ErrorCode.BAD_CREDENTIALS);
        }

        if (user.getStatus() == null || user.getStatus() != 1) {
            throw new BizException(ErrorCode.FORBIDDEN, "账号已禁用，请联系管理员");
        }

        int version = user.getTokenVersion() == null ? 0 : user.getTokenVersion();
        String token = jwtService.issue(user.getUsername(), user.getRole(), version);

        // 记录登录时间。失败不影响登录本身——这是审计信息，不是业务前置条件
        try {
            userMapper.update(null, Wrappers.<SysUser>lambdaUpdate()
                    .eq(SysUser::getId, user.getId())
                    .set(SysUser::getLastLoginAt, LocalDateTime.now()));
        } catch (Exception e) {
            log.warn("更新登录时间失败 username={} err={}", username, e.getMessage());
        }

        log.info("登录成功 username={} role={}", user.getUsername(), user.getRole());
        return new AuthDtos.LoginResponse(
                token,
                "Bearer",
                jwtService.ttl().toSeconds(),
                new AuthDtos.UserView(user.getUsername(), user.getDisplayName(), user.getRole()));
    }

    /**
     * 修改密码。
     *
     * <p>改完把 token_version +1 —— 包括当前这个 token 在内的所有已签发凭证立即作废。
     * 这是必须的：密码泄露的场景下，改密码的目的就是"把别人踢下线"，
     * 如果旧 token 还能用 8 小时，这次修改等于没做。
     */
    @Transactional
    public void changePassword(String username, String oldPassword, String newPassword) {
        SysUser user = userMapper.selectOne(
                Wrappers.<SysUser>lambdaQuery().eq(SysUser::getUsername, username));
        if (user == null || user.getStatus() == null || user.getStatus() != 1) {
            throw new BizException(ErrorCode.UNAUTHORIZED);
        }
        if (!passwordEncoder.matches(oldPassword, user.getPasswordHash())) {
            throw new BizException(ErrorCode.WRONG_OLD_PASSWORD);
        }
        if (passwordEncoder.matches(newPassword, user.getPasswordHash())) {
            throw new BizException(ErrorCode.BAD_REQUEST, "新密码不能与原密码相同");
        }

        userMapper.update(null, Wrappers.<SysUser>lambdaUpdate()
                .eq(SysUser::getId, user.getId())
                .set(SysUser::getPasswordHash, passwordEncoder.encode(newPassword))
                .setSql("token_version = token_version + 1"));

        log.info("修改密码成功 username={}（已签发 token 全部作废）", username);
    }

    public AuthDtos.UserView me(String username) {
        SysUser user = userMapper.selectOne(
                Wrappers.<SysUser>lambdaQuery().eq(SysUser::getUsername, username));
        if (user == null || user.getStatus() == null || user.getStatus() != 1) {
            // token 还没过期但账号已被删/禁用：按未认证处理，让前端回登录页
            throw new BizException(ErrorCode.UNAUTHORIZED);
        }
        return new AuthDtos.UserView(user.getUsername(), user.getDisplayName(), user.getRole());
    }
}
