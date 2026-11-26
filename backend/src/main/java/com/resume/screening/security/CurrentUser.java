package com.resume.screening.security;

import com.resume.screening.common.BizException;
import com.resume.screening.common.ErrorCode;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

/**
 * 取当前登录用户。
 *
 * <p>所有需要"谁在操作"的地方都走这里，不要再从请求头读 X-User-Id——
 * 请求头是客户端说了算，JWT 是服务端签发的。之前用 X-User-Id 的写法等于
 * 谁都能自称 hr，限流也能靠改头绕过。
 */
public final class CurrentUser {

    private static final String ANONYMOUS = "anonymousUser";

    private CurrentUser() {
    }

    public static String username() {
        Authentication auth = SecurityContextHolder.getContext().getAuthentication();
        if (auth == null || !auth.isAuthenticated() || auth.getPrincipal() == null) {
            throw new BizException(ErrorCode.UNAUTHORIZED);
        }
        Object principal = auth.getPrincipal();
        if (principal instanceof String name && !ANONYMOUS.equals(name)) {
            return name;
        }
        throw new BizException(ErrorCode.UNAUTHORIZED);
    }

    public static String role() {
        Authentication auth = SecurityContextHolder.getContext().getAuthentication();
        if (auth == null || !auth.isAuthenticated()) {
            throw new BizException(ErrorCode.UNAUTHORIZED);
        }
        return auth.getAuthorities().stream()
                .findFirst()
                .map(a -> a.getAuthority().replaceFirst("^ROLE_", ""))
                .orElse("HR");
    }
}
