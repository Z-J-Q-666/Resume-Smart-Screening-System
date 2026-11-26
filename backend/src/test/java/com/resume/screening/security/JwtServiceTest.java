package com.resume.screening.security;

import com.resume.screening.config.AppProperties;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.Date;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/**
 * JWT 的底线只有一条：不是服务端签发的 token，一律不认。
 *
 * <p>这里逐一验证四种"不认"：换密钥签的、内容被改的、过期的、格式乱写的。
 * 任何一条漏掉，鉴权就等于没有。
 */
class JwtServiceTest {

    private static final String SECRET = "unit-test-secret-key-at-least-32-bytes-long!!";
    private static final String OTHER_SECRET = "another-secret-key-also-32-bytes-long!!!!!";

    private static JwtService service(String secret, int ttlHours) {
        AppProperties props = new AppProperties();
        props.getAuth().setJwtSecret(secret);
        props.getAuth().setJwtTtlHours(ttlHours);
        return new JwtService(props);
    }

    private static String sign(String secret, String username, String role,
                               long issuedAgoMillis, long expiresInMillis) {
        Date now = new Date();
        return Jwts.builder()
                .subject(username)
                .claim("role", role)
                .issuedAt(new Date(now.getTime() - issuedAgoMillis))
                .expiration(new Date(now.getTime() + expiresInMillis))
                .signWith(Keys.hmacShaKeyFor(secret.getBytes(StandardCharsets.UTF_8)))
                .compact();
    }

    @Test
    void issuedTokenCarriesUsernameAndRole() {
        JwtService jwt = service(SECRET, 8);

        Optional<Claims> claims = jwt.parse(jwt.issue("hr", "HR", 0));

        assertThat(claims).isPresent();
        assertThat(claims.get().getSubject()).isEqualTo("hr");
        assertThat(JwtService.roleOf(claims.get())).isEqualTo("HR");
    }

    @Test
    void adminRoleSurvivesRoundTrip() {
        JwtService jwt = service(SECRET, 8);

        Claims claims = jwt.parse(jwt.issue("admin", "ADMIN", 0)).orElseThrow();

        assertThat(JwtService.roleOf(claims)).isEqualTo("ADMIN");
    }

    @Test
    void tokenVersionSurvivesRoundTrip() {
        JwtService jwt = service(SECRET, 8);

        Claims claims = jwt.parse(jwt.issue("hr", "HR", 3)).orElseThrow();

        assertThat(JwtService.versionOf(claims)).isEqualTo(3);
    }

    @Test
    void tokenWithoutVersionDefaultsToZero() {
        // 升级前签发的 token 没有 ver 字段，按 0 处理——正好等于新建用户的初始版本，
        // 不会在升级瞬间把所有人踢掉；用户改过一次密码后自然对不上
        String legacy = sign(SECRET, "hr", "HR", 1_000, 3_600_000);

        Claims claims = service(SECRET, 8).parse(legacy).orElseThrow();

        assertThat(JwtService.versionOf(claims)).isZero();
    }

    @Test
    void tokenSignedWithAnotherKeyIsRejected() {
        // 换密钥 = 一键让所有已签发 token 失效，这是应急踢人的手段
        String token = service(SECRET, 8).issue("hr", "HR", 0);

        assertThat(service(OTHER_SECRET, 8).parse(token)).isEmpty();
    }

    @Test
    void tamperedPayloadIsRejected() {
        JwtService jwt = service(SECRET, 8);
        String token = jwt.issue("hr", "HR", 0);
        // 动最后一个字符，签名必然对不上
        char last = token.charAt(token.length() - 1);
        String tampered = token.substring(0, token.length() - 1) + (last == 'A' ? 'B' : 'A');

        assertThat(jwt.parse(tampered)).isEmpty();
    }

    @Test
    void expiredTokenIsRejected() {
        // 一小时前就过期了。JwtService 自己签不出过期 token（ttl 最小 1 小时），
        // 所以这里用同一把密钥手工造一个，验证解析端确实看 exp
        String expired = sign(SECRET, "hr", "HR", 7_200_000, -3_600_000);

        assertThat(service(SECRET, 8).parse(expired)).isEmpty();
    }

    @Test
    void tokenWithoutExpiryIsRejected() {
        // exp 在 JWT 规范里是可选字段，jjwt 默认不会拒绝"没有 exp"的 token。
        // 本服务自己只签发带 exp 的，所以缺 exp 的一律不认，堵住"永久有效"的口子。
        String noExp = Jwts.builder()
                .subject("hr")
                .claim("role", "HR")
                .signWith(Keys.hmacShaKeyFor(SECRET.getBytes(StandardCharsets.UTF_8)))
                .compact();

        assertThat(service(SECRET, 8).parse(noExp)).isEmpty();
    }

    @Test
    void garbageIsRejected() {
        JwtService jwt = service(SECRET, 8);

        assertThat(jwt.parse("not-a-token")).isEmpty();
        assertThat(jwt.parse("a.b.c")).isEmpty();
        assertThat(jwt.parse("")).isEmpty();
        assertThat(jwt.parse(null)).isEmpty();
    }

    @Test
    void shortSecretFailsFastAtStartup() {
        assertThatThrownBy(() -> service("too-short", 8))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("32");
    }

    @Test
    void ttlFallsBackToOneHourWhenMisconfigured() {
        assertThat(service(SECRET, 0).ttl().toHours()).isEqualTo(1);
        assertThat(service(SECRET, -5).ttl().toHours()).isEqualTo(1);
        assertThat(service(SECRET, 8).ttl().toHours()).isEqualTo(8);
    }
}
