# -*- coding: utf-8 -*-
"""生成《RAG 简历原文问答 · 实现解读》DOCX。

内容基于真实代码与 2026-12-07 的实测结果，不是设计设想。
"""

import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ROOT = r"C:/Users/ZJQ/Desktop/我的/我的代码/简历智能筛选系统"
OUT = ROOT + "/docs/RAG简历问答实现解读.docx"

INK = RGBColor(0x1F, 0x29, 0x37)
SUB = RGBColor(0x6B, 0x72, 0x80)
ACCENT = RGBColor(0x2F, 0x6B, 0xFF)
CODE = RGBColor(0x2B, 0x33, 0x42)
SANS = "微软雅黑"
SERIF = "宋体"
MONO = "Consolas"


def run_font(run, ea=SERIF, latin=SERIF, size=10.5, bold=False, color=INK):
    run.font.name = latin
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = color
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    for k, v in (("w:eastAsia", ea), ("w:ascii", latin), ("w:hAnsi", latin)):
        rFonts.set(qn(k), v)


def para(doc, before=0, after=6, line=1.5, indent=0):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line
    if indent:
        pf.left_indent = Cm(indent)
    return p


def add_rich(p, text, size=10.5, bold=False, color=INK):
    for j, chunk in enumerate(str(text).split("**")):
        seg_bold = bold or (j % 2 == 1)
        for i, seg in enumerate(chunk.split("`")):
            if not seg:
                continue
            r = p.add_run(seg)
            if i % 2 == 1:
                run_font(r, MONO, MONO, max(size - 1.2, 8), seg_bold, color)
            else:
                run_font(r, SERIF, SERIF, size, seg_bold, color)


def body(doc, text, size=10.5, color=INK, bold=False, before=0, after=6, indent=0, line=1.5):
    p = para(doc, before, after, line, indent=indent)
    add_rich(p, text, size, bold, color)
    return p


def h1(doc, num, title, subtitle=""):
    p = para(doc, 0, 2, 1.2)
    p.paragraph_format.page_break_before = True
    r = p.add_run(f"{num}")
    run_font(r, SANS, SANS, 22, True, RGBColor(0xD5, 0xDE, 0xEC))
    p2 = para(doc, 0, 4 if subtitle else 10, 1.2)
    add_rich(p2, title, 16, True, INK)
    pPr = p2._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "12")
    bottom.set(qn("w:space"), "6")
    bottom.set(qn("w:color"), "2F6BFF")
    borders.append(bottom)
    pPr.append(borders)
    if subtitle:
        body(doc, subtitle, size=9.5, color=SUB, after=10)


def h2(doc, text):
    p = para(doc, 14, 4, 1.3)
    p.paragraph_format.keep_with_next = True
    add_rich(p, text, 11.5, True, RGBColor(0x0C, 0x44, 0x7C))


def shade(p, fill="F4F6F9"):
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    pPr.append(shd)


def code_block(doc, text, caption=""):
    lines = text.strip("\n").splitlines()
    for i, ln in enumerate(lines):
        p = para(doc, 0, 0, 1.15, indent=0.3)
        if i < len(lines) - 1:
            p.paragraph_format.keep_with_next = True
        r = p.add_run(ln if ln.strip() else " ")
        run_font(r, MONO, MONO, 7.8, False, CODE)
        shade(p, "F3F4F6")
    if caption:
        p = para(doc, 0, 2, 1.3, indent=0.3)
        add_rich(p, caption, 8.5, False, SUB)
    para(doc, 0, 8, 1.0)


def table(doc, headers, rows, widths=None, font=9):
    widths = widths or [16.4 / len(headers)] * len(headers)
    total = 16.4
    s = total / sum(widths)
    widths = [w * s for w in widths]

    t = doc.add_table(rows=1, cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    t.autofit = False
    t.style = "Table Grid"

    tbl = t._tbl
    tblPr = tbl.tblPr
    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:w"), str(int(total * 567)))
    tblW.set(qn("w:type"), "dxa")
    tblPr.append(tblW)
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblPr.append(layout)

    for i, h in enumerate(headers):
        cell = t.rows[0].cells[i]
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        add_rich(p, h, font, True, RGBColor(0x1B, 0x35, 0x5E))
        tcPr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:fill"), "EAF0F9")
        tcPr.append(shd)

    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            p = cells[i].paragraphs[0]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.3
            add_rich(p, v, font - 0.5, False, INK)

    for i, w in enumerate(widths):
        t.columns[i].width = Cm(w)
        for cell in t.columns[i].cells:
            cell.width = Cm(w)

    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "D8DEE9")
        borders.append(el)
    tblPr.append(borders)
    para(doc, 0, 8, 1.0)


def bullets(doc, items, size=10):
    for it in items:
        p = para(doc, 0, 3, 1.5, indent=0.7)
        p.paragraph_format.first_line_indent = Cm(-0.45)
        r1 = p.add_run("· ")
        run_font(r1, SERIF, SERIF, size, False, SUB)
        add_rich(p, it, size, False, INK)


def flow(doc, text):
    lines = text.strip("\n").splitlines()
    for i, ln in enumerate(lines):
        p = para(doc, 0, 0, 1.18, indent=0.4)
        if i < len(lines) - 1:
            p.paragraph_format.keep_with_next = True
        r = p.add_run(ln if ln.strip() else " ")
        run_font(r, MONO, MONO, 8, False, RGBColor(0x2F, 0x4A, 0x6B))
        shade(p, "F7F9FC")
    para(doc, 0, 9, 1.0)


# ============================================================ 文档

def build():
    d = Document()
    sec = d.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(1.8)
    sec.left_margin = Cm(2.2)
    sec.right_margin = Cm(2.2)

    normal = d.styles["Normal"]
    normal.font.name = SERIF
    normal.font.size = Pt(10.5)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), SERIF)

    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = fp.add_run("— ")
    run_font(r, SERIF, SERIF, 9, False, SUB)
    run = fp.add_run()
    run_font(run, SERIF, SERIF, 9, False, SUB)
    b = OxmlElement("w:fldChar"); b.set(qn("w:fldCharType"), "begin")
    it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = "PAGE"
    e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), "end")
    run._r.append(b); run._r.append(it); run._r.append(e)
    r = fp.add_run(" —")
    run_font(r, SERIF, SERIF, 9, False, SUB)

    # ---------------- 封面
    for _ in range(4):
        para(d, 0, 8, 1.0)
    p = para(d, 0, 4, 1.2)
    r = p.add_run("简历智能筛选系统")
    run_font(r, SANS, SANS, 13, False, ACCENT)
    p = para(d, 0, 6, 1.15)
    r = p.add_run("RAG 简历原文问答")
    run_font(r, SANS, SANS, 27, True, INK)
    p = para(d, 0, 6, 1.4)
    r = p.add_run("实现解读 · 从切片到回答的完整链路")
    run_font(r, SANS, SANS, 12, False, SUB)
    p = para(d, 0, 18, 1.4)
    r = p.add_run("基于 2026-12-07 的真实代码与实测结果")
    run_font(r, SERIF, SERIF, 10, False, SUB)

    body(d, "这份文档回答什么", size=11, bold=True, before=8, after=6)
    body(d, "项目原来的语义分只读「画像」——LLM 把简历压缩成结构化字段，QPS、项目名这类细节会被摘要掉。"
            "HR 问「这人做过多高并发吗」，画像答不出来。", size=9.5, after=4)
    body(d, "这份文档讲清新加的 RAG 链路：PDF 原文怎么切片、怎么进 Milvus、怎么检索、"
            "怎么让模型只依据原文回答。每一节都对应真实代码，实测数据来自本机跑通的三次问答。", size=9.5, after=8)
    body(d, "代码位置：`ai-service/app/rag_store.py`、`rag_chain.py`、`main.py`；"
            "Java 侧 `AiClient`、`ExtractConsumer`、`ResumeController`；"
            "部署在 `deploy/milvus/`。", size=9.5, after=6)

    p = para(d, 24, 4, 1.2)
    r = p.add_run("7 章 · 含实测记录与已知问题")
    run_font(r, SANS, SANS, 9, False, SUB)

    # ---------------- 目录
    d.add_page_break()
    body(d, "目　录", size=16, bold=True, after=14)
    toc = [
        ("01", "为什么要做", "画像摘要丢了什么，RAG 补的是什么"),
        ("02", "整体链路", "写侧建索引、读侧检索生成，两条路分开"),
        ("03", "切片：按段落，不按字数", "切太碎丢上下文，切太长稀释精度"),
        ("04", "向量库设计", "collection、索引、过滤与维度校验"),
        ("05", "写入链路", "解析成功后建索引，失败不影响解析"),
        ("06", "读链路与防幻觉", "检索、拼上下文、四条硬规则"),
        ("07", "实测与已知问题", "三次真实问答的输出，以及还没解决的六件事"),
    ]
    for num, t, s in toc:
        p = para(d, 0, 2, 1.3)
        r1 = p.add_run(f"{num}　")
        run_font(r1, MONO, MONO, 9.5, False, RGBColor(0xA0, 0xAA, 0xB8))
        add_rich(p, t, 11, True, INK)
        p2 = para(d, 0, 6, 1.3, indent=0.9)
        add_rich(p2, s, 9, False, SUB)

    # ======================================================== 01
    h1(d, "01", "为什么要做", "画像摘要丢了什么，RAG 补的是什么")

    h2(d, "画像是一条被压过的信息")
    body(d, "现有链路里，简历进库后先被 LLM 抽成 `parsed_json`：姓名、学历、年限、技能数组、"
            "每段经历的 120 字摘要。这份画像喂给打分模型，够用——判断「方向对不对」不需要知道 QPS 是多少。")
    body(d, "但 HR 会问细节。同一个候选人，两种信息形态的差别：")

    table(d, ("问题", "画像能给什么", "原文能给什么"), [
        ("做过多高并发？", "「七年后端经验，主导过消息中间件优化」", "「RocketMQ 日均 2000 万条，峰值 QPS 8000」"),
        ("带过几个人？", "「有团队管理经验」", "「带 5 人小组」"),
        ("慢查询怎么优化的？", "「熟悉 MySQL 性能优化」", "「单表 800 万行，慢查询从 1.2 秒降到 80 毫秒」"),
    ], widths=(4.0, 6.4, 6.0))

    body(d, "左列是「结论」，右列是「证据」。HR 要判断一个人是不是真做过，看的是证据。")

    h2(d, "为什么不能直接让模型读全文")
    body(d, "简历全文 5000–12000 字，每次提问都塞进去有三个问题：成本按 token 算、"
            "超长上下文里模型容易漏掉中间段落、而且大部分内容与当前问题无关。")
    body(d, "RAG 的做法是「先找相关的几段，再让模型读」——每次只喂 3–5 个片段（约 2000 字），"
            "既省钱，又让模型的注意力集中在相关段落上。")

    h2(d, "它不参与打分")
    body(d, "这条链路是**只读的附加能力**：索引失败不影响简历解析，问答失败不影响看板。"
            "打分仍然只看画像和岗位要求——这一点在后面的降级设计里会反复出现。")

    # ======================================================== 02
    h1(d, "02", "整体链路", "写侧建索引、读侧检索生成，两条路分开")

    body(d, "整条链路分两半，各自独立：写侧在简历解析成功时触发一次；读侧在 HR 提问时触发。"
            "两边只通过 Milvus 里的 collection 耦合。")

    h2(d, "写侧：解析成功 → 切片 → 向量化 → 入库")
    flow(d, r"""
  ExtractConsumer                     ai-service
  ──────────────                      ──────────
  调 /extract 拿到 rawText + pages
        │
        ├─► 落库 parsed_json / raw_text（原有逻辑）
        │
        └─► POST /index {resume_id, pages}
                    │
                    ├─► split_pages()      按页、按段落切
                    ├─► embed_texts()      分批 64 条
                    └─► Milvus upsert      先删旧片，再插新片
""")

    h2(d, "读侧：提问 → 检索 → 拼上下文 → 生成")
    flow(d, r"""
  HR 在档案抽屉里提问
        │
        ▼
  POST /api/resumes/{id}/ask
        │  Java 限流 + 长度校验
        ▼
  Python /ask
        ├─► 问题向量化
        ├─► Milvus search(filter: resume_id == ?)   只搜这份简历
        ├─► 命中 0 条 → 直接返回提示，不调 LLM
        └─► 命中 N 条 → 拼 context → LLM → answer + sources
""")

    h2(d, "两套向量，别混")
    body(d, "项目里现在有两种向量，用途完全不同：")

    table(d, ("", "画像向量（原有）", "原文片段向量（新增）"), [
        ("存什么", "整份画像拼成的一段人话", "PDF 原文的一个段落"),
        ("粒度", "一份简历一条", "一份简历 10–25 条"),
        ("表 / 集合", "MySQL `resume_embedding`", "Milvus `resume_chunks`"),
        ("用途", "找「跟我最像的历史录用者」，做打分锚点", "回答「这人做过多高并发」"),
        ("检索方式", "全量余弦（N 只有几十）", "向量检索 + resume_id 过滤"),
    ], widths=(3.2, 6.8, 6.4))

    body(d, "两者共用 bge-m3（1024 维），但互不影响：关掉 Milvus，打分照常。", after=4)

    # ======================================================== 03
    h1(d, "03", "切片：按段落，不按字数", "切太碎丢上下文，切太长稀释精度")

    h2(d, "为什么不能按固定字数切")
    body(d, "最简单的是每 500 字切一刀。问题是它会从句子中间切断——"
            "「RocketMQ 承接轨迹上报削峰，日均 2000 / 万条消息」这样的片段，"
            "检索出来读不懂，模型也答不准。")
    body(d, "这里改成**先按空行分段，段落超长再按句号切**。段落是作者自己划的语义边界，"
            "比任何固定长度都可靠。")

    h2(d, "三档长度")
    table(d, ("常量", "值", "作用"), [
        ("`TARGET_CHARS`", "600", "一片的目标长度。多个短段合并到接近这个值"),
        ("`MAX_CHARS`", "900", "单段超过它就先切开，避免一片太长稀释检索精度"),
        ("`MIN_CHARS`", "40", "短于它的片段丢弃（页眉、页脚、孤立的姓名行）"),
    ], widths=(4.0, 2.2, 10.2))

    body(d, "合并逻辑是「能塞就塞，塞不下就换片」：")

    code_block(d, r"""
buf = ""
for para in paragraphs:
    if len(para) > MAX_CHARS:          # 超长段落单独切
        flush(buf); buf = ""
        for seg in _split_long(para):  # 按句号切
            chunks.append({"page": page_no, "text": seg})
        continue
    if len(buf) + len(para) <= TARGET_CHARS:
        buf = (buf + "\n" + para).strip() if buf else para
    else:
        flush(buf); buf = para
""", "flush 就是把 buf 追加进 chunks 并清空。")

    h2(d, "页码是切片的附带产物")
    body(d, "原来的 `extract_text` 把所有页拼成一个字符串返回，页码信息在那一步就丢了。"
            "为了标出「这段来自第几页」，它改成返回三个值：")

    code_block(d, r"""
def extract_text(stream) -> tuple[str, int, list[str]]:
    # 返回 (全文, 页数, 每页文本)
    pages_text = []
    for page in pdf.pages:
        t = page.extract_text() or ""
        pages_text.append(t)
        chunks.append(t)
    return text, page_count, pages_text
""", "Java 侧 ExtractOutcome 加了 pages 字段；实测 3 页切成 3 片（120/229/133 字），3000 字单段切成 3 片各 900 字。")

    # ======================================================== 04
    h1(d, "04", "向量库设计", "collection、索引、过滤与维度校验")

    h2(d, "collection 的五个字段")
    table(d, ("字段", "类型", "为什么需要"), [
        ("`id`", "INT64（主键）", "`resume_id * 100000 + chunk_index`，不用自增，重跑时幂等"),
        ("`resume_id`", "INT64", "检索时过滤，也是「只搜这份简历」的唯一依据"),
        ("`chunk_index`", "INT32", "片段序号，回答里标「片段 3」"),
        ("`page`", "INT32", "页码，让 HR 能翻回 PDF 核对"),
        ("`text`", "VARCHAR(4096)", "原文，检索出来直接拼进 prompt"),
        ("`vector`", "FLOAT_VECTOR(1024)", "bge-m3 的输出维度"),
    ], widths=(3.4, 4.6, 8.4))

    h2(d, "两个索引，各有各的用途")
    code_block(d, r"""
index_params.add_index(field_name="vector", index_type="AUTOINDEX", metric_type="COSINE")
# 标量索引：没有它，resume_id 过滤会退化成全量扫
index_params.add_index(field_name="resume_id", index_type="INVERTED")
""")
    body(d, "向量索引负责「找最像的几段」，标量索引负责「只在这份简历里找」。"
            "后者容易被忽略——不加的话，每次查询都会把整个 collection 扫一遍再过滤。")

    h2(d, "检索必须带 resume_id 过滤")
    code_block(d, r"""
result = client.search(
    collection_name="resume_chunks",
    data=[query_vector],
    filter=f"resume_id == {resume_id}",     # ← 这一行是数据边界
    limit=top_k,
    output_fields=["text", "page", "chunk_index"],
)
""")
    body(d, "不加这个 filter，HR 问 A 的简历会检索到 B 的项目经历——不是「答得不准」，是数据越权。"
            "向量检索不像 SQL 有表级权限，边界必须自己写在条件里。")

    h2(d, "换模型会撞维度，所以启动就校验")
    body(d, "collection 建好之后维度是固定的。如果换了 embedding 模型（比如从 1024 维换到 1536 维），"
            "写入会直接失败，或者更糟——混着算余弦得到垃圾相似度。")
    code_block(d, r"""
if c.has_collection(name):
    existing = _field_dim(c.describe_collection(name))
    if existing and existing != dim:
        raise RagUnavailable(
            f"collection {name} 的向量维度是 {existing}，当前模型输出 {dim}。"
            f"换模型后请重建该 collection"
        )
""", "宁可报错让人重建，也不要静默算出错误结果。")

    h2(d, "为什么用 Milvus 而不是 MySQL")
    body(d, "原来的画像向量存在 MySQL 的 JSON 列里，检索是全量拉出来在 Java 内存里算余弦——"
            "因为一个岗位的历史录用者只有几十人，暴力算比任何 ANN 索引都快。")
    body(d, "但原文片段不一样：一份简历 20 片，一千份简历就是 2 万条，而且查询形态是"
            "「在 2 万条里找最像的 5 条」。这正是 ANN 索引擅长的场景，也是引入 Milvus 的唯一理由。")

    # ======================================================== 05
    h1(d, "05", "写入链路", "解析成功后建索引，失败不影响解析")

    h2(d, "触发点只有一处")
    body(d, "`ExtractConsumer` 在 `markExtracted` 之后调 `indexQuietly`。"
            "没有单独的索引任务、没有 MQ 消息——因为索引失败不影响任何主流程，没必要为它加一套重试。")

    code_block(d, r"""
resumeMapper.markExtracted(resumeId, outcome.profileJson(), outcome.rawText(), ...);

// 建原文索引，给「就这份简历提问」用。失败只记日志，不影响解析结果
indexQuietly(resumeId, outcome.pages());
""")

    code_block(d, r"""
private void indexQuietly(long resumeId, List<AiClient.PageText> pages) {
    if (pages == null || pages.isEmpty()) return;
    try {
        int chunks = aiClient.index(resumeId, pages);
        log.info("原文索引完成 resumeId={} chunks={}", resumeId, chunks);
    } catch (Exception e) {
        log.warn("原文索引失败（不影响解析）resumeId={} err={}", resumeId, e.getMessage());
    }
}
""", "吞掉所有异常是有意的：索引是附加能力，不能因为它把一份好简历判失败。")

    h2(d, "覆盖写：先删后插")
    body(d, "简历可能被重新解析（换了 prompt、补了 OCR），旧片段必须清掉，否则同一段内容会有两份，"
            "检索时重复命中、浪费 context。")
    code_block(d, r"""
try:
    client.delete(name, filter=f"resume_id == {resume_id}")
except Exception:
    pass          # 首次索引时没有旧数据，delete 报错可忽略

client.insert(name, rows)
client.flush(name)     # 不 flush 的话，紧接着的检索可能看不到刚写的数据
""")

    h2(d, "分批向量化")
    body(d, "`/embed` 单次最多 64 条，一份简历 20 片一次就够；但如果以后放宽切片上限，"
            "就需要分批。这里统一走 `_embed_batched`，不让调用方关心上限。")

    h2(d, "token 成本")
    body(d, "索引一份简历 = 20 次 embedding（合并成分批后约 1 次 HTTP）。"
            "相比抽取画像那一次 LLM 调用，embedding 的成本可以忽略。真正贵的是问答时的生成调用。")

    # ======================================================== 06
    h1(d, "06", "读链路与防幻觉", "检索、拼上下文、四条硬规则")

    h2(d, "检索不到就不调 LLM")
    code_block(d, r"""
hits = rag_store.search(resume_id, query_vector, top_k)
if not hits:
    return {"answer": "这份简历还没有建立原文索引（或索引里没有可检索的内容）。...",
            "sources": []}, {"prompt": 0, "completion": 0, "total": 0}
""")
    body(d, "检索为空说明索引没建好，这时候调 LLM 只会让它凭常识编一段。直接返回提示，"
            "既省钱又不误导。")

    h2(d, "context 长什么样")
    body(d, "每个片段前面带编号、页码、相似度。编号是给模型引用用的，页码是给 HR 核对用的。")
    code_block(d, r"""
[片段 1 · 第2页 · 相似度 0.487]
工作经历 2021.05 - 至今 成都某物流科技公司 技术负责人
带 5 人小组负责运单中台……RocketMQ 承接轨迹上报削峰，日均 2000 万条消息，峰值 QPS 8000……

[片段 2 · 第3页 · 相似度 0.441]
2017.07 - 2021.04 成都某软件公司 Java开发工程师
负责 ERP 库存与采购模块，MySQL 单表 800 万行……
""")

    h2(d, "四条硬规则")
    body(d, "system prompt 里不是「请准确回答」这种软要求，而是可判定的四条：")

    table(d, ("规则", "挡什么"), [
        ("只根据给出的片段回答；没有的信息直接说「简历中没有提到」，不要推测",
         "模型用常识补全——最常见的一种幻觉"),
        ("有数字就说数字，有项目名就说项目名，不要概括成「有丰富经验」",
         "模型偷懒，把证据磨成结论，等于又退回画像摘要"),
        ("片段之间矛盾就指出矛盾，不要自己选一个",
         "简历本身前后不一致时（比如年限对不上），掩盖问题"),
        ("末尾单独一行写「依据：片段 1、片段 3」",
         "无法追溯的回答等于没有回答"),
    ], widths=(9.6, 6.8))

    h2(d, "sources 回传给前端")
    body(d, "答案之外还返回命中的片段：`chunkIndex`、`page`、`text` 前 160 字、`score`。"
            "前端在答案下方显示「依据片段：#3（第 2 页）」，HR 点开 PDF 就能核对。")
    body(d, "这是防幻觉的最后一道——模型可以编，但编的内容对不上原文，HR 一眼能看出来。")

    # ======================================================== 07
    h1(d, "07", "实测与已知问题", "三次真实问答的输出，以及还没解决的六件事")

    h2(d, "实测环境")
    table(d, ("项", "值"), [
        ("向量库", "Milvus v2.6.7（standalone + embedded etcd，命名卷持久化）"),
        ("embedding", "Ollama 本地 bge-m3，1024 维"),
        ("LLM", "DeepSeek deepseek-chat，temperature=0"),
        ("测试数据", "一份 3 页的模拟简历，切成 3 片（120 / 229 / 133 字）"),
        ("top_k", "3"),
    ], widths=(3.4, 13.0))

    h2(d, "检索结果")
    table(d, ("问题", "命中（页码 / 相似度）", "是否正确"), [
        ("这人做过多高并发吗？数据量多大？", "第 2 页 / 0.487；第 3 页 / 0.441", "正确，高并发在第 2 页"),
        ("他带过几个人？", "第 2 页 / 0.420；第 1 页 / 0.376", "正确，「5 人小组」在第 2 页"),
        ("会 Docker 吗？", "第 1 页 / 0.466；第 2 页 / 0.466", "正确，技能列表在第 1 页"),
    ], widths=(6.6, 6.4, 3.4))

    body(d, "相似度绝对值不高（0.42–0.49），这是 bge-m3 的分布特征，不影响排序。"
            "第三个问题两条并列，是因为「Docker」在技能列表里只占一个词，信号很弱——"
            "top_k=3 时两条都会进 context，模型能看到。")

    h2(d, "生成结果")
    body(d, "**问：这人做过多高并发吗？数据量多大？**", after=3)
    body(d, "答：做过。片段 1 显示：在物流科技公司任技术负责人期间，用 RocketMQ 承接轨迹上报削峰，"
            "日均 2000 万条消息，峰值 QPS 8000；Redis 缓存网点信息命中率 92%；分库分表后单表数据量"
            "从 3 亿降到 2000 万。还处理过消息积压 400 万条的故障，恢复时间从 40 分钟压到 6 分钟。"
            "片段 2 另提到 MySQL 单表 800 万行，慢查询从 1.2 秒降到 80 毫秒。", size=9.5, indent=0.5, after=3)
    body(d, "依据：片段 1、片段 2（670 tokens）", size=9, color=SUB, indent=0.5, after=8)

    body(d, "**问：他带过几个人？**", after=3)
    body(d, "答：他带过 5 人小组。依据是片段 1 写明「2021.05 - 至今 成都某物流科技公司 技术负责人，"
            "带 5 人小组负责运单中台」。片段 3 只写「参与代码评审」，未提带人数量；片段 2 无相关信息。",
         size=9.5, indent=0.5, after=3)
    body(d, "依据：片段 1（597 tokens）", size=9, color=SUB, indent=0.5, after=8)

    body(d, "**问：他拿过什么奖？**（简历里根本没有）", after=3)
    body(d, "答：简历中没有提到他拿过什么奖。三个片段分别只包含教育背景、技能、工作经历和自我评价，"
            "均无获奖记录。", size=9.5, indent=0.5, after=3)
    body(d, "依据：片段 1、片段 2、片段 3（565 tokens）", size=9, color=SUB, indent=0.5, after=8)

    body(d, "第三问是关键：它没有编一个「曾获公司优秀员工」，而是明确说没有，还说明了自己查过哪些片段。"
            "这正是 system prompt 第一条规则在起作用。")

    h2(d, "已知问题")
    body(d, "**① 单机 Milvus，没有高可用。** standalone + embedded etcd + local storage，"
            "数据全在一个卷里，挂了就全挂。只适合开发/演示，不能当生产方案写进简历。", after=5)
    body(d, "**② 没有 rerank。** 检索直接取向量 Top-K，没有第二阶段的重排模型。"
            "问题短、片段多的时候，前 3 条可能混入不相关段落。加一个 bge-reranker 能明显改善，但要再多一次模型调用。", after=5)
    body(d, "**③ 切片没有 overlap。** 相邻片段不重叠，一句话正好跨段落时，两边都不完整。"
            "当前按段落切已经缓解了一部分，但不是根治。", after=5)
    body(d, "**④ 没有 OCR。** 扫描件仍然在 `/extract` 那一步就被判 2001，根本走不到索引。"
            "要让扫描件也能问答，得先补 OCR。", after=5)
    body(d, "**⑤ 隐私。** 原文片段会发给第三方 LLM（DeepSeek）。简历里可能有身份证号、住址、"
            "家庭成员。现在没做脱敏，合规上有风险。", after=5)
    body(d, "**⑥ 索引不会随简历删除而清理。** 现在没有删除简历的接口，所以没暴露；"
            "一旦加了删除，要记得同时调 `delete_resume`，否则 Milvus 里会留下孤儿片段。", after=8)

    h2(d, "和主链路的关系")
    body(d, "把这条链路去掉，上传、解析、打分、看板、Agent 全部照常——它只影响「问这份简历」这个入口。"
            "这也是为什么索引失败只记 warn，不重试、不进死信队列。")
    body(d, "成本上：索引一份简历约一次 embedding HTTP；一次问答 = 一次 embedding + 一次 LLM 调用"
            "（实测 565–670 tokens）。所以问答接口复用了 Agent 的限流器，按用户计额度。")

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    d.save(OUT)
    print("saved:", OUT)


if __name__ == "__main__":
    build()
