package com.resume.screening.security;

import com.resume.screening.common.ApiResponse;
import com.resume.screening.common.ErrorCode;
import com.resume.screening.common.Json;
import com.resume.screening.mapper.SysUserMapper;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.web.cors.CorsConfigurationSource;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

/**
 * 安全配置：无状态 JWT 认证。
 *
 * <p>放行名单只有三类，其余 /api/** 一律要身份：
 * <ul>
 *   <li>{@code /api/auth/login} —— 没有它谁也进不来</li>
 *   <li>{@code /api/public/**} —— 求职者投递页，本来就不该登录</li>
 *   <li>{@code /error} —— Spring 的错误转发，拦了会把 404 改写成 401</li>
 * </ul>
 *
 * <p>角色只有两个，都归在 /api/** 下。将来要区分"只有 ADMIN 能删岗位"，
 * 在对应 Controller 方法上加 @PreAuthorize("hasRole('ADMIN')") 即可，不用改这里。
 */
@Configuration
@RequiredArgsConstructor
public class SecurityConfig {

    private final JwtService jwtService;
    private final Json json;
    private final CorsConfigurationSource corsConfigurationSource;
    private final SysUserMapper userMapper;

    @Bean
    public PasswordEncoder passwordEncoder() {
        // strength 10（默认）：单次校验约几十毫秒，够挡离线爆破，又不拖慢登录
        return new BCryptPasswordEncoder();
    }

    @Bean
    public SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
                // 身份只走 Authorization 头，不靠 Cookie，CSRF 攻击面不存在
                .csrf(AbstractHttpConfigurer::disable)
                .cors(c -> c.configurationSource(corsConfigurationSource))
                .formLogin(AbstractHttpConfigurer::disable)
                .httpBasic(AbstractHttpConfigurer::disable)
                .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(auth -> auth
                        // CORS 预检不带 token，必须放行
                        .requestMatchers(HttpMethod.OPTIONS, "/**").permitAll()
                        .requestMatchers("/api/auth/login").permitAll()
                        .requestMatchers("/api/public/**").permitAll()
                        .requestMatchers("/error").permitAll()
                        // 后台业务接口：HR 与 ADMIN 都可用
                        .requestMatchers("/api/**").hasAnyRole("HR", "ADMIN")
                        // 兜底：非 /api 的路径也要求登录（本项目后端不提供静态资源）
                        .anyRequest().authenticated())
                .exceptionHandling(e -> e
                        .authenticationEntryPoint((req, res, ex) -> writeError(res, ErrorCode.UNAUTHORIZED))
                        .accessDeniedHandler((req, res, ex) -> writeError(res, ErrorCode.FORBIDDEN)))
                .addFilterBefore(new JwtAuthFilter(jwtService, userMapper),
                        UsernamePasswordAuthenticationFilter.class);
        return http.build();
    }

    /**
     * Security 链上的异常不走 @RestControllerAdvice（那是 DispatcherServlet 层的），
     * 必须自己写响应。否则前端拿到的是 Spring 默认 HTML 错误页，body.code 解析不出来。
     */
    private void writeError(HttpServletResponse response, ErrorCode code) throws IOException {
        response.setStatus(code.getHttpStatus());
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.getWriter().write(json.write(ApiResponse.error(code.getCode(), code.getDefaultMessage())));
    }
}
