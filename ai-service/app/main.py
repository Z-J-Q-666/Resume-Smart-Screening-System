"""简历智能筛选系统 —— AI 服务入口。

只做两件事：
    POST /extract   PDF 文件 -> 结构化 Profile
    POST /match     Profile + 岗位 -> 语义分 + 理由
不碰数据库、不碰业务规则、不碰状态流转。
"""

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.responses import JSONResponse

from . import embedding, rag_store
from .chat_chain import chat_once
from .config import settings
from .extract_chain import PROMPT_VERSION as EXTRACT_PROMPT_VERSION, extract_profile
from .llm import LLMFailure, SchemaViolation
from .match_chain import PROMPT_VERSION as MATCH_PROMPT_VERSION, match_profile
from .pdf_reader import NoTextLayerError, extract_text
from .rag_chain import ask_resume
from .schemas import AskRequest, ChatRequest, EmbedRequest, IndexRequest, MatchRequest

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-5s [%(name)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("ai.service")

# 错误码与需求 §6.4 对齐
E_NO_TEXT_LAYER = 2001
E_LLM_FAILURE = 2002
E_SCHEMA_VIOLATION = 2003
# 2004 不是"失败"，是"没配"。Java 侧收到它应该降级到本地相似度，而不是判失败
E_NO_EMBEDDING = 2004
# 3001 向量库不可用（没配 / 没起来）。同样不是"失败"，Java 侧提示"未建立索引"
E_RAG_UNAVAILABLE = 3001
E_BAD_REQUEST = 1001

MAX_PDF_BYTES = 10 * 1024 * 1024


def ok(data: dict) -> JSONResponse:
    return JSONResponse({"code": 0, "message": "ok", "data": data})


def fail(code: int, message: str, http_status: int = 200) -> JSONResponse:
    logger.warning("业务失败 code=%s message=%s", code, message)
    return JSONResponse({"code": code, "message": message, "data": None}, status_code=http_status)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        "AI 服务启动 | model=%s base_url=%s max_text=%s",
        settings.LLM_MODEL,
        settings.LLM_BASE_URL,
        settings.MAX_TEXT_CHARS,
    )
    yield
    logger.info("AI 服务关闭")


app = FastAPI(title="Resume Screening AI Service", version="1.0.0", lifespan=lifespan)


@app.get("/health")
def health():
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "status": "UP",
            "model": settings.LLM_MODEL,
            "baseUrl": settings.LLM_BASE_URL,
            # Java 侧启动时比对这两个版本，避免两边配置的缓存 key 对不上
            "extractPromptVersion": EXTRACT_PROMPT_VERSION,
            "matchPromptVersion": MATCH_PROMPT_VERSION,
            # 向量化是否可用。false 时 Java 会自动降级，不影响打分
            "embeddingAvailable": embedding.available(),
            "embeddingModel": embedding.model_name(),
            # 原文问答（RAG）是否可用。只报配置齐全程度，不在这里探连接
            "ragAvailable": rag_store.available(),
            "ragCollection": settings.MILVUS_COLLECTION,
        },
    }


@app.post("/extract")
async def extract(file: UploadFile = File(...)):
    t0 = time.time()
    filename = file.filename or "resume.pdf"

    content = await file.read()
    if not content:
        return fail(E_BAD_REQUEST, "上传文件为空")
    if len(content) > MAX_PDF_BYTES:
        return fail(E_BAD_REQUEST, "文件超过 10MB 限制")
    if not content.startswith(b"%PDF"):
        return fail(E_BAD_REQUEST, "文件不是有效的 PDF")

    try:
        raw_text, page_count, pages_text = extract_text(content)
    except NoTextLayerError as e:
        logger.warning("无文本层 file=%s", filename)
        return fail(E_NO_TEXT_LAYER, str(e))

    # 送模型的文本做截断，落库的 raw_text 保持全文
    model_text = raw_text[: settings.MAX_TEXT_CHARS]

    try:
        profile, tokens, llm_ms = extract_profile(model_text)
    except LLMFailure as e:
        return fail(E_LLM_FAILURE, str(e))
    except SchemaViolation as e:
        return fail(E_SCHEMA_VIOLATION, str(e))

    cost_ms = int((time.time() - t0) * 1000)
    logger.info(
        "抽取完成 file=%s pages=%s chars=%s cost_ms=%s llm_ms=%s tokens=%s skills=%s",
        filename,
        page_count,
        len(raw_text),
        cost_ms,
        llm_ms,
        tokens.get("total"),
        len(profile.skills),
    )

    return ok(
        {
            "rawText": raw_text,
            "pageCount": page_count,
            # 每页原文：Java 侧调 /index 时原样传回，切片才能标出「第几页」
            "pages": [{"page": i + 1, "text": t} for i, t in enumerate(pages_text)],
            "profile": profile.model_dump(),
            "costMs": cost_ms,
            "tokens": tokens,
            "model": settings.LLM_MODEL,
            "promptVersion": EXTRACT_PROMPT_VERSION,
        }
    )


@app.post("/match")
async def match(req: MatchRequest, request: Request):
    t0 = time.time()
    if not (req.jd_text or "").strip() and not req.must_skills:
        return fail(E_BAD_REQUEST, "岗位缺少 JD 文本与必备技能，无法评估")

    try:
        result, tokens, llm_ms = match_profile(req)
    except LLMFailure as e:
        return fail(E_LLM_FAILURE, str(e))
    except SchemaViolation as e:
        return fail(E_SCHEMA_VIOLATION, str(e))

    cost_ms = int((time.time() - t0) * 1000)
    logger.info(
        "匹配完成 job=%s score=%s cost_ms=%s llm_ms=%s tokens=%s",
        req.job_title,
        result.semantic_score,
        cost_ms,
        llm_ms,
        tokens.get("total"),
    )

    return ok(
        {
            "semanticScore": result.semantic_score,
            "reason": result.reason,
            "costMs": cost_ms,
            "tokens": tokens,
            "model": settings.LLM_MODEL,
            "promptVersion": MATCH_PROMPT_VERSION,
        }
    )


@app.post("/embed")
def embed(req: EmbedRequest):
    """批量向量化。未配置服务时返回 2004，由 Java 侧降级到本地相似度。"""
    if not embedding.available():
        return fail(E_NO_EMBEDDING, "未配置向量化服务（EMBED_BASE_URL / EMBED_API_KEY / EMBED_MODEL）")

    texts = [t for t in (req.texts or []) if t and t.strip()]
    if not texts:
        return fail(E_BAD_REQUEST, "texts 为空")
    if len(texts) > 64:
        return fail(E_BAD_REQUEST, "单次最多 64 条")

    try:
        vectors = embedding.embed_texts(texts)
    except embedding.EmbeddingUnavailable as e:
        return fail(E_NO_EMBEDDING, str(e))
    except Exception as e:
        # 网络、鉴权、额度问题都算可重试的失败
        logger.error("向量化失败 err=%s", e)
        return fail(E_LLM_FAILURE, f"向量化失败：{type(e).__name__}: {e}")

    return ok({
        "vectors": vectors,
        "dim": len(vectors[0]) if vectors else 0,
        "model": embedding.model_name(),
    })


@app.post("/chat")
def chat(req: ChatRequest):
    """跑一轮带工具的对话。模型要么回答，要么发起工具调用，循环在 Java 侧。"""
    if not req.messages:
        return fail(E_BAD_REQUEST, "messages 为空")
    try:
        result = chat_once(req)
    except LLMFailure as e:
        return fail(E_LLM_FAILURE, str(e))
    except Exception as e:
        logger.error("对话失败 err=%s", e)
        return fail(E_LLM_FAILURE, f"对话失败：{type(e).__name__}: {e}")

    # 手动拼驼峰：ChatResponse 的 model_dump() 输出的是蛇形 tool_calls，
    # 与 Java 侧的 toolCalls 对不上。这个项目所有跨语言响应都手写字段名，别在这里破例。
    return ok({
        "content": result.content,
        "toolCalls": [
            {"id": c.get("id", ""), "name": c.get("name", ""), "arguments": c.get("arguments", {})}
            for c in result.tool_calls
        ],
        "finishReason": result.finish_reason,
    })


# ---------------------------------------------------------------- 原文索引与问答（RAG）

def _embed_batched(texts: list[str], batch: int = 64) -> list[list[float]]:
    """/embed 单次最多 64 条，这里分批，避免一份长简历一次塞太多。"""
    out: list[list[float]] = []
    for i in range(0, len(texts), batch):
        out.extend(embedding.embed_texts(texts[i:i + batch]))
    return out


@app.post("/index")
def index_resume(req: IndexRequest):
    """给一份简历建立原文索引。重复调用会覆盖旧索引（先删后插）。"""
    if not rag_store.available():
        return fail(E_RAG_UNAVAILABLE, "未配置向量库（MILVUS_URI / EMBED_*）")

    pages = [p.model_dump() for p in req.pages]
    if not pages and req.raw_text:
        pages = [{"page": 0, "text": req.raw_text}]
    if not pages:
        return fail(E_BAD_REQUEST, "pages 与 rawText 都为空")

    chunks = rag_store.split_pages(pages)
    if not chunks:
        return fail(E_BAD_REQUEST, "没有可索引的文本片段")
    if len(chunks) > rag_store.MAX_CHUNKS:
        logger.warning("切片过多，截断 resumeId=%s chunks=%s", req.resume_id, len(chunks))
        chunks = chunks[: rag_store.MAX_CHUNKS]

    try:
        vectors = _embed_batched([c["text"] for c in chunks])
        n = rag_store.upsert_resume(req.resume_id, chunks, vectors)
    except (rag_store.RagUnavailable, embedding.EmbeddingUnavailable) as e:
        return fail(E_RAG_UNAVAILABLE, str(e))
    except Exception as e:
        logger.error("索引失败 resumeId=%s err=%s", req.resume_id, e)
        return fail(E_LLM_FAILURE, f"索引失败：{type(e).__name__}: {e}")

    logger.info("索引完成 resumeId=%s chunks=%s dim=%s", req.resume_id, n, len(vectors[0]))
    return ok({"resumeId": req.resume_id, "chunks": n, "dim": len(vectors[0])})


@app.post("/ask")
def ask(req: AskRequest):
    """基于简历原文回答问题。只检索这一份简历的片段，不跨简历。"""
    if not (req.question or "").strip():
        return fail(E_BAD_REQUEST, "问题为空")
    if not rag_store.available():
        return fail(E_RAG_UNAVAILABLE, "未配置向量库")

    try:
        result, tokens = ask_resume(req.resume_id, req.question.strip(), settings.RAG_TOP_K)
    except (rag_store.RagUnavailable, embedding.EmbeddingUnavailable) as e:
        return fail(E_RAG_UNAVAILABLE, str(e))
    except LLMFailure as e:
        return fail(E_LLM_FAILURE, str(e))
    except Exception as e:
        logger.error("简历问答失败 resumeId=%s err=%s", req.resume_id, e)
        return fail(E_LLM_FAILURE, f"问答失败：{type(e).__name__}: {e}")

    return ok({
        "answer": result["answer"],
        "sources": result["sources"],
        "costMs": result["costMs"],
        "tokens": tokens,
        "model": settings.LLM_MODEL,
    })
