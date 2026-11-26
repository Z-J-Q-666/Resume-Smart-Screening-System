package com.resume.screening.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

import java.util.List;

@Configuration
public class WebConfig {

    /**
     * CORS 只配这一份，Spring Security 与 MVC 共用。
     *
     * <p>之前是 addCorsMappings（只作用于 MVC）。加了 Security 之后，
     * 预检请求在进入 MVC 之前就被 Security 链拦掉了——看着 MVC 配好了、实际浏览器还是报跨域。
     * 改成暴露 CorsConfigurationSource，Security 的 cors() 直接取这个 Bean。
     */
    @Bean
    public CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cfg = new CorsConfiguration();
        // 只给本地前端开发端口放行；生产由 nginx 同源反代，不需要跨域
        cfg.setAllowedOriginPatterns(List.of("http://localhost:*", "http://127.0.0.1:*"));
        cfg.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE", "OPTIONS"));
        cfg.setAllowedHeaders(List.of("*"));
        cfg.setExposedHeaders(List.of("Authorization"));
        cfg.setMaxAge(3600L);
        UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cfg);
        return source;
    }
}
