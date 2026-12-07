package com.resume.screening.dto;

/**
 * 简历原文问答入参。
 *
 * @param question 自然语言问题，例如「这个项目用了什么消息队列」
 */
public record AskRequest(String question) {
}
