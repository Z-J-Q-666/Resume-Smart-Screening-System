"""简历原文的切片、索引与检索（Milvus）。

和 EmbeddingService 的区别：
  - EmbeddingService 存「画像整体」的向量，一份简历一条，用途是找相似的人；
  - 这里存「原文片段」的向量，一份简历多条，用途是回答具体问题。

为什么需要它：画像是 LLM 压缩过的，QPS 数字、项目名这类细节会被摘要掉。
HR 问「做过多高并发吗」，只有原文片段能答准。
"""

import logging
import re
from typing import Optional

from . import embedding
from .config import settings

logger = logging.getLogger("ai.rag")

_client = None
_dim: Optional[int] = None

# 单份简历最多索引多少片。10 页简历大约 15-25 片，200 是安全上限
MAX_CHUNKS = 200
# 一片的目标长度（字符）。太短丢上下文，太长稀释检索精度
TARGET_CHARS = 600
MAX_CHARS = 900
MIN_CHARS = 40


class RagUnavailable(Exception):
    """向量库或向量化服务不可用。调用方应提示"未建立索引"，不是判失败。"""


# ---------------------------------------------------------------- 切片

def _clean(text: str) -> str:
    text = text.replace("\u00a0", " ").replace("\u3000", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def _split_long(paragraph: str) -> list[str]:
    """超长段落按句号切，尽量不切断句子。"""
    parts = re.split(r"(?<=[。！？；\.\!\?;])", paragraph)
    out, buf = [], ""
    for p in parts:
        if not p.strip():
            continue
        if len(buf) + len(p) <= MAX_CHARS:
            buf += p
        else:
            if buf:
                out.append(buf.strip())
            buf = p
    if buf.strip():
        out.append(buf.strip())
    return out


def split_pages(pages: list[dict]) -> list[dict]:
    """按页、再按段落切。返回 [{"page": 1, "text": "..."}]。

    不按固定字数硬切：那会把一句话从中间切断，检索出来的片段读不懂。
    """
    chunks: list[dict] = []
    for item in pages:
        page_no = int(item.get("page") or 0)
        text = _clean(item.get("text") or "")
        if not text:
            continue

        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        buf = ""
        for para in paragraphs:
            if len(para) > MAX_CHARS:
                if buf:
                    chunks.append({"page": page_no, "text": buf})
                    buf = ""
                for seg in _split_long(para):
                    chunks.append({"page": page_no, "text": seg})
                continue

            if len(buf) + len(para) <= TARGET_CHARS:
                buf = (buf + "\n" + para).strip() if buf else para
            else:
                if buf:
                    chunks.append({"page": page_no, "text": buf})
                buf = para
        if buf:
            chunks.append({"page": page_no, "text": buf})

    return [c for c in chunks if len(c["text"]) >= MIN_CHARS]


# ---------------------------------------------------------------- 连接与建表

def available() -> bool:
    return bool(settings.MILVUS_URI) and embedding.available()


def _client_or_raise():
    global _client
    if not available():
        raise RagUnavailable("未配置 Milvus 或向量化服务")
    if _client is None:
        from pymilvus import MilvusClient

        _client = MilvusClient(uri=settings.MILVUS_URI, timeout=15)
        logger.info("Milvus 客户端就绪 uri=%s collection=%s",
                    settings.MILVUS_URI, settings.MILVUS_COLLECTION)
    return _client


def _field_dim(desc: dict) -> Optional[int]:
    for f in desc.get("fields", []) or []:
        if f.get("name") == "vector":
            params = f.get("params") or {}
            dim = params.get("dim")
            return int(dim) if dim else None
    return None


def ensure_collection(dim: int) -> None:
    """没有就建；有就校验维度，不一致直接报错（混用会算出垃圾相似度）。"""
    global _dim
    if _dim == dim:
        return

    c = _client_or_raise()
    name = settings.MILVUS_COLLECTION

    if c.has_collection(name):
        existing = _field_dim(c.describe_collection(name))
        if existing and existing != dim:
            raise RagUnavailable(
                f"collection {name} 的向量维度是 {existing}，当前模型输出 {dim}。"
                f"换模型后请重建该 collection"
            )
        c.load_collection(name)
        _dim = dim
        return

    from pymilvus import DataType

    schema = c.create_schema(auto_id=False, enable_dynamic_field=False)
    schema.add_field("id", DataType.INT64, is_primary=True)
    schema.add_field("resume_id", DataType.INT64)
    schema.add_field("chunk_index", DataType.INT32)
    schema.add_field("page", DataType.INT32)
    schema.add_field("text", DataType.VARCHAR, max_length=4096)
    schema.add_field("vector", DataType.FLOAT_VECTOR, dim=dim)

    index_params = c.prepare_index_params()
    index_params.add_index(field_name="vector", index_type="AUTOINDEX", metric_type="COSINE")
    # 标量索引：没有它，resume_id 过滤会退化成全量扫
    index_params.add_index(field_name="resume_id", index_type="INVERTED")

    c.create_collection(name, schema=schema, index_params=index_params)
    c.load_collection(name)
    _dim = dim
    logger.info("创建 collection=%s dim=%s", name, dim)


# ---------------------------------------------------------------- 写入与检索

def upsert_resume(resume_id: int, chunks: list[dict], vectors: list[list[float]]) -> int:
    """整份简历覆盖写：先删旧片，再插新片（重解析后不会残留旧内容）。"""
    if not chunks or len(chunks) != len(vectors):
        raise RagUnavailable("切片数与向量数不一致")

    c = _client_or_raise()
    ensure_collection(len(vectors[0]))
    name = settings.MILVUS_COLLECTION

    try:
        c.delete(name, filter=f"resume_id == {resume_id}")
    except Exception as e:
        # 首次索引时没有旧数据，delete 报错可忽略
        logger.debug("删除旧切片跳过 resumeId=%s err=%s", resume_id, e)

    rows = []
    for i, (ch, vec) in enumerate(zip(chunks, vectors)):
        rows.append({
            "id": resume_id * 100000 + i,
            "resume_id": resume_id,
            "chunk_index": i,
            "page": int(ch.get("page") or 0),
            "text": ch["text"][:4000],
            "vector": vec,
        })

    c.insert(name, rows)
    c.flush(name)
    logger.info("索引完成 resumeId=%s chunks=%s dim=%s", resume_id, len(rows), len(vectors[0]))
    return len(rows)


def delete_resume(resume_id: int) -> None:
    c = _client_or_raise()
    c.delete(settings.MILVUS_COLLECTION, filter=f"resume_id == {resume_id}")
    logger.info("已删除切片 resumeId=%s", resume_id)


def search(resume_id: int, query_vector: list[float], top_k: int = 5) -> list[dict]:
    """只在指定简历内检索。不加 filter 会检索到别人的简历——这是数据越权。"""
    c = _client_or_raise()
    try:
        result = c.search(
            collection_name=settings.MILVUS_COLLECTION,
            data=[query_vector],
            filter=f"resume_id == {resume_id}",
            limit=top_k,
            output_fields=["text", "page", "chunk_index"],
            search_params={"metric_type": "COSINE"},
        )
    except Exception as e:
        raise RagUnavailable(f"Milvus 检索失败：{type(e).__name__}: {e}") from e

    hits: list[dict] = []
    for group in result or []:
        for h in group or []:
            entity = h.get("entity") or {}
            hits.append({
                "text": entity.get("text", ""),
                "page": int(entity.get("page") or 0),
                "chunk_index": int(entity.get("chunk_index") or 0),
                "score": float(h.get("distance") or 0),
            })
    return hits


def stats() -> dict:
    """给 /health 用：collection 里有多少片。失败返回空，不影响健康检查。"""
    try:
        c = _client_or_raise()
        name = settings.MILVUS_COLLECTION
        if not c.has_collection(name):
            return {"collection": name, "chunks": 0}
        info = c.get_collection_stats(name)
        return {"collection": name, "chunks": int(info.get("row_count") or 0)}
    except Exception as e:
        return {"collection": settings.MILVUS_COLLECTION, "chunks": -1, "error": str(e)}
