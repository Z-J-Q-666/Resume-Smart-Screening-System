"""简历原文问答：检索片段 → 拼上下文 → 让模型只依据片段回答。

和 match_chain 的区别：那个是「给个分数」，这个是「回答问题」。
共同点是都要求模型别瞎编，但这里的风险更高——HR 会拿回答当事实用。
"""

import logging
import time

from langchain_core.messages import HumanMessage, SystemMessage

from . import embedding, rag_store
from .config import settings
from .llm import get_llm

logger = logging.getLogger("ai.rag.ask")

_SYSTEM = """你是一个简历信息助手。用户会给你若干段简历原文，以及一个问题。

必须遵守：
1. 只根据给出的片段回答。片段里没有的信息，直接说「简历中没有提到」，不要推测，不要用常识补全。
2. 回答要具体：片段里有数字就说数字（QPS、数据量、团队人数、年限），有项目名就说项目名。
   不要把它概括成「有丰富的高并发经验」这种空话。
3. 如果不同片段互相矛盾，指出矛盾，不要自己选一个。
4. 回答控制在 200 字以内，先给结论，再给依据。
5. 末尾单独一行写「依据：片段 1、片段 3」，只列真正用到的片段编号。
"""


def _tokens(msg) -> dict:
    usage = getattr(msg, "usage_metadata", None) or {}
    if usage:
        return {
            "prompt": int(usage.get("input_tokens", 0) or 0),
            "completion": int(usage.get("output_tokens", 0) or 0),
            "total": int(usage.get("total_tokens", 0) or 0),
        }
    meta = (getattr(msg, "response_metadata", None) or {}).get("token_usage", {}) or {}
    return {
        "prompt": int(meta.get("prompt_tokens", 0) or 0),
        "completion": int(meta.get("completion_tokens", 0) or 0),
        "total": int(meta.get("total_tokens", 0) or 0),
    }


def _context_block(hits: list[dict]) -> str:
    blocks = []
    for i, h in enumerate(hits, start=1):
        page = f"第{h['page']}页 · " if h.get("page") else ""
        blocks.append(f"[片段 {i} · {page}相似度 {h['score']:.3f}]\n{h['text']}")
    return "\n\n".join(blocks)


def ask_resume(resume_id: int, question: str, top_k: int = 5) -> tuple[dict, dict]:
    """返回 (结果, token 用量)。检索不到片段时不调 LLM，直接给固定话术。"""
    started = time.time()

    query_vector = embedding.embed_texts([question])[0]
    hits = rag_store.search(resume_id, query_vector, top_k)

    if not hits:
        return {
            "answer": "这份简历还没有建立原文索引（或索引里没有可检索的内容）。"
                      "可以等解析完成后重试，或在简历详情页点「重新解析」。",
            "sources": [],
            "costMs": int((time.time() - started) * 1000),
        }, {"prompt": 0, "completion": 0, "total": 0}

    prompt = (
        f"【简历原文片段】\n{_context_block(hits)}\n\n"
        f"【问题】\n{question}\n\n"
        f"请按要求回答，末尾标注依据的片段编号。"
    )

    msg = get_llm().invoke([SystemMessage(content=_SYSTEM), HumanMessage(content=prompt)])
    answer = msg.content if isinstance(msg.content, str) else str(msg.content or "")

    sources = [
        {
            "chunkIndex": h["chunk_index"],
            "page": h["page"],
            "text": h["text"][:160],
            "score": round(h["score"], 4),
        }
        for h in hits
    ]
    cost_ms = int((time.time() - started) * 1000)
    logger.info("简历问答 resumeId=%s hits=%s cost_ms=%s tokens=%s",
                resume_id, len(hits), cost_ms, _tokens(msg).get("total"))

    return {
        "answer": answer.strip(),
        "sources": sources,
        "costMs": cost_ms,
    }, _tokens(msg)
