package com.resume.screening.service;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.Set;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

/**
 * 语义分校准里的相似度算法。
 *
 * <p>这几个函数决定了"哪 3 个历史录用者会被拿来当参照"，
 * 算错了不会报错，只会悄悄选错参照——比崩溃更难发现。
 * 所以边界（空集、null、维度不匹配）必须钉死。
 */
class CalibrationSimilarityTest {

    // ------------------------------------------------------------ 技能 Jaccard

    @Test
    @DisplayName("技能：完全相同为 1，完全无交集为 0")
    void jaccardBasics() {
        assertThat(CalibrationService.jaccard(Set.of("java", "redis"), Set.of("java", "redis")))
                .isEqualTo(1.0);
        assertThat(CalibrationService.jaccard(Set.of("java", "redis"), Set.of("go")))
                .isZero();
    }

    @Test
    @DisplayName("技能：交集 1、并集 3 → 1/3")
    void jaccardPartial() {
        double v = CalibrationService.jaccard(Set.of("java", "redis"), Set.of("java", "go"));
        assertThat(v).isCloseTo(1.0 / 3, within(1e-9));
    }

    @Test
    @DisplayName("技能：两边都为空算 0——没有信息不等于相似")
    void jaccardEmpty() {
        assertThat(CalibrationService.jaccard(Set.of(), Set.of())).isZero();
        assertThat(CalibrationService.jaccard(Set.of("java"), Set.of())).isZero();
    }

    // ------------------------------------------------------------ 年限接近度

    @Test
    @DisplayName("年限：相等为 1，差一半为 0.5")
    void expProximity() {
        assertThat(CalibrationService.expProximity(5.0, 5.0)).isEqualTo(1.0);
        // gap=5，分母取 max(5, 10)=10 → 1 - 0.5
        assertThat(CalibrationService.expProximity(10.0, 5.0)).isEqualTo(0.5);
        assertThat(CalibrationService.expProximity(8.0, 6.0)).isCloseTo(0.75, within(1e-9));
    }

    @Test
    @DisplayName("年限：任一为 null 算 0，不参与相似度")
    void expProximityNull() {
        assertThat(CalibrationService.expProximity(null, 5.0)).isZero();
        assertThat(CalibrationService.expProximity(5.0, null)).isZero();
    }

    // ------------------------------------------------------------ 学历

    @Test
    @DisplayName("学历：相同 1 分，相邻 0.5 分，隔档 0 分")
    void eduMatch() {
        assertThat(CalibrationService.eduMatch("本科", "本科")).isEqualTo(1.0);
        assertThat(CalibrationService.eduMatch("本科", "硕士")).isEqualTo(0.5);
        assertThat(CalibrationService.eduMatch("大专", "本科")).isEqualTo(0.5);
        assertThat(CalibrationService.eduMatch("大专", "硕士")).isZero();
    }

    @Test
    @DisplayName("学历：null 或不认识的写法不参与打分")
    void eduMatchUnknown() {
        assertThat(CalibrationService.eduMatch(null, "本科")).isZero();
        assertThat(CalibrationService.eduMatch("本科", null)).isZero();
        assertThat(CalibrationService.eduMatch("本科", "MBA")).isZero();
    }

    // ------------------------------------------------------------ 余弦

    @Test
    @DisplayName("余弦：同向为 1，正交为 0")
    void cosineBasic() {
        assertThat(CalibrationService.cosine(new float[]{1, 0}, new float[]{2, 0})).isEqualTo(1.0);
        assertThat(CalibrationService.cosine(new float[]{1, 0}, new float[]{0, 1})).isZero();
        assertThat(CalibrationService.cosine(new float[]{1, 1}, new float[]{1, 1}))
                .isCloseTo(1.0, within(1e-6));
    }

    @Test
    @DisplayName("余弦：维度不一致返回 0，而不是抛异常——换了嵌入模型时旧向量会被判为不相似")
    void cosineDimensionMismatch() {
        assertThat(CalibrationService.cosine(new float[]{1, 0}, new float[]{1, 0, 0})).isZero();
    }

    @Test
    @DisplayName("余弦：零向量返回 0，避免除零")
    void cosineZeroVector() {
        assertThat(CalibrationService.cosine(new float[]{0, 0}, new float[]{1, 1})).isZero();
        assertThat(CalibrationService.cosine(null, new float[]{1, 1})).isZero();
    }
}
