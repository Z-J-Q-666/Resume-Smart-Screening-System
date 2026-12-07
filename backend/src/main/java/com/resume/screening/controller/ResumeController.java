package com.resume.screening.controller;

import com.resume.screening.cache.AgentRateLimiter;
import com.resume.screening.common.ApiResponse;
import com.resume.screening.common.BizException;
import com.resume.screening.common.ErrorCode;
import com.resume.screening.dto.AskRequest;
import com.resume.screening.dto.Views;
import com.resume.screening.security.CurrentUser;
import com.resume.screening.service.ResumeService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import java.util.List;

/**
 * 上传接口必须秒回（<500ms），解析一律走 MQ 异步，见需求 FR-RES-03。
 */
@RestController
@RequestMapping("/api/resumes")
@RequiredArgsConstructor
public class ResumeController {

    private static final int QUESTION_MAX = 300;

    private final ResumeService resumeService;
    /** 和 Agent 共用额度：两者都是多轮/长上下文 LLM 调用，成本同一量级 */
    private final AgentRateLimiter rateLimiter;

    @PostMapping
    public ApiResponse<Views.UploadResult> upload(@RequestPart("file") MultipartFile file) {
        // 限流按真实登录用户隔离。以前读 X-User-Id 头，改个头就能绕过限流
        return ApiResponse.ok(resumeService.upload(file, CurrentUser.username()));
    }

    @PostMapping("/batch")
    public ApiResponse<List<Views.BatchItem>> batchUpload(@RequestPart("files") List<MultipartFile> files) {
        return ApiResponse.ok(resumeService.batchUpload(files, CurrentUser.username()));
    }

    @GetMapping
    public ApiResponse<Views.PageView<Views.ResumeListItem>> list(
            @RequestParam(defaultValue = "1") long page,
            @RequestParam(defaultValue = "10") long size,
            @RequestParam(required = false) String status) {
        return ApiResponse.ok(resumeService.list(page, size, status));
    }

    @GetMapping("/{id}")
    public ApiResponse<Views.ResumeDetailView> detail(@PathVariable long id) {
        return ApiResponse.ok(resumeService.detail(id));
    }

    /** 前端轮询入口，Redis 优先，缺失回查 MySQL */
    @GetMapping("/{id}/status")
    public ApiResponse<Views.ResumeStatusView> status(@PathVariable long id) {
        return ApiResponse.ok(resumeService.status(id));
    }

    @PostMapping("/{id}/retry")
    public ApiResponse<Views.UploadResult> retry(@PathVariable long id) {
        return ApiResponse.ok(resumeService.retry(id));
    }

    /**
     * 就这份简历的原文提问，例如「这个项目用了什么消息队列」「带过几个人」。
     *
     * <p>答案基于 PDF 原文片段检索，不走画像摘要——画像被压缩过，细节会丢。
     */
    @PostMapping("/{id}/ask")
    public ApiResponse<Views.AskView> ask(@PathVariable long id,
                                          @RequestBody AskRequest req) {
        rateLimiter.check(CurrentUser.username());

        String q = req.question() == null ? "" : req.question().trim();
        if (q.isEmpty()) {
            throw new BizException(ErrorCode.BAD_REQUEST, "问题不能为空");
        }
        if (q.length() > QUESTION_MAX) {
            throw new BizException(ErrorCode.BAD_REQUEST,
                    "问题太长，请控制在 " + QUESTION_MAX + " 字以内");
        }
        return ApiResponse.ok(resumeService.ask(id, q));
    }
}
