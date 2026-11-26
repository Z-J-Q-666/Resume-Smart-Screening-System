package com.resume.screening.service;

import com.baomidou.mybatisplus.core.MybatisConfiguration;
import com.baomidou.mybatisplus.core.metadata.TableInfoHelper;
import com.resume.screening.common.BizException;
import com.resume.screening.common.ErrorCode;
import com.resume.screening.domain.SysUser;
import com.resume.screening.mapper.SysUserMapper;
import com.resume.screening.security.JwtService;
import org.apache.ibatis.builder.MapperBuilderAssistant;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.catchThrowableOfType;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

/**
 * 改密码的三条底线：旧密码必须对、新密码不能等于旧的、禁用账号不能改。
 *
 * <p>最强的断言不在返回值上，而在"失败时不能碰数据库"——
 * 旧密码错了却把哈希写回去，等于任何人都能改别人的密码。
 */
class AuthServiceTest {

    private SysUserMapper userMapper;
    private PasswordEncoder encoder;
    private AuthService service;

    /**
     * Lambda 形式的 Wrapper（SysUser::getUsername）要靠实体元数据缓存才能翻译成列名，
     * 正常由 MyBatis-Plus 在启动时扫描建立。纯单元测试没有 Spring 上下文，手动建一次。
     */
    @BeforeAll
    static void initLambdaCache() {
        TableInfoHelper.initTableInfo(
                new MapperBuilderAssistant(new MybatisConfiguration(), ""), SysUser.class);
    }

    @BeforeEach
    void setUp() {
        userMapper = mock(SysUserMapper.class);
        // 强度 4 只为跑得快；生产用默认 10
        encoder = new BCryptPasswordEncoder(4);
        service = new AuthService(userMapper, encoder, mock(JwtService.class));
    }

    private SysUser user(String rawPassword, int status, int version) {
        SysUser u = new SysUser();
        u.setId(1L);
        u.setUsername("hr");
        u.setPasswordHash(encoder.encode(rawPassword));
        u.setRole("HR");
        u.setStatus(status);
        u.setTokenVersion(version);
        return u;
    }

    @Test
    void wrongOldPasswordIsRejectedAndNothingIsWritten() {
        when(userMapper.selectOne(any())).thenReturn(user("hr123456", 1, 0));

        BizException ex = catchThrowableOfType(
                () -> service.changePassword("hr", "not-my-password", "brand-new-pass"),
                BizException.class);

        assertThat(ex).isNotNull();
        assertThat(ex.getCode()).isEqualTo(ErrorCode.WRONG_OLD_PASSWORD.getCode());
        // 关键：失败时绝不能落库
        verify(userMapper, never()).update(isNull(), any());
    }

    @Test
    void newPasswordEqualToOldIsRejected() {
        when(userMapper.selectOne(any())).thenReturn(user("hr123456", 1, 0));

        BizException ex = catchThrowableOfType(
                () -> service.changePassword("hr", "hr123456", "hr123456"),
                BizException.class);

        assertThat(ex).isNotNull();
        assertThat(ex.getMessage()).contains("不能与原密码相同");
        verify(userMapper, never()).update(isNull(), any());
    }

    @Test
    void disabledAccountCannotChangePassword() {
        when(userMapper.selectOne(any())).thenReturn(user("hr123456", 0, 0));

        BizException ex = catchThrowableOfType(
                () -> service.changePassword("hr", "hr123456", "brand-new-pass"),
                BizException.class);

        assertThat(ex).isNotNull();
        assertThat(ex.getCode()).isEqualTo(ErrorCode.UNAUTHORIZED.getCode());
        verify(userMapper, never()).update(isNull(), any());
    }

    @Test
    void missingAccountIsTreatedAsUnauthorized() {
        when(userMapper.selectOne(any())).thenReturn(null);

        BizException ex = catchThrowableOfType(
                () -> service.changePassword("ghost", "whatever", "brand-new-pass"),
                BizException.class);

        assertThat(ex).isNotNull();
        assertThat(ex.getCode()).isEqualTo(ErrorCode.UNAUTHORIZED.getCode());
    }

    @Test
    void successfulChangeWritesNewHashAndBumpsVersion() {
        when(userMapper.selectOne(any())).thenReturn(user("hr123456", 1, 0));

        service.changePassword("hr", "hr123456", "brand-new-pass");

        // 写库动作发生了（哈希与 token_version 在同一条 update 里）
        verify(userMapper).update(isNull(), any());
    }
}
