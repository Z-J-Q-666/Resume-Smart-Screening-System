package com.resume.screening.security;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.resume.screening.domain.SysUser;
import com.resume.screening.mapper.SysUserMapper;
import io.jsonwebtoken.Claims;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.lang.NonNull;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.util.List;

/**
 * 从 {@code Authorization: Bearer <token>} 还原身份。
 *
 * <p>特意不加 @Component：Spring Boot 会把容器里的 Filter Bean 自动注册到 Servlet 链，
 * 那样这个过滤器会跑两遍（Servlet 一遍 + Security 链一遍）。由 SecurityConfig 手工 new，
 * 只挂在 Security 链上，顺序可控。
 *
 * <p>解析失败不在这里返回 401，而是当作匿名放过去。原因是公开接口
 * （求职者投递页）也可能带着一个过期 token——用户之前在同一个浏览器登录过 HR 后台。
 * 匿名放行后，授权规则只拦需要身份的那部分，公开接口照常可用。
 *
 * <p><b>每次带 token 的请求会查一次库</b>（唯一索引，微秒级）。这是刻意换来的：
 * JWT 本身无法撤回，不查库的话改密码、禁用账号都要等 token 自然过期（最长 8 小时）。
 * 以这个小系统的量级，一次索引查询远比"改完密码旧票还能用"划算。
 */
@Slf4j
@RequiredArgsConstructor
public class JwtAuthFilter extends OncePerRequestFilter {

    private static final String PREFIX = "Bearer ";

    private final JwtService jwtService;
    private final SysUserMapper userMapper;

    @Override
    protected void doFilterInternal(@NonNull HttpServletRequest request,
                                    @NonNull HttpServletResponse response,
                                    @NonNull FilterChain chain) throws ServletException, IOException {
        String header = request.getHeader("Authorization");
        if (header != null && header.startsWith(PREFIX)) {
            String token = header.substring(PREFIX.length()).trim();
            jwtService.parse(token).ifPresent(this::authenticate);
        }
        chain.doFilter(request, response);
    }

    private void authenticate(Claims claims) {
        String username = claims.getSubject();
        if (username == null || username.isBlank()) {
            return;
        }

        SysUser user;
        try {
            user = userMapper.selectOne(Wrappers.<SysUser>lambdaQuery()
                    .select(SysUser::getId, SysUser::getUsername, SysUser::getRole,
                            SysUser::getStatus, SysUser::getTokenVersion)
                    .eq(SysUser::getUsername, username));
        } catch (Exception e) {
            // 查库失败按未认证处理（fail-closed）：宁可让人重新登录一次，
            // 也不能在数据库异常时放行一个无法验证的 token
            log.warn("鉴权查库失败，按未认证处理 username={} err={}", username, e.getMessage());
            return;
        }

        if (user == null || user.getStatus() == null || user.getStatus() != 1) {
            log.debug("账号不存在或已禁用，token 作废 username={}", username);
            return;
        }
        if (user.getTokenVersion() == null
                || user.getTokenVersion().intValue() != JwtService.versionOf(claims)) {
            log.debug("token 版本不匹配（密码已修改），token 作废 username={}", username);
            return;
        }

        // 角色以库里的为准：管理员改了某人的角色，不该等旧 token 过期才生效
        String role = user.getRole() == null ? "HR" : user.getRole();
        var auth = new UsernamePasswordAuthenticationToken(
                username, null, List.of(new SimpleGrantedAuthority("ROLE_" + role)));
        SecurityContextHolder.getContext().setAuthentication(auth);
    }
}
