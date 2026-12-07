package com.resume.screening.dto;

import lombok.Data;

import java.math.BigDecimal;

/** 岗位列表用的聚合统计（一次 GROUP BY 拿全，避免 N+1） */
@Data
public class JobStat {
    private Long jobId;
    /** 投递总数，含还没打分的 */
    private Long applicationCount;
    /** 已打分的数量。和 applicationCount 一起看，才知道均值代表多少人 */
    private Long scoredCount;
    private BigDecimal avgScore;
}
