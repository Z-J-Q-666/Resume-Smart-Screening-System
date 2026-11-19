package com.resume.screening.cache;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.resume.screening.common.Json;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ValueOperations;

import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

/**
 * 短期记忆的降级路径。
 *
 * <p>重点不是"Redis 正常时能用"——那是最容易写的用例。
 * 重点是"Redis 挂了还记不记得住"，因为线上真出问题就是这一种。
 */
class ConversationStoreTest {

    private StringRedisTemplate redis;
    private Json json;
    private ConversationStore store;

    @BeforeEach
    void setUp() {
        redis = mock(StringRedisTemplate.class);
        json = new Json(new ObjectMapper());
        store = new ConversationStore(redis, json);
    }

    @Test
    @DisplayName("Redis 不可用时，进程内兜底仍能记住上下文")
    void memoryFallback() {
        when(redis.opsForValue()).thenThrow(new RuntimeException("redis down"));

        store.append("c1", "第一个问题", "第一个答案");

        List<Map<String, String>> history = store.load("c1");
        assertThat(history).hasSize(2);
        assertThat(history.get(0))
                .containsEntry("role", "user")
                .containsEntry("content", "第一个问题");
        assertThat(history.get(1)).containsEntry("role", "assistant");
    }

    @Test
    @DisplayName("会话 ID 为空时不记录、不抛异常，也不会污染内存")
    void blankConversationId() {
        assertThat(store.load(null)).isEmpty();
        assertThat(store.load("   ")).isEmpty();

        store.append(null, "q", "a");
        store.append("", "q", "a");
        // 没有可断言的状态，只要没抛异常即可
    }

    @Test
    @DisplayName("超过 3 轮只保留最近 3 轮，最旧的被裁掉")
    void trimsOldTurns() {
        when(redis.opsForValue()).thenThrow(new RuntimeException("redis down"));

        for (int i = 1; i <= 5; i++) {
            store.append("c2", "q" + i, "a" + i);
        }

        List<Map<String, String>> history = store.load("c2");
        assertThat(history).hasSize(6);  // 3 轮 × 2 条
        assertThat(history.get(0)).containsEntry("content", "q3");
        assertThat(history.get(5)).containsEntry("content", "a5");
    }

    @Test
    @DisplayName("Redis 正常时写入能被另一个实例读回——多实例共享靠的就是这层")
    void redisRoundTrip() {
        ValueOperations<String, String> ops = mock(ValueOperations.class);
        when(redis.opsForValue()).thenReturn(ops);

        AtomicReference<String> saved = new AtomicReference<>();
        when(ops.get(anyString())).thenAnswer(inv -> saved.get());
        doAnswer(inv -> {
            saved.set(inv.getArgument(1));
            return null;
        }).when(ops).set(anyString(), anyString(), any(Duration.class));

        store.append("c3", "问题", "答案");

        // 换一个实例：它的内存是空的，只能从 Redis 读
        ConversationStore other = new ConversationStore(redis, json);
        List<Map<String, String>> history = other.load("c3");

        assertThat(history).hasSize(2);
        assertThat(history.get(0)).containsEntry("content", "问题");
        assertThat(history.get(1)).containsEntry("content", "答案");
    }

    @Test
    @DisplayName("newId 固定 12 位且每次不同")
    void newIdIsUnique() {
        String a = store.newId();
        String b = store.newId();
        assertThat(a).hasSize(12);
        assertThat(b).hasSize(12);
        assertThat(a).isNotEqualTo(b);
    }
}
