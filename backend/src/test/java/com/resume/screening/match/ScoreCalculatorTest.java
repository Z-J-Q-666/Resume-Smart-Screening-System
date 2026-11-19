package com.resume.screening.match;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.resume.screening.common.Json;
import com.resume.screening.domain.Job;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * 规则分的边界值。
 *
 * <p>这是全项目唯一"确定性"的打分环节——同样的输入永远同样的输出。
 * 正因为确定，它才最该被测：任何一次改动如果不小心调了梯度或权重，
 * 这里会立刻红，而不是等到某天发现榜单排序不对再回头查。
 *
 * <p>不起 Spring 上下文：三个协作者都能直接 new，跑一次不到 1 秒。
 */
class ScoreCalculatorTest {

    private static final int EDU_FULL = 40;
    private static final int EDU_ONE_DOWN = 15;
    private static final int EXP_FULL = 30;
    private static final int EXP_ONE_SHORT = 15;
    private static final int SKILL_FULL = 30;

    private ObjectMapper mapper;
    private ScoreCalculator calculator;

    @BeforeEach
    void setUp() {
        mapper = new ObjectMapper();
        SkillNormalizer normalizer = new SkillNormalizer(mapper);
        // 手工触发 @PostConstruct，避免为了让一个纯函数测试跑起来去启动整个容器
        normalizer.load();
        calculator = new ScoreCalculator(normalizer, new Json(mapper));
    }

    // ------------------------------------------------------------ 学历

    @Test
    @DisplayName("学历：不限 / 空 / null 都给满分")
    void educationUnlimited() {
        assertThat(calculator.educationScore("不限", "大专")).isEqualTo(EDU_FULL);
        assertThat(calculator.educationScore(null, null)).isEqualTo(EDU_FULL);
        assertThat(calculator.educationScore("  ", "本科")).isEqualTo(EDU_FULL);
    }

    @Test
    @DisplayName("学历：达标或超出都给满分")
    void educationMeetOrExceed() {
        assertThat(calculator.educationScore("本科", "本科")).isEqualTo(EDU_FULL);
        assertThat(calculator.educationScore("本科", "硕士")).isEqualTo(EDU_FULL);
        assertThat(calculator.educationScore("本科", "博士")).isEqualTo(EDU_FULL);
    }

    @Test
    @DisplayName("学历：差一档 15 分，差两档及以上 0 分")
    void educationLadder() {
        assertThat(calculator.educationScore("本科", "大专")).isEqualTo(EDU_ONE_DOWN);
        assertThat(calculator.educationScore("硕士", "本科")).isEqualTo(EDU_ONE_DOWN);
        assertThat(calculator.educationScore("博士", "硕士")).isEqualTo(EDU_ONE_DOWN);
        // 差两档
        assertThat(calculator.educationScore("博士", "本科")).isZero();
        assertThat(calculator.educationScore("博士", "大专")).isZero();
    }

    @Test
    @DisplayName("学历：无法识别的要求按「不限」处理，不误伤候选人")
    void educationUnknownRequirement() {
        assertThat(calculator.educationScore("高中", "大专")).isEqualTo(EDU_FULL);
        assertThat(calculator.educationScore("MBA", null)).isEqualTo(EDU_FULL);
    }

    // ------------------------------------------------------------ 年限

    @Test
    @DisplayName("年限：无要求时给满分")
    void expNoRequirement() {
        assertThat(calculator.expScore(0, 0.0)).isEqualTo(EXP_FULL);
        assertThat(calculator.expScore(null, null)).isEqualTo(EXP_FULL);
        assertThat(calculator.expScore(-1, null)).isEqualTo(EXP_FULL);
    }

    @Test
    @DisplayName("年限：刚好达标或超出都给满分")
    void expMeet() {
        assertThat(calculator.expScore(5, 5.0)).isEqualTo(EXP_FULL);
        assertThat(calculator.expScore(5, 9.3)).isEqualTo(EXP_FULL);
    }

    @Test
    @DisplayName("年限：差不到 2 年给 15 分，差满 2 年归零——这是最容易改错的那条线")
    void expGap() {
        assertThat(calculator.expScore(5, 3.5)).isEqualTo(EXP_ONE_SHORT);   // gap 1.5
        assertThat(calculator.expScore(5, 3.01)).isEqualTo(EXP_ONE_SHORT);  // gap 1.99
        assertThat(calculator.expScore(5, 3.0)).isZero();                   // gap 2.0 正好卡线
        assertThat(calculator.expScore(5, 1.0)).isZero();
    }

    @Test
    @DisplayName("年限：简历没写年限，无法确认达标，按 0 分")
    void expNull() {
        assertThat(calculator.expScore(5, null)).isZero();
    }

    // ------------------------------------------------------------ 技能与总分

    @Test
    @DisplayName("技能：全部命中 → 满分，且总分 100")
    void skillAllHit() throws Exception {
        Job job = job("本科", 3, "Java", "Spring Boot", "MySQL");
        JsonNode profile = profile("本科", 5.0, "Java", "Spring Boot", "MySQL");

        ScoreCalculator.Breakdown b = calculator.calculate(job, profile);

        assertThat(b.skillScore()).isEqualTo(SKILL_FULL);
        assertThat(b.hitSkills()).containsExactlyInAnyOrder("Java", "Spring Boot", "MySQL");
        assertThat(b.missSkills()).isEmpty();
        assertThat(b.ruleScore()).isEqualTo(100);
    }

    @Test
    @DisplayName("技能：命中一半按比例给分")
    void skillHalf() throws Exception {
        Job job = job("本科", 3, "Java", "Spring Boot", "MySQL", "Redis");
        ScoreCalculator.Breakdown b = calculator.calculate(job, profile("本科", 5.0, "Java", "MySQL"));

        assertThat(b.skillScore()).isEqualTo(15);
        assertThat(b.hitSkills()).hasSize(2);
        assertThat(b.missSkills()).hasSize(2);
    }

    @Test
    @DisplayName("技能：一个都不命中 → 0 分")
    void skillNone() throws Exception {
        Job job = job("本科", 3, "Java", "Redis");
        ScoreCalculator.Breakdown b = calculator.calculate(job, profile("本科", 5.0, "Excel"));

        assertThat(b.skillScore()).isZero();
        assertThat(b.missSkills()).hasSize(2);
    }

    @Test
    @DisplayName("技能：岗位没写必备技能 → 按满分处理，不因缺数据惩罚候选人")
    void skillEmptyRequirement() throws Exception {
        Job job = job("本科", 3);
        ScoreCalculator.Breakdown b = calculator.calculate(job, profile("本科", 5.0, "Java"));

        assertThat(b.skillScore()).isEqualTo(SKILL_FULL);
        assertThat(b.hitSkills()).isEmpty();
        assertThat(b.missSkills()).isEmpty();
    }

    @Test
    @DisplayName("技能：大小写与别名归一后能匹配（springboot → Spring Boot）")
    void skillAlias() throws Exception {
        Job job = job("本科", 3, "Spring Boot");
        ScoreCalculator.Breakdown b = calculator.calculate(job, profile("本科", 5.0, "springboot"));

        assertThat(b.hitSkills()).containsExactly("Spring Boot");
        assertThat(b.missSkills()).isEmpty();
    }

    @Test
    @DisplayName("综合：学历差两档 + 年限差 9 年 + 技能全缺 → 0 分")
    void everythingMisses() throws Exception {
        Job job = job("博士", 10, "Java", "Rust");
        ScoreCalculator.Breakdown b = calculator.calculate(job, profile("大专", 1.0, "Excel"));

        assertThat(b.educationScore()).isZero();
        assertThat(b.expScore()).isZero();
        assertThat(b.skillScore()).isZero();
        assertThat(b.ruleScore()).isZero();
    }

    @Test
    @DisplayName("综合：画像为空不抛异常，各项按「无法确认」计 0 分")
    void nullProfileIsSafe() throws Exception {
        Job job = job("本科", 3, "Java");
        ScoreCalculator.Breakdown b = calculator.calculate(job, mapper.createObjectNode());

        // 要求本科但画像里没有学历 → 拿不到档位，按不满足算，而不是按「不限」白送 40 分。
        // 这条最初被我写成了「学历按不限给满分」，是测试把它纠回来的。
        assertThat(b.educationScore()).isZero();
        assertThat(b.expScore()).isZero();
        assertThat(b.skillScore()).isZero();
        assertThat(b.ruleScore()).isZero();
        assertThat(b.missSkills()).containsExactly("Java");
    }

    // ------------------------------------------------------------ 构造工具

    private Job job(String eduReq, Integer expReq, String... mustSkills) throws Exception {
        Job job = new Job();
        job.setEducationReq(eduReq);
        job.setExpYearsReq(expReq);
        job.setMustSkills(mapper.writeValueAsString(List.of(mustSkills)));
        return job;
    }

    private JsonNode profile(String degree, Double years, String... skills) {
        ObjectNode node = mapper.createObjectNode();
        if (degree != null) {
            node.putObject("education").put("degree", degree);
        }
        if (years != null) {
            node.put("total_years", years);
        }
        ArrayNode arr = node.putArray("skills");
        for (String s : skills) {
            arr.add(s);
        }
        return node;
    }
}
