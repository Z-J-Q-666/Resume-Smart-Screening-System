package com.resume.screening;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.security.servlet.UserDetailsServiceAutoConfiguration;
import org.springframework.scheduling.annotation.EnableScheduling;

/**
 * 排除 UserDetailsServiceAutoConfiguration：
 * 引了 spring-boot-starter-security 之后，Boot 会自动建一个名为 user 的账号、
 * 在启动日志里打印一串随机密码。本项目的身份来自数据库 + JWT，这个默认账号完全用不到，
 * 留着只会让日志看起来像"有个我不知道的入口"。
 */
@SpringBootApplication(exclude = UserDetailsServiceAutoConfiguration.class)
@MapperScan("com.resume.screening.mapper")
@EnableScheduling
public class ResumeScreeningApplication {

    public static void main(String[] args) {
        SpringApplication.run(ResumeScreeningApplication.class, args);
    }
}
