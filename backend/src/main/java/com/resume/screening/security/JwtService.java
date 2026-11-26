package com.resume.screening.security;

import com.resume.screening.config.AppProperties;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.JwtException;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

import javax.crypto.SecretKey;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Date;
import java.util.Optional;

/**
 * JWT 签发与校验。
 *
 * <p>token 里只放三样：用户名（subject）、角色（role）、过期时间。
 * 不塞权限点列表——角色只有两个，要更细的权限时查库比塞进 token 更靠谱，
 * 因为 token 一旦签发就收不回来（除非换密钥让全部失效）。
 *
 * <p>密钥换掉 = 所有已签发的 token 立刻失效，这是出事故时最快的一键踢人手段。
 */
@Slf4j
@Component
public class JwtService {

    private static final String CLAIM_ROLE = "role";
    /** 签发时用户的 token 版本。和库里对不上就说明密码改过（或账号被踢），这张票作废 */
    private static final String CLAIM_VERSION = "ver";
    private static final int MIN_KEY_BYTES = 32;

    private final SecretKey key;
    private final Duration ttl;

    public JwtService(AppProperties props) {
        String secret = props.getAuth().getJwtSecret();
        if (secret == null || secret.getBytes(StandardCharsets.UTF_8).length < MIN_KEY_BYTES) {
            // 与其让 jjwt 在第一次签发时抛个看不懂的 WeakKeyException，不如启动就说清楚
            throw new IllegalStateException(
                    "app.auth.jwt-secret 至少需要 " + MIN_KEY_BYTES + " 个字节（HS256 要求 256 bit），"
                            + "当前长度 " + (secret == null ? 0 : secret.length()));
        }
        this.key = Keys.hmacShaKeyFor(secret.getBytes(StandardCharsets.UTF_8));
        this.ttl = Duration.ofHours(Math.max(1, props.getAuth().getJwtTtlHours()));
    }

    /**
     * @param tokenVersion 当前用户的版本号。改密码时库里 +1，旧 token 的版本就对不上，
     *                     下一次请求会被 {@link JwtAuthFilter} 拒掉
     */
    public String issue(String username, String role, int tokenVersion) {
        Date now = new Date();
        return Jwts.builder()
                .subject(username)
                .claim(CLAIM_ROLE, role)
                .claim(CLAIM_VERSION, tokenVersion)
                .issuedAt(now)
                .expiration(new Date(now.getTime() + ttl.toMillis()))
                .signWith(key)
                .compact();
    }

    /**
     * 解析并校验签名与有效期。
     *
     * <p>任何异常都返回 empty：签名不对、已过期、格式不是三段、算法被改成 none……
     * 这些都是"这个请求不可信"，不需要区分。过滤器拿到 empty 就当匿名请求放过去，
     * 由后面的授权规则决定要不要拦。
     */
    public Optional<Claims> parse(String token) {
        if (token == null || token.isBlank()) {
            return Optional.empty();
        }
        try {
            Claims claims = Jwts.parser()
                    .verifyWith(key)
                    .build()
                    .parseSignedClaims(token)
                    .getPayload();
            // exp 在 JWT 规范里是可选字段。本服务只签发带 exp 的 token，
            // 所以缺 exp 的一律不认——否则等于留了一个"永久有效"的口子。
            if (claims.getExpiration() == null) {
                log.debug("JWT 缺少 exp，拒绝");
                return Optional.empty();
            }
            return Optional.of(claims);
        } catch (JwtException | IllegalArgumentException e) {
            log.debug("JWT 校验失败：{}", e.getMessage());
            return Optional.empty();
        }
    }

    public Duration ttl() {
        return ttl;
    }

    public static String roleOf(Claims claims) {
        Object v = claims.get(CLAIM_ROLE);
        return v == null ? "HR" : v.toString();
    }

    /**
     * 没有 ver 字段的 token 按 0 处理——正好等于新建用户的初始版本，
     * 所以升级前签发的 token 不会在升级瞬间被全部踢掉；用户改过一次密码后自然对不上。
     */
    public static int versionOf(Claims claims) {
        Object v = claims.get(CLAIM_VERSION);
        return v instanceof Number n ? n.intValue() : 0;
    }
}
