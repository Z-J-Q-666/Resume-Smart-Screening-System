# -*- coding: utf-8 -*-
"""生成《模块实现详解》DOCX。

定位：不逐行贴代码，讲清每个模块
    ① 它是什么（在链路上的位置、边界）
    ② 怎么实现的（步骤、关键数据结构、状态流转）
    ③ 为什么这么做（替代方案与取舍）
    ④ 还有什么问题（已知缺口、代价、改进方向）

关键代码只做「证据」用——贴 5-15 行说明一个决策，不整段复制。
前端不进实现章节，只在最后一章讲接口契约与对接方式。
"""

import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ROOT = r"C:/Users/ZJQ/Desktop/我的/我的代码/简历智能筛选系统"
OUT = ROOT + "/docs/模块实现详解.docx"

INK = RGBColor(0x1F, 0x29, 0x37)
SUB = RGBColor(0x6B, 0x72, 0x80)
NOTE = RGBColor(0x4A, 0x55, 0x66)
ACCENT = RGBColor(0x2F, 0x6B, 0xFF)
CODE = RGBColor(0x2B, 0x33, 0x42)
WARN = RGBColor(0xA5, 0x4B, 0x1E)
SANS = "微软雅黑"
SERIF = "宋体"
MONO = "Consolas"


# ============================================================ 基础样式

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


def para(doc, before=0, after=6, line=1.5, indent=0, align=None):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line
    if indent:
        pf.left_indent = Cm(indent)
    if align is not None:
        p.alignment = align
    return p


def add_rich(p, text, size=10.5, bold=False, color=INK):
    """支持 `代码`（等宽）和 **重点**（加粗）两种轻量标记。"""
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


def chapter(doc, num, title, subtitle=""):
    # 用 page_break_before 而不是 add_page_break：章末刚好占满一页时不会多出空白页
    p = para(doc, 0, 2, 1.2)
    p.paragraph_format.page_break_before = True
    r1 = p.add_run(f"{num}")
    run_font(r1, SANS, SANS, 24, True, RGBColor(0xD5, 0xDE, 0xEC))
    p2 = para(doc, 0, 4 if subtitle else 10, 1.2)
    add_rich(p2, title, 17, True, INK)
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
    p = para(doc, 16, 5, 1.3)
    p.paragraph_format.keep_with_next = True
    add_rich(p, text, 12, True, RGBColor(0x0C, 0x44, 0x7C))
    return p


def h3(doc, text):
    p = para(doc, 10, 3, 1.35)
    p.paragraph_format.keep_with_next = True
    add_rich(p, text, 10.5, True, INK)
    return p


def shade(p, fill="F4F6F9"):
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    pPr.append(shd)


def bullets(doc, items, size=10):
    for it in items:
        p = para(doc, 0, 3, 1.5, indent=0.7)
        p.paragraph_format.first_line_indent = Cm(-0.45)
        r1 = p.add_run("· ")
        run_font(r1, SERIF, SERIF, size, False, SUB)
        add_rich(p, it, size, False, INK)


def flow(doc, text):
    """ASCII 流程图。整块 keep_with_next，避免跨页被劈开。"""
    lines = text.strip("\n").splitlines()
    for i, ln in enumerate(lines):
        p = para(doc, 0, 0, 1.18, indent=0.4)
        if i < len(lines) - 1:
            p.paragraph_format.keep_with_next = True
        r = p.add_run(ln if ln.strip() else " ")
        run_font(r, MONO, MONO, 8, False, RGBColor(0x2F, 0x4A, 0x6B))
        shade(p, "F7F9FC")
    para(doc, 0, 9, 1.0)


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


def table(doc, headers, rows, widths=(3.0, 6.0, 7.4), font=9):
    # 统一缩放到页面可用宽度（16.4cm），避免 4 列表格溢出右边界
    total_w = 16.4
    s = total_w / sum(widths)
    widths = [w * s for w in widths]

    t = doc.add_table(rows=1, cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    t.autofit = False
    t.style = "Table Grid"

    # 固定布局 + 显式列宽，否则 Word 会按内容重算，列宽设置被忽略
    tbl = t._tbl
    tblPr = tbl.tblPr
    total = sum(widths)
    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:w"), str(int(total * 567)))
    tblW.set(qn("w:type"), "dxa")
    tblPr.append(tblW)
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblPr.append(layout)

    hdr = t.rows[0].cells
    for i, h in enumerate(headers):
        p = hdr[i].paragraphs[0]
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        add_rich(p, h, font, True, RGBColor(0x1B, 0x35, 0x5E))
        tcPr = hdr[i]._tc.get_or_add_tcPr()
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

    # 边框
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


def kv(doc, label, text):
    p = para(doc, 0, 2, 1.45, indent=0.35)
    p.paragraph_format.first_line_indent = Cm(-0.9)
    r1 = p.add_run(f"{label}　")
    run_font(r1, SANS, SANS, 8.5, True, SUB)
    add_rich(p, text, 9.3, False, INK)


# ============================================================ 内容容器

DOCS = []


# ============================================================ 渲染

def render():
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
    r = p.add_run("模块实现详解")
    run_font(r, SANS, SANS, 28, True, INK)
    p = para(d, 0, 6, 1.4)
    r = p.add_run("后端 · AI 服务 · 前端对接")
    run_font(r, SANS, SANS, 12, False, SUB)
    p = para(d, 0, 20, 1.4)
    r = p.add_run("讲清每个模块是什么、怎么实现、为什么这么做、还剩什么问题")
    run_font(r, SERIF, SERIF, 10.5, False, SUB)

    body(d, "怎么读这份文档", size=11, bold=True, before=8, after=6)
    body(d, "全书按业务链路分章，不按包目录分。每章结构一致，四段：", size=9.5, after=4)
    body(d, "① **它是什么** —— 这个模块交付什么、边界在哪、由哪些类组成；", size=9.5, indent=0.4, after=3)
    body(d, "② **怎么实现的** —— 按执行顺序走一遍，标出关键数据结构与状态变化；", size=9.5, indent=0.4, after=3)
    body(d, "③ **为什么这么实现** —— 每个反直觉的设计给一个「不这么做会怎样」；", size=9.5, indent=0.4, after=3)
    body(d, "④ **还有什么问题** —— 已知缺口，每条给出现象、原因、代价和解法。", size=9.5, indent=0.4, after=8)
    body(d, "代码只作证据用：一处贴 5–15 行，说明一个决策，不整段复制。想要逐行注释，"
            "看《Service 层代码逐行注释》和《模块化代码解读》两份。", size=9.5, after=6)
    body(d, "前端不进实现章节。它不是这份文档的对象，只在最后一章讲清「前端通过什么接口、"
            "拿什么形状的数据、怎么处理各种状态」。", size=9.5, after=6)

    p = para(d, 26, 4, 1.2)
    r = p.add_run("全书 17 章 · 后端 13 · AI 服务 1 · 前端与部署 3")
    run_font(r, SANS, SANS, 9, False, SUB)

    # ---------------- 目录
    d.add_page_break()
    body(d, "目　录", size=16, bold=True, after=14)
    for i, item in enumerate(DOCS, start=1):
        p = para(d, 0, 2, 1.3, indent=0.0)
        r1 = p.add_run(f"{i:02d}　")
        run_font(r1, MONO, MONO, 9.5, False, RGBColor(0xA0, 0xAA, 0xB8))
        add_rich(p, item["title"], 11, True, INK)
        if item.get("subtitle"):
            p2 = para(d, 0, 4, 1.25, indent=0.85)
            add_rich(p2, item["subtitle"], 9, False, SUB)

    # ---------------- 正文
    for i, item in enumerate(DOCS, start=1):
        chapter(d, f"{i:02d}", item["title"], item.get("subtitle", ""))

        if item.get("what"):
            h2(d, "它是什么")
            for seg in item["what"]:
                body(d, seg, after=6)

        if item.get("parts"):
            table(d, item.get("parts_head", ("类 / 文件", "在模块里的职责", "被谁使用")),
                  item["parts"], widths=item.get("parts_widths", (3.4, 7.4, 5.6)))

        if item.get("how"):
            h2(d, "怎么实现的")
            for s in item["how"]:
                h3(d, s["title"])
                if s.get("text"):
                    body(d, s["text"], after=5)
                if s.get("code"):
                    code_block(d, s["code"], s.get("caption", ""))
                if s.get("flow"):
                    flow(d, s["flow"])
                if s.get("bullets"):
                    bullets(d, s["bullets"])
                if s.get("table"):
                    table(d, *s["table"])

        if item.get("why"):
            h2(d, "为什么这么实现")
            for s in item["why"]:
                h3(d, s["title"])
                body(d, s["text"], after=5)
                if s.get("code"):
                    code_block(d, s["code"], s.get("caption", ""))

        if item.get("issues"):
            h2(d, "还有什么问题")
            for k, s in enumerate(item["issues"], start=1):
                h3(d, f"问题 {k}　{s['title']}")
                body(d, s["text"], after=5)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    d.save(OUT)
    print("saved:", OUT, "| chapters:", len(DOCS))


if __name__ == "__main__":
    # 必须用 -c 方式运行，让 gen_impl_notes 只被加载一次（见 docs/scripts/build_impl.sh）
    print("请用：python -c \"import gen_impl_content; import gen_impl_notes; gen_impl_notes.render()\"")
