# -*- coding: utf-8 -*-
"""生成《Service 层代码逐行注释》DOCX。

设计原则只有一条：读者不应该在任何一行代码前停下。
每一行有效代码下面，紧跟一句「这行在做什么」；每个方法开头，先说清它干什么、谁调用、输入输出是什么。
不讲设计哲学，不讲面试话术。

代码从源文件按行号读取（见 code_line），说明写在 NOTES 里，两者靠行号对齐。
改代码后重跑本脚本即可；行号变了需要同步改 NOTES 的键。
"""

import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

SRC = r"C:/Users/ZJQ/Desktop/我的/我的代码/简历智能筛选系统/backend/src/main/java/com/resume/screening/service"
OUT = r"C:/Users/ZJQ/Desktop/我的/我的代码/简历智能筛选系统/docs/Service层代码逐行注释.docx"

INK = RGBColor(0x1F, 0x29, 0x37)
SUB = RGBColor(0x6B, 0x72, 0x80)
NOTE = RGBColor(0x4A, 0x55, 0x66)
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


def body(doc, text, size=10.5, color=INK, bold=False, before=0, after=6, indent=0, line=1.5):
    p = para(doc, before, after, line, indent=indent)
    r = p.add_run(text)
    run_font(r, SERIF, SERIF, size, bold, color)
    return p


def chapter(doc, num, title, subtitle=""):
    doc.add_page_break()
    p = para(doc, 0, 2, 1.2)
    r1 = p.add_run(f"{num}")
    run_font(r1, SANS, SANS, 22, True, RGBColor(0xD5, 0xDE, 0xEC))
    p2 = para(doc, 0, 4 if subtitle else 10, 1.2)
    r2 = p2.add_run(title)
    run_font(r2, SANS, SANS, 17, True, INK)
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
    r = p.add_run(text)
    run_font(r, SANS, SANS, 11.5, True, RGBColor(0x0C, 0x44, 0x7C))
    return p


def shade(p, fill="F4F6F9"):
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    pPr.append(shd)


def code_line(doc, lineno, text, comment=False):
    """渲染一行带行号的代码。行号与源文件一致。comment=True 表示这是源码自带的注释。"""
    p = para(doc, 2, 0, 1.25, indent=0.2)
    r = p.add_run(f"{lineno:>4}  {text}".replace("\t", "    "))
    if comment:
        run_font(r, MONO, MONO, 8, False, RGBColor(0x93, 0x9D, 0xAC))
        r.italic = True
        shade(p, "FAFBFD")
    else:
        run_font(r, MONO, MONO, 8, False, CODE)
        shade(p)
    return p


def note_line(doc, text):
    """代码行下面的一句说明。"""
    p = para(doc, 0, 4, 1.3, indent=1.0)
    p.paragraph_format.first_line_indent = Cm(-0.35)
    r1 = p.add_run("→ ")
    run_font(r1, SERIF, SERIF, 8.5, False, RGBColor(0xA0, 0xAA, 0xB8))
    r2 = p.add_run(text)
    run_font(r2, SERIF, SERIF, 8.5, False, NOTE)


def method_meta(doc, what, called_by, inputs, outputs, fails=None):
    rows = [("做什么", what), ("谁调用", called_by), ("输入", inputs), ("输出", outputs)]
    if fails:
        rows.append(("出错", fails))
    for k, v in rows:
        p = para(doc, 0, 2, 1.4, indent=0.4)
        p.paragraph_format.first_line_indent = Cm(-0.9)
        r1 = p.add_run(f"{k}　")
        run_font(r1, SANS, SANS, 8.5, True, SUB)
        r2 = p.add_run(v)
        run_font(r2, SERIF, SERIF, 9, False, INK)
    para(doc, 0, 4, 1.0)


def render_method(doc, fname, m):
    h2(doc, m["name"])
    method_meta(doc, m["what"], m["called_by"], m["inputs"], m["outputs"], m.get("fails"))

    path = os.path.join(SRC, fname)
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()

    notes = m["lines"]
    start, end = m["range"]
    for i in range(start - 1, min(end, len(lines))):
        raw = lines[i]
        lineno = i + 1
        stripped = raw.strip()
        # 空行、单独的大括号不解释——解释了反而是噪音
        if not stripped or stripped in ("}", "{", "});", "},"):
            continue
        is_comment = stripped.startswith(("//", "/*", "*"))
        code_line(doc, lineno, raw, comment=is_comment)
        if not is_comment and lineno in notes:
            note_line(doc, notes[lineno])


def render_class(doc, idx, ch):
    chapter(doc, str(idx), ch["title"], ch["subtitle"])
    body(doc, ch["intro"], after=8)
    if ch.get("fields"):
        body(doc, "这个类里的字段（成员变量）：", size=10, bold=True, after=3)
        for name, desc in ch["fields"]:
            p = para(doc, 0, 3, 1.5, indent=0.6)
            p.paragraph_format.first_line_indent = Cm(-0.4)
            r1 = p.add_run("· ")
            run_font(r1, SERIF, SERIF, 9.5, False, SUB)
            r2 = p.add_run(name)
            run_font(r2, MONO, MONO, 9, False, CODE)
            r3 = p.add_run("　" + desc)
            run_font(r3, SERIF, SERIF, 9.5, False, INK)
        para(doc, 0, 6, 1.0)
    for m in ch["methods"]:
        render_method(doc, ch["file"], m)


# ============================================================ 文档骨架
doc = Document()
sec = doc.sections[0]
sec.page_width = Cm(21.0)
sec.page_height = Cm(29.7)
sec.top_margin = Cm(2.0)
sec.bottom_margin = Cm(1.8)
sec.left_margin = Cm(2.2)
sec.right_margin = Cm(2.2)

normal = doc.styles["Normal"]
normal.font.name = SERIF
normal.font.size = Pt(10.5)
normal.element.rPr.rFonts.set(qn("w:eastAsia"), SERIF)

# 页脚页码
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

# ============================================================ 封面
for _ in range(4):
    para(doc, 0, 8, 1.0)
p = para(doc, 0, 4, 1.2)
r = p.add_run("简历智能筛选系统")
run_font(r, SANS, SANS, 13, False, ACCENT)
p = para(doc, 0, 6, 1.15)
r = p.add_run("Service 层代码逐行注释")
run_font(r, SANS, SANS, 28, True, INK)
p = para(doc, 0, 20, 1.4)
r = p.add_run("每一行代码在做什么 · 每个方法干什么 · 谁调用它")
run_font(r, SANS, SANS, 12, False, SUB)

body(doc, "怎么读这份文档", size=11, bold=True, before=10, after=6)
body(doc, "灰色底的等宽行是源码，左侧数字是源文件行号，可以直接对着 IDE 找。"
          "每行下面的「→」就是这行的意思，不用往前翻。", size=9.5)
body(doc, "每个方法开头有四个固定项：做什么、谁调用、输入、输出（有异常时多一项「出错」）。", size=9.5)
body(doc, "括号里的「JDK」「MyBatis-Plus」「Lombok」表示这个方法是谁提供的——"
          "标「JDK」的查 Java 文档，标框架的查框架文档，没标的都是项目自己写的。", size=9.5)
body(doc, "浅灰斜体的行是源码里本来就有的注释，作者已经写清楚了，不再重复解释。"
          "空行、单独的右大括号也不解释——那是噪音不是信息。", size=9.5, after=10)

# ============================================================ 内容
CLASSES = []

# ---------------------------------------------------------------- 1 StorageService
CLASSES.append({
    "order": 1,
    "file": "StorageService.java",
    "title": "StorageService",
    "subtitle": "84 行 · 只管一件事：文件写到哪、怎么读回来",
    "intro": "整个类只做文件存取，不碰数据库、不碰业务。"
             "上传时给它一串字节和一个文件名，它把字节写进磁盘，返回一个相对路径；"
             "读文件时给它相对路径，它把字节读回来。换 OSS 只需要改这一个类。",
    "fields": [
        ("DAY", "日期格式化器，把日期变成 2026/11/26 这种目录格式，全类共用一份。"),
        ("root", "上传根目录的绝对路径。构造时算一次，之后所有路径都基于它。"),
    ],
    "methods": [
        {
            "name": "StorageService(AppProperties props)　构造方法",
            "range": (27, 35),
            "what": "确定上传根目录，并确保这个目录存在。目录建不出来就让启动失败，不要带病运行。",
            "called_by": "Spring 启动时自动调用，不需要手动 new",
            "inputs": "props —— 配置类，里面装着 application.yml 的 app.upload-dir",
            "outputs": "无（构造方法不返回值），但会把 root 字段填好",
            "fails": "目录建不出来 → IllegalStateException，应用启动中断",
            "lines": {
                27: "构造方法。Spring 创建这个 Bean 时自动调用，把配置对象传进来。",
                28: "三步：从配置读目录 → 转成绝对路径 → normalize 去掉路径里的 . 和 ..，防止后面越界判断被绕。",
                29: "开始 try，因为创建目录可能失败（没权限、磁盘只读）。",
                30: "创建目录（JDK）。目录已存在不会报错；父目录不存在会一起创建。",
                31: "打一行启动日志。以后排查「文件到底存哪了」先看这行。",
                32: "捕获 IO 异常。",
                33: "目录都建不出来，后面所有上传都会失败，所以直接抛异常让应用起不来——比带病运行好排查。",
                34: "try 结束。",
                35: "构造方法结束。",
            },
        },
        {
            "name": "save(byte[] bytes, String originalName)",
            "range": (38, 50),
            "what": "把文件字节写到磁盘，返回一个相对路径。文件名由服务端生成，不用用户传的名字。",
            "called_by": "ResumeService.storeAndEnqueue（HR 上传和官网投递两条路都会走到）",
            "inputs": "bytes 文件内容；originalName 原始文件名，只用来取扩展名",
            "outputs": "String 相对路径，形如 2026/11/26/3f2a9c1e.pdf。数据库里存的是这个，不是绝对路径",
            "fails": "磁盘满、没写权限 → IllegalStateException",
            "lines": {
                38: "公开方法。参数是文件字节和原始文件名，返回相对路径字符串。",
                39: "取今天日期，格式化成 2026/11/26，当作子目录。按日期分目录，避免几十万个文件堆在一个文件夹里。",
                40: "从原始文件名里取扩展名。内部只认 .pdf，其他一律改写成 .pdf。",
                41: "拼出相对路径：日期目录 + 32 位随机串 + 扩展名。用 UUID 而不是原文件名，避免重名覆盖，也避免用户传 ../../etc/passwd 这种恶意文件名。",
                42: "把相对路径转成绝对路径，同时做越界检查（见下面的 resolve 方法）。",
                43: "开始 try，因为写文件可能失败。",
                44: "创建日期目录，比如 uploads/2026/11/26/。",
                45: "把字节写进文件（JDK）。文件不存在会创建，存在会覆盖——但文件名是 UUID，不会撞。",
                46: "返回相对路径。注意返回的不是 target，绝对路径不能落库，换机器就失效。",
                47: "捕获 IO 异常。",
                48: "写不进去就抛异常。上层会把它转成 500，用户看到「上传失败」。",
                49: "try 结束。",
                50: "方法结束。",
            },
        },
        {
            "name": "read(String relativePath)",
            "range": (52, 58),
            "what": "按相对路径把文件字节读回来。AI 服务解析 PDF 时就是调它拿内容。",
            "called_by": "ExtractConsumer（MQ 消费者，解析简历时读文件）",
            "inputs": "relativePath —— 数据库里存的相对路径",
            "outputs": "byte[] 文件全部字节",
            "fails": "文件不存在或读不了 → IllegalStateException",
            "lines": {
                52: "公开方法。传入相对路径，返回文件字节。",
                53: "开始 try。",
                54: "三步合一：resolve 转绝对路径并做越界检查 → Files.readAllBytes 一次读完（JDK）。",
                55: "捕获 IO 异常。",
                56: "读不到就抛异常。调用方会把这个简历标记成解析失败。",
                57: "try 结束。",
                58: "方法结束。",
            },
        },
        {
            "name": "exists(String relativePath)",
            "range": (60, 62),
            "what": "判断一个文件还在不在。用于下载前检查，避免给用户一个 404。",
            "called_by": "ResumeService（下载简历原件前先判断）",
            "inputs": "relativePath —— 相对路径",
            "outputs": "boolean，true 表示文件存在",
            "lines": {
                60: "公开方法。返回布尔值。",
                61: "resolve 做越界检查，Files.exists 判断存在性（JDK）。",
                62: "方法结束。",
            },
        },
        {
            "name": "resolve(String relativePath)",
            "range": (65, 71),
            "what": "把相对路径拼到根目录下，并检查结果有没有跑到根目录外面去——防 ../ 目录穿越。",
            "called_by": "save / read / exists 三个方法都调它",
            "inputs": "relativePath —— 相对路径，可能来自数据库，也可能来自请求参数",
            "outputs": "Path 绝对路径",
            "fails": "路径跑出根目录 → SecurityException",
            "lines": {
                65: "公开方法。这是整个类的安全闸门。",
                66: "root.resolve 拼接路径，normalize 把 a/../b 这种写法化简，否则 ../ 能绕过检查。",
                67: "关键判断：结果必须以 root 开头。startsWith 是按路径段比较，不是按字符串前缀，不会把 /data/upload-evil 误判成 /data/upload 的子目录。",
                68: "不在根目录下，说明有人在尝试穿越，直接拒绝。",
                69: "返回校验通过的绝对路径。",
                70: "方法结束。",
                71: "方法结束。",
            },
        },
        {
            "name": "extensionOf(String name)",
            "range": (73, 83),
            "what": "从文件名里取扩展名，并且只允许 .pdf。取不到或不是 pdf，一律返回 .pdf。",
            "called_by": "save 方法",
            "inputs": "name —— 用户上传时的原始文件名，可能是 null、可能没有扩展名",
            "outputs": "String 扩展名，带点，固定是 \".pdf\"",
            "lines": {
                73: "私有方法，只在本类用。",
                74: "文件名为 null，兜底返回 .pdf。",
                75: "返回 .pdf。",
                76: "方法结束。",
                77: "找最后一个点的位置。用 lastIndexOf 是因为文件名可能叫 a.b.c.pdf。",
                78: "没有点，说明没扩展名，按 .pdf 处理。",
                79: "返回 .pdf。",
                80: "方法结束。",
                81: "从最后一个点截到末尾，转小写——这样 .PDF 和 .pdf 都认。",
                82: "正则校验：只有 .pdf 才原样返回，其他（.exe、.docx）一律改写成 .pdf。这是白名单，不是黑名单。",
                83: "方法结束。",
            },
        },
    ],
})

# ---------------------------------------------------------------- 2 AiStatsService
CLASSES.append({
    "order": 4,
    "file": "AiStatsService.java",
    "title": "AiStatsService",
    "subtitle": "102 行 · AI 调了多少次、花了多少钱、缓存命中多少",
    "intro": "后台有个接口要展示「AI 调用统计」。这个类负责把 ai_call_log 表里的原始记录"
             "汇总成前端能直接显示的十几个数字：总次数、抽取次数、匹配次数、token 数、平均耗时、费用。"
             "统计查询失败时返回全 0，不让接口报 500。",
    "fields": [
        ("aiCallLogMapper", "查 ai_call_log 表的 Mapper，里面的 selectTaskStats 是手写 SQL。"),
        ("props", "配置类，用来读 token 单价（app.ai.price-*）。"),
    ],
    "methods": [
        {
            "name": "summary(int days)",
            "range": (28, 84),
            "what": "统计最近 days 天的 AI 调用情况，算出次数、token、平均耗时、命中率、费用。",
            "called_by": "StatsController（GET /api/stats/ai）",
            "inputs": "days —— 统计窗口天数，前端可以传 7、30",
            "outputs": "Views.AiStatsView，一个 record，装着 10 个统计值和 1 句说明",
            "fails": "SQL 查询异常 → 不抛，返回全 0 的结果",
            "lines": {
                28: "公开方法。传入天数，返回统计结果。",
                29: "把天数夹在 1 到 365 之间。前端传 0 或 99999 都不会让 SQL 扫全表。",
                30: "算出统计起点：当前时间往前推 window 天。",
                32: "先声明变量，因为要在 try 里赋值。",
                33: "开始 try——统计查询可能因为表被锁、连接池耗尽而失败。",
                34: "调 Mapper 里的手写 SQL：按 task 分组，一次查出所有汇总值（见 AiCallLogMapper.selectTaskStats）。",
                35: "捕获任何异常。",
                37: "只记警告，不往上抛。",
                38: "返回全 0 的结果，前端显示 0 而不是报错页。",
                39: "catch 结束。",
                41: "简历抽取的调用次数。",
                42: "岗位匹配的调用次数。",
                43: "匹配时命中缓存、没真正调模型的次数。",
                44: "输入 token 总数。",
                45: "输出 token 总数。",
                46: "耗时加权和。注意是「和」，最后才除以总次数。",
                48: "遍历结果。每个 task（EXTRACT / MATCH）一行。",
                49: "这一行的调用次数，null 当 0。",
                50: "这一行的输入 token，null 当 0。",
                51: "这一行的输出 token，null 当 0。",
                52: "这一行的平均耗时。SQL 里 AVG 可能返回 null，先兜住。",
                54: "累加输入 token。",
                55: "累加输出 token。",
                57: "均值 × 次数 = 该 task 的耗时总量。两个 task 的均值不能直接相加。",
                59: "这一行是简历抽取吗？equalsIgnoreCase 忽略大小写。",
                60: "是，计入抽取次数。",
                61: "否则是岗位匹配吗？",
                62: "是，计入匹配次数。",
                63: "缓存命中数只在匹配时统计——抽取没有缓存这回事。",
                64: "if 结束。",
                67: "总调用次数。",
                68: "加权平均耗时 = 总耗时 ÷ 总次数。总次数为 0 时返回 0，避免除以 0。",
                69: "缓存命中率 = 命中数 ÷ 匹配次数。分母是匹配次数，不是总次数。",
                71: "从配置读输入单价（元 / 百万 token）。",
                72: "从配置读输出单价。",
                73: "输入费用：token 数 ÷ 100 万 × 单价。",
                74: "加上输出费用，得到总费用。",
                76: "构造返回对象（record 的构造器）。",
                77: "四个计数值：总次数、抽取、匹配、缓存命中。",
                78: "命中率保留 4 位小数。rateOrZero 把 NaN 变成 0。",
                79: "输入 token、输出 token、两者之和。",
                80: "平均耗时保留 1 位，费用保留 4 位。",
                81: "说明文字：告诉前端这个费用是按什么单价算的。",
                82: "把两个单价填进说明文字。",
                83: "构造器结束。",
                84: "方法结束。",
            },
        },
        {
            "name": "empty()",
            "range": (86, 88),
            "what": "造一个全 0 的统计结果，用于查询失败时的兜底。",
            "called_by": "summary 方法",
            "inputs": "无",
            "outputs": "Views.AiStatsView，所有数字都是 0",
            "lines": {
                86: "私有方法。",
                87: "10 个 0，最后一个参数是说明文字。字段顺序见 Views.AiStatsView 的定义。",
                88: "方法结束。",
            },
        },
        {
            "name": "nz(Long v)",
            "range": (90, 92),
            "what": "Long 转 long，null 当 0。数据库的 SUM/COUNT 可能返回 null。",
            "called_by": "summary 方法里多次调用",
            "inputs": "v —— 可能为 null 的 Long",
            "outputs": "long，null 时是 0",
            "lines": {
                90: "私有静态方法。静态表示不依赖对象状态，直接用类名调。",
                91: "三元表达式：null 返回 0，否则自动拆箱成 long。",
                92: "方法结束。",
            },
        },
        {
            "name": "rateOrZero(double v)",
            "range": (94, 96),
            "what": "把 NaN 和无穷大变成 0。除以 0 会产生这两个值，直接返回给前端会变成 null 或报错。",
            "called_by": "summary 方法算命中率时",
            "inputs": "v —— 可能非有限的 double",
            "outputs": "有限的 double",
            "lines": {
                94: "私有静态方法。",
                95: "Double.isFinite 同时排除 NaN 和 ±Infinity。",
                96: "方法结束。",
            },
        },
        {
            "name": "round(double v, int scale)",
            "range": (98, 101),
            "what": "保留指定小数位数。JDK 没有现成的 round(double, int)，自己算。",
            "called_by": "summary 方法算命中率、耗时、费用时",
            "inputs": "v 原值；scale 要保留几位小数",
            "outputs": "四舍五入后的 double",
            "lines": {
                98: "私有静态方法。",
                99: "10 的 scale 次方。比如 scale=4 就是 10000。",
                100: "先乘 10000，四舍五入成整数，再除回去。Math.round 返回 long。",
                101: "方法结束。",
            },
        },
    ],
})

# ---------------------------------------------------------------- 3 AuthService
CLASSES.append({
    "order": 5,
    "file": "AuthService.java",
    "title": "AuthService",
    "subtitle": "110 行 · 登录、改密码、取当前用户",
    "intro": "三个方法：登录换 token、改密码（顺带作废所有旧 token）、按用户名取用户信息。"
             "密码用 BCrypt 存，token 用 JWT 签发。",
    "fields": [
        ("DUMMY_HASH", "一个固定的合法 BCrypt 哈希。用户不存在时拿它空跑一次校验，让耗时和「密码错」接近。"),
        ("userMapper", "查 sys_user 表。"),
        ("passwordEncoder", "Spring Security 的密码工具：encode 加密、matches 校验。"),
        ("jwtService", "项目自己的 JWT 工具：issue 签发、ttl 取有效期。"),
    ],
    "methods": [
        {
            "name": "login(String username, String password)",
            "range": (36, 70),
            "what": "校验用户名和密码，成功则签发 JWT，返回 token 和用户信息。",
            "called_by": "AuthController（POST /api/auth/login）",
            "inputs": "username 用户名；password 明文密码",
            "outputs": "AuthDtos.LoginResponse：token、类型、有效期秒数、用户信息",
            "fails": "用户不存在或密码错 → 401 / 1402；账号禁用 → 403",
            "lines": {
                36: "公开方法。",
                37: "按用户名查一条记录。selectOne 是 MyBatis-Plus 的通用方法。",
                38: "构造查询条件 WHERE username = ?。用方法引用，不写字符串列名，改字段名时编译期就能发现。",
                42: "校验明文密码和哈希是否匹配。注意下面传的哈希可能是假的。",
                43: "用户不存在时传 DUMMY_HASH，让这次 BCrypt 计算真的跑一遍。两条路径耗时接近，攻击者没法靠响应时间判断账号是否存在。",
                44: "用户不存在，或者密码不对。两种情况合并成一个判断。",
                45: "抛统一异常，返回「用户名或密码错误」。不告诉对方是哪一种，防止枚举账号。",
                46: "if 结束。",
                48: "账号状态不是 1（启用）。",
                49: "这里可以明说「已禁用」，因为密码已经验证通过了，对方就是本人。",
                50: "if 结束。",
                52: "取 token 版本号，null 当 0——升级前的老数据没有这一列。",
                53: "签发 JWT：把用户名、角色、版本号写进 token。",
                56: "开始 try——登录时间写不进去不该影响登录。",
                57: "更新用户表。第一个参数传 null，表示「用后面的 wrapper 构造更新语句」。",
                58: "条件 WHERE id = ?。",
                59: "要改的字段：last_login_at = 现在。",
                60: "捕获异常。",
                61: "只记警告。",
                62: "catch 结束。",
                64: "审计日志：谁在什么时候登录了。",
                65: "构造返回对象（record）。",
                66: "token 本身。",
                67: "token 类型，前端拼成 Authorization: Bearer xxx。",
                68: "有效期秒数。Duration 转秒，前端可以据此提前刷新。",
                69: "用户信息：用户名、显示名、角色。密码哈希绝不能出现在这里。",
                70: "方法结束。",
            },
        },
        {
            "name": "changePassword(String username, String oldPassword, String newPassword)",
            "range": (80, 99),
            "what": "校验旧密码，改成正新密码，并把 token_version 加 1——所有已签发的 token 立即失效。",
            "called_by": "AuthController（PUT /api/auth/password）",
            "inputs": "username 当前用户；oldPassword 原密码；newPassword 新密码",
            "outputs": "无返回值。成功即生效",
            "fails": "用户不存在/禁用 → 401；原密码错 → 1411；新旧相同 → 400",
            "lines": {
                80: "公开方法。无返回值，失败靠异常表达。@Transactional 在方法上面，保证两步更新要么都成要么都不成。",
                81: "按用户名查用户。",
                82: "查询条件 WHERE username = ?。",
                83: "用户不存在，或者账号已禁用。",
                84: "按未登录处理，前端收到 401 会跳登录页。",
                85: "if 结束。",
                86: "原密码校验：明文 oldPassword 和库里的哈希比对。",
                87: "不匹配就抛 1411，前端提示「原密码不正确」。",
                88: "if 结束。",
                89: "新密码和原密码相同吗？也是用 matches 比。",
                90: "相同就拒绝。否则「改密码」等于没改，用户还以为自己换了。",
                91: "if 结束。",
                93: "执行更新。",
                94: "条件 WHERE id = ?。",
                95: "把新密码加密后写入。每次 encode 结果都不同（随机盐），但都能被 matches 校验。",
                96: "版本号 +1。这是 SQL 自增，不是先读再写——避免并发下两个请求读到同一个版本号。",
                98: "审计日志。",
                99: "方法结束。",
            },
        },
        {
            "name": "me(String username)",
            "range": (101, 109),
            "what": "按 token 里的用户名，返回最新的用户信息。前端刷新页面时用它确认登录态还有效。",
            "called_by": "AuthController（GET /api/auth/me）",
            "inputs": "username —— 从 JWT 里取出来的，不是前端传的",
            "outputs": "AuthDtos.UserView：用户名、显示名、角色",
            "fails": "用户被删或禁用 → 401",
            "lines": {
                101: "公开方法。",
                102: "查用户。",
                103: "查询条件 WHERE username = ?。",
                104: "token 还没过期，但账号已经被删或被禁用。",
                106: "按未登录处理。前端收到 401 会清掉本地 token、回登录页。",
                107: "if 结束。",
                108: "返回最新的用户信息。角色可能已经变了，所以每次都要查库，不能信 token 里的旧值。",
                109: "方法结束。",
            },
        },
    ],
})

# ---------------------------------------------------------------- 6 JobService
CLASSES.append({
    "order": 6,
    "file": "JobService.java",
    "title": "JobService",
    "subtitle": "161 行 · 岗位的增删改查 + 录入时的校验和技能去重",
    "intro": "管理岗位。create / update 共用一个私有方法 apply 来填字段和校验；"
             "require 是给别的 Service 用的「取岗位，不存在就抛异常」；"
             "normalizeSkills 负责把用户填的技能去空、去重。",
    "fields": [
        ("EDUCATION_LEVELS", "学历要求的白名单：不限 / 大专 / 本科 / 硕士 / 博士。"),
        ("jobMapper", "查 job 表。"),
        ("applicationMapper", "查 job_application 表，列表页要显示每个岗位的投递数和均分。"),
        ("json", "项目自己的 JSON 工具，把 List 存成 JSON 字符串、再读回来。"),
    ],
    "methods": [
        {
            "name": "create(JobRequest req)",
            "range": (38, 47),
            "what": "新建岗位：校验表单 → 填实体 → 入库 → 返回新 id。",
            "called_by": "JobController（POST /api/jobs）",
            "inputs": "req —— 前端表单，record 类型，含标题、学历、年限、技能、JD 等",
            "outputs": "Long 新岗位的主键 id",
            "fails": "学历不合法 / 技能为空 / 技能超 20 项 / 年限越界 → 400",
            "lines": {
                38: "@Transactional：这个方法在事务里跑，中间任何一步失败都整体回滚。",
                39: "公开方法。返回新岗位的 id。",
                40: "创建一个空的实体对象。Job 是 @Data 类，setter 由 Lombok 生成。",
                41: "把表单字段填进去，顺带做全部校验（见下面的 apply 方法）。",
                42: "新岗位默认开放。0 = 关闭，1 = 开放。",
                43: "插入数据库（MyBatis-Plus 通用方法）。插入成功后 id 会自动回填到 job 对象里。",
                44: "审计日志。",
                45: "技能在库里是 JSON 字符串，打印前转回 List 更易读。",
                46: "返回主键，前端拿它跳详情页。",
                47: "方法结束。",
            },
        },
        {
            "name": "update(long id, JobRequest req)",
            "range": (49, 54),
            "what": "改岗位：先确认存在，再用表单覆盖字段，最后按主键更新。",
            "called_by": "JobController（PUT /api/jobs/{id}）",
            "inputs": "id 岗位主键；req 新表单",
            "outputs": "无返回值",
            "fails": "岗位不存在 → 404 / 1002；字段不合法 → 400",
            "lines": {
                49: "@Transactional：查和改在同一个事务里。",
                50: "公开方法。",
                51: "先查。不存在会抛 1002，后面就不用判空了。",
                52: "用表单覆盖字段，校验逻辑和新建完全一样。",
                53: "按主键更新。注意 MyBatis-Plus 默认跳过 null 字段，所以 apply 里把空值写成了空串，否则清空不了旧值。",
                54: "方法结束。",
            },
        },
        {
            "name": "updateStatus(long id, int status)",
            "range": (56, 67),
            "what": "只改岗位的开放/关闭状态，不动其他字段。",
            "called_by": "JobController（PATCH /api/jobs/{id}/status）",
            "inputs": "id 岗位主键；status 只能是 0 或 1",
            "outputs": "无返回值",
            "fails": "status 不是 0/1 → 400；岗位不存在 → 404",
            "lines": {
                56: "@Transactional。",
                57: "公开方法。",
                58: "只接受 0 和 1。",
                59: "其他值直接拒绝，别让脏数据进库。",
                60: "if 结束。",
                61: "确认岗位存在。",
                62: "新建一个空实体，只装要改的字段。",
                63: "主键，updateById 靠它定位。",
                64: "新状态。",
                65: "updateById 会跳过 null 字段，所以这条 SQL 只会更新 status 一列，不会误改标题、JD 等。",
                66: "审计日志。",
                67: "方法结束。",
            },
        },
        {
            "name": "list(long page, long size, Integer status)",
            "range": (69, 90),
            "what": "分页查岗位，可按状态过滤，并给每个岗位补上投递数和平均分。",
            "called_by": "JobController（GET /api/jobs）",
            "inputs": "page 页码；size 每页条数；status 可空，空表示不过滤",
            "outputs": "Views.PageView<Views.JobView>：总数、当前页、每页条数、数据列表",
            "fails": "无（查不到就是空列表）",
            "lines": {
                69: "公开方法。",
                70: "构造查询条件（MyBatis-Plus 的 LambdaQueryWrapper）。",
                71: "第一个参数是布尔开关：status 不为 null 才加这个 where 条件。",
                72: "按 id 倒序，新岗位排前面。",
                73: "执行分页查询。Math.min(size, 100) 限制每页最多 100 条，防止前端传 size=999999 拖垮数据库。",
                76: "一次查出所有岗位的投递数和均分（Mapper 手写 SQL，GROUP BY），转成 Stream。",
                77: "收集成 Map，key 是岗位 id。",
                78: "key 用 JobStat::getJobId，value 用对象本身（Function.identity 就是 x -> x）。",
                79: "key 重复时保留第一个。GROUP BY 保证了不会重复，这个只是兜底。",
                81: "预分配容量，避免循环里反复扩容。",
                82: "遍历这一页的岗位。",
                83: "取这个岗位的统计。没人投过就是 null。",
                84: "转成前端要的视图对象。",
                85: "投递数，没有统计时给 0。",
                86: "平均分：没统计、或者统计里没有分数时给 null。",
                87: "有分数就保留 2 位小数，四舍五入。",
                88: "for 结束。",
                89: "组装分页结果：总记录数、当前页、每页条数、本页数据。",
                90: "方法结束。",
            },
        },
        {
            "name": "detail(long id)",
            "range": (92, 97),
            "what": "岗位详情，带上投递人数和平均分。",
            "called_by": "JobController（GET /api/jobs/{id}）",
            "inputs": "id 岗位主键",
            "outputs": "Views.JobView",
            "fails": "岗位不存在 → 404 / 1002",
            "lines": {
                92: "公开方法。",
                93: "查岗位，不存在抛 1002。",
                94: "投递人数（Mapper 手写 SQL，只 COUNT）。",
                95: "平均分（Mapper 手写 SQL，只算已打分的）。没人投时为 null。",
                96: "转视图。平均分保留 2 位。",
                97: "方法结束。",
            },
        },
        {
            "name": "require(long id)",
            "range": (99, 105),
            "what": "按 id 取岗位，取不到就抛 1002。别的 Service 都调它，省得每处都写判空。",
            "called_by": "ApplicationService、PublicApplyService，各自多处调用",
            "inputs": "id 岗位主键",
            "outputs": "Job 实体，保证非 null",
            "fails": "不存在 → BizException(1002, 404)",
            "lines": {
                99: "公开方法。名字叫 require 就是「我必须拿到，拿不到就报错」。",
                100: "按主键查（MyBatis-Plus 通用方法）。",
                101: "查不到。",
                102: "抛 1002 / HTTP 404，带上 id 方便排查。",
                103: "if 结束。",
                104: "返回，调用方可以直接用，不用判空。",
                105: "方法结束。",
            },
        },
        {
            "name": "apply(Job job, JobRequest req)　私有",
            "range": (109, 135),
            "what": "把表单字段写进实体，同时做全部校验。create 和 update 共用，保证两条路的规则一致。",
            "called_by": "create、update",
            "inputs": "job 待填充的实体；req 表单",
            "outputs": "无返回值，直接改 job 对象",
            "fails": "学历不合法 / 技能为空 / 超 20 项 / 年限越界 → BizException",
            "lines": {
                109: "私有方法。",
                110: "学历：null 或空白都当成「不限」，否则去掉首尾空格。",
                111: "必须是白名单里的五个值之一。",
                112: "不是就拒绝，把可选值列在提示里。",
                113: "if 结束。",
                114: "必备技能：去空、去重（见 normalizeSkills）。",
                115: "一个都没填。",
                116: "抛 1005「必备技能不能为空」。",
                117: "if 结束。",
                118: "超过 20 项。",
                119: "拒绝。上限是为了让打分逻辑可控，也防止有人塞几百个技能刷命中率。",
                120: "if 结束。",
                121: "年限：没填按 0。",
                122: "小于 0 或大于 30。",
                123: "拒绝，避免「要求 50 年经验」这种脏数据。",
                124: "if 结束。",
                126: "标题去首尾空格后写入。",
                129: "部门为空时写空串而不是 null——updateById 会跳过 null，写 null 就清不掉旧值。",
                130: "学历要求。",
                131: "年限要求。",
                132: "技能 List 转 JSON 字符串存库。",
                133: "加分技能同样去重，但允许为空。",
                134: "JD 文本，空值写空串。",
                135: "方法结束。",
            },
        },
        {
            "name": "normalizeSkills(List<String> input)　私有",
            "range": (138, 154),
            "what": "去空、去首尾空格、大小写不敏感去重，并保持用户录入的顺序。",
            "called_by": "apply 方法",
            "inputs": "input 前端传来的技能列表，可能含 null、空串、重复项",
            "outputs": "List<String> 清洗后的列表，可能是空列表",
            "lines": {
                138: "私有方法。",
                139: "没传。",
                140: "返回空列表而不是 null，调用方可以直接 .isEmpty()，不用判空。",
                141: "if 结束。",
                142: "LinkedHashMap 保证顺序。key 是小写形式，value 是第一次出现的原始写法。",
                143: "遍历用户填的每一项。",
                144: "是 null。",
                145: "跳过。",
                146: "if 结束。",
                147: "去掉首尾空格。",
                148: "去掉空格后是空串。",
                149: "跳过。",
                150: "if 结束。",
                151: "小写做 key，putIfAbsent 表示已存在就不覆盖——保留第一次出现的写法。Locale.ROOT 避免土耳其语环境把 I 转成 ı。",
                152: "for 结束。",
                153: "取出所有 value，就是去重后的原始写法列表。",
                154: "方法结束。",
            },
        },
        {
            "name": "toView(Job j, Long count, BigDecimal avg)　私有",
            "range": (156, 160),
            "what": "实体转视图对象。投递数和均分不在 job 表里，要外部传进来。",
            "called_by": "list、detail",
            "inputs": "j 岗位实体；count 投递数；avg 平均分（可 null）",
            "outputs": "Views.JobView",
            "lines": {
                156: "私有方法。",
                157: "逐字段搬。前半部分是 job 表自己的列。",
                158: "技能从 JSON 字符串转回 List，前端要的是数组。",
                159: "后半部分是外部传进来的统计值。",
                160: "方法结束。",
            },
        },
    ],
})

# ---------------------------------------------------------------- 8 PublicApplyService
CLASSES.append({
    "order": 8,
    "file": "PublicApplyService.java",
    "title": "PublicApplyService",
    "subtitle": "165 行 · 求职者在官网看岗位、交简历（匿名入口）",
    "intro": "面向没有登录的求职者。只有两个动作：看岗位详情、投递。"
             "投递时先清洗联系方式和校验格式，再复用 HR 那条上传链路存文件，"
             "最后建一条投递记录；如果简历已经解析完就立刻触发打分，没解析完就等消费者接力。",
    "fields": [
        ("NAME_MAX / PHONE_MAX / EMAIL_MAX", "三个字段的长度上限：50 / 20 / 100，超出截断。"),
        ("jobService", "取岗位、判存在。"),
        ("resumeService", "复用 HR 上传那条链路：存文件、算哈希、去重、投解析消息。"),
        ("resumeMapper", "直接查/改 resume 表，用于补联系方式、查最新解析状态。"),
        ("applicationMapper", "查/改 job_application 表，用于判重、抢状态、发消息。"),
        ("rateLimiter", "按 IP 限流，防止有人脚本刷投递。"),
        ("producer", "发 RocketMQ 消息。"),
        ("props", "读 MQ 的 topic 配置。"),
        ("json", "JSON 工具，把技能字段从字符串转成 List。"),
        ("txTemplate", "编程式事务，用来包住「插投递 + 注册发消息」。"),
    ],
    "methods": [
        {
            "name": "job(long jobId)",
            "range": (53, 59),
            "what": "官网岗位详情页。已关闭的岗位也返回，让页面显示「已关闭」，而不是 404。",
            "called_by": "PublicController（GET /api/public/jobs/{id}），匿名可访问",
            "inputs": "jobId 岗位主键",
            "outputs": "Views.PublicJobView：只含能公开的字段",
            "fails": "岗位不存在 → 404 / 1002",
            "lines": {
                54: "公开方法。",
                55: "查岗位，不存在抛 1002。",
                56: "构造公开视图。前几个字段和内部视图一样：标题、部门、学历、年限。",
                57: "技能、JD。",
                58: "最后一个字段是 open：状态为 1 才 true。注意不返回投递人数、分数——那些是后台数据。",
                59: "方法结束。",
            },
        },
        {
            "name": "apply(long jobId, String name, String phone, String email, MultipartFile file, String clientIp)",
            "range": (61, 132),
            "what": "求职者投递：清洗表单 → 校验 → 存简历 → 建投递记录 → 视情况触发打分。",
            "called_by": "PublicController（POST /api/public/jobs/{id}/apply），匿名可访问",
            "inputs": "jobId 岗位；name/phone/email 联系方式；file 简历 PDF；clientIp 客户端 IP（限流用）",
            "outputs": "Views.PublicApplyResult：accepted、duplicated、一句提示。不含任何主键",
            "fails": "姓名空 / 联系方式缺失或格式错 → 400；岗位关闭 → 1004；上传过快 → 429",
            "lines": {
                61: "公开方法。参数比 HR 上传多了三个联系方式和 IP。",
                62: "clientIp 由 Controller 从请求里取，不是用户填的。",
                63: "姓名：trim + 截断，空串变 null。",
                64: "手机号同样处理。",
                65: "邮箱同样处理。",
                67: "姓名为空。",
                68: "拒绝，姓名是必填。",
                69: "if 结束。",
                70: "手机和邮箱都没填。",
                71: "拒绝，至少留一个联系方式，否则 HR 没法联系。",
                72: "if 结束。",
                73: "填了邮箱就校验格式：@ 前后都要有内容，且要有点号。",
                74: "格式不对，拒绝。",
                75: "if 结束。",
                76: "填了手机就校验格式：只允许数字、+、-、空格、括号，长度 6-20。",
                77: "格式不对，拒绝。",
                78: "if 结束。",
                80: "查岗位，不存在抛 1002。",
                81: "岗位状态不是 1。",
                82: "抛 1004，提示已关闭。",
                83: "if 结束。",
                85: "按 IP 限流。加 ip: 前缀是为了和 HR 那边按用户名的限流分开计数。",
                87: "复用 HR 链路：校验 PDF → 算 SHA-256 → 去重 → 落盘 → 投解析 MQ。返回「哪份简历 + 是否重复」。",
                88: "取出简历记录。可能是刚插入的，也可能是命中去重的旧记录。",
                91: "命中去重时，可能拿到一份之前解析失败的简历。",
                92: "取失败原因，没有就给个默认文案。",
                93: "抛 1003，把原因带上。",
                94: "告诉求职者换文本版 PDF，别让他等一个永远不会好的状态。",
                95: "if 结束。",
                97: "把这次填的联系方式补进简历。SQL 里用 COALESCE，只补空位，不覆盖已有值。",
                99: "这份简历是否已经投过这个岗位。",
                100: "记录日志。",
                101: "不建新记录，直接返回「已投过」。duplicated 设为 true。",
                102: "if 结束。",
                104: "简历是否已经解析完。决定后面是立刻打分还是等解析。",
                105: "编程式事务，返回新投递记录的 id。",
                106: "新建投递实体。",
                107: "绑定岗位。",
                108: "绑定简历。",
                109: "已经解析完 → SCORING（马上打分）；没解析完 → WAITING（等消费者接力）。",
                110: "插入记录，id 自动回填。",
                112: "已经解析完。",
                113: "事务提交后才发消息，避免「消息发了但库里回滚了」。",
                114: "消息体：消息 id、投递 id、简历 id、岗位 id。",
                115: "时间戳，用于排查和去重。",
                116: "if 结束。",
                117: "事务的返回值。",
                118: "事务结束。",
                120: "审计日志：谁投了哪个岗位、是不是重复、当前状态。",
                121: "把参数填进日志占位符。",
                122: "状态转成枚举名打印。",
                124: "补偿竞态：投递记录插入和简历解析完成可能几乎同时发生。",
                126: "没解析完的才需要补偿检查。",
                127: "再确认一次简历是不是刚好解析完了。",
                128: "if 结束。",
                130: "返回受理结果。accepted=true，duplicated=false（重复的情况前面已经 return 了）。",
                131: "根据有没有解析完给不同提示。",
                132: "方法结束。",
            },
        },
        {
            "name": "promoteIfAlreadyParsed(Long applicationId, Long resumeId)　私有",
            "range": (134, 152),
            "what": "简历其实已经解析完了，就把投递记录从 WAITING 推到 SCORING，并补发打分消息。",
            "called_by": "apply 方法",
            "inputs": "applicationId 投递记录 id；resumeId 简历 id",
            "outputs": "无返回值",
            "lines": {
                134: "私有方法。",
                135: "重新查一次简历状态——可能在这几毫秒里刚好解析完了。",
                136: "简历不存在，或者还没解析完。",
                137: "直接返回，等消费者正常接力。",
                138: "if 结束。",
                139: "原子抢占：UPDATE ... WHERE id=? AND status='WAITING'，影响 1 行才算抢到。防止重复发消息。",
                140: "没抢到，说明别人已经处理了。",
                141: "if 结束。",
                142: "开始 try——发消息可能失败。",
                143: "发打分消息。",
                144: "消息体：消息 id、投递 id、简历 id。",
                145: "jobId 从投递记录里查出来。",
                146: "时间戳。",
                147: "日志。",
                148: "捕获异常。",
                149: "发消息失败，把状态改回 WAITING，留给对账任务重试。",
                150: "记错误日志。",
                151: "catch 结束。",
                152: "方法结束。",
            },
        },
        {
            "name": "clean(String v, int max)　私有",
            "range": (155, 164),
            "what": "trim + 截断，空串统一变成 null。让调用方只需要判 null 一种情况。",
            "called_by": "apply 方法处理姓名、手机、邮箱",
            "inputs": "v 原始值；max 最大长度",
            "outputs": "String 清洗后的值，或 null",
            "lines": {
                155: "私有静态方法。不依赖对象状态。",
                156: "原始值是 null。",
                157: "直接返回 null。",
                158: "if 结束。",
                159: "去掉首尾空格。",
                160: "全是空格，trim 后为空。",
                161: "也返回 null，和「没填」一个意思。",
                162: "if 结束。",
                163: "超过上限就截断，否则原样返回。防止有人塞十万字进来。",
                164: "方法结束。",
            },
        },
    ],
})

# ---------------------------------------------------------------- 2 EmbeddingService
CLASSES.append({
    "order": 2,
    "file": "EmbeddingService.java",
    "title": "EmbeddingService",
    "subtitle": "167 行 · 管向量的缓存和降级，真正算向量的是 Python",
    "intro": "这个类不算向量。它做四件事：问 Python「现在有 embedding 模型吗」、"
             "查库看这份简历算过没有、没算过就调 Python 算并落库、任何一步失败就返回空让调用方降级。"
             "把结构化画像拍成自然语言的 profileText 也在这里。",
    "fields": [
        ("MODEL_TTL_MS", "模型名的缓存时长，10 分钟。换模型是低频操作，不用每次都问 Python。"),
        ("aiClient", "调 Python AI 服务的 HTTP 客户端。"),
        ("embeddingMapper", "查 resume_embedding 表。"),
        ("json", "JSON 工具，向量在库里存成 JSON 数组字符串。"),
        ("modelCache / modelCheckedAt", "模型名缓存和上次检查时间。volatile 保证多线程看到最新值。"),
    ],
    "methods": [
        {
            "name": "currentModel()",
            "range": (41, 55),
            "what": "返回当前可用的 embedding 模型名；返回 null 表示没有可用服务。结果缓存 10 分钟。",
            "called_by": "getOrCreate、available",
            "inputs": "无",
            "outputs": "String 模型名，或 null",
            "lines": {
                41: "公开方法。",
                42: "当前毫秒时间戳，用来判断缓存过没过期。",
                43: "有缓存，并且距上次检查不到 10 分钟。",
                44: "直接用缓存，不调接口。",
                45: "if 结束。",
                46: "开始 try——AI 服务可能没起。",
                47: "调 Python 的 /health，问它有没有配 embedding。",
                48: "有服务，且模型名不为空。",
                49: "缓存模型名；否则缓存 null。三元表达式。",
                50: "捕获异常。",
                51: "AI 服务挂了，当作没有向量服务。",
                52: "catch 结束。",
                53: "记录这次检查时间，10 分钟内不再问。",
                54: "返回结果。",
                55: "方法结束。",
            },
        },
        {
            "name": "available()",
            "range": (57, 59),
            "what": "有没有可用的向量服务。",
            "called_by": "CalibrationService（决定走向量还是本地相似度）",
            "inputs": "无",
            "outputs": "boolean",
            "lines": {
                57: "公开方法。",
                58: "模型名不为 null 就算可用。",
                59: "方法结束。",
            },
        },
        {
            "name": "getOrCreate(long resumeId, JsonNode profile)",
            "range": (67, 95),
            "what": "拿这份简历的向量：库里已有且画像没变就直接用，否则调 Python 现算并落库。",
            "called_by": "CalibrationService",
            "inputs": "resumeId 简历 id；profile 解析出来的结构化画像",
            "outputs": "Optional<float[]>。empty 表示算不了，调用方要降级",
            "fails": "任何异常都不抛，统一返回 empty",
            "lines": {
                67: "公开方法。",
                68: "先确认有可用模型。",
                69: "没有模型，或者画像为空。",
                70: "返回空，调用方会退回本地相似度。",
                71: "if 结束。",
                73: "算画像 JSON 的 SHA-256。画像没改过，哈希就不变。",
                74: "按「简历 id + 模型名」查已存的向量。",
                75: "条件一：简历 id。",
                76: "条件二：模型名。换过模型就查不到，会重算。",
                78: "有旧向量，并且画像哈希一致。",
                79: "把存的 JSON 数组解析成 float[] 直接返回，不调接口。",
                80: "if 结束。",
                82: "开始 try——调 AI 可能失败。",
                83: "把画像拍成文本（profileText），调批量接口。只传一条。",
                84: "返回空列表，或者向量长度是 0。",
                85: "当作失败。",
                86: "if 结束。",
                87: "取第一条（也只有一条）。",
                88: "落库，下次就能直接用。",
                89: "返回向量。",
                90: "捕获任何异常：未配置、网络、额度不足。",
                91: "只记警告，不抛。",
                92: "返回空，让调用方降级。",
                93: "catch 结束。",
                94: "方法结束。",
            },
        },
        {
            "name": "profileText(JsonNode p)　静态",
            "range": (103, 139),
            "what": "把结构化画像拼成一段自然语言。embedding 模型对「人话」比 JSON 更敏感。",
            "called_by": "getOrCreate",
            "inputs": "p 简历画像的 JSON",
            "outputs": "String，形如「硕士学历。6.3 年工作经验。技能：Java、Redis。经历：后端@某公司。」",
            "lines": {
                103: "公开静态方法，不需要实例。",
                104: "可变字符串，逐段拼。",
                106: "取 education.degree。path 在字段缺失时不抛异常，asText 给默认空串。",
                107: "有学历。",
                108: "拼成「硕士学历。」。",
                109: "if 结束。",
                110: "total_years 存在且不为 null。",
                111: "拼成「6.3年工作经验。」。",
                112: "if 结束。",
                113: "skills 是数组，且长度大于 0。",
                114: "临时列表，装技能名。",
                115: "遍历数组，每个元素转成字符串塞进去。",
                116: "拼成「技能：Java、Redis。」。",
                117: "if 结束。",
                118: "experiences 是数组。",
                119: "临时列表，装「职位@公司」。",
                120: "遍历工作经历。",
                121: "最多取 3 段。",
                122: "够了就跳出循环。",
                123: "if 结束。",
                124: "职位名。",
                125: "公司名。",
                126: "至少有一个不为空。",
                127: "拼成「后端开发@某公司」。",
                128: "if 结束。",
                129: "for 结束。",
                130: "有内容才拼。",
                131: "拼成「经历：A@B；C@D。」。",
                132: "if 结束。",
                133: "if 结束。",
                134: "自我评价。",
                135: "有就拼。",
                136: "直接接在最后，不加前缀。",
                137: "if 结束。",
                138: "返回完整文本。",
                139: "方法结束。",
            },
        },
        {
            "name": "save(long resumeId, String model, float[] vector, String hash)　私有",
            "range": (141, 154),
            "what": "把向量写进 resume_embedding 表。并发重复写不算错误。",
            "called_by": "getOrCreate",
            "inputs": "resumeId、model、vector、hash",
            "outputs": "无返回值",
            "lines": {
                141: "私有方法。",
                142: "新建实体。",
                143: "简历 id。",
                144: "模型名。换模型会存新的一行。",
                145: "维度，比如 1024。",
                146: "float[] 序列化成 JSON 字符串存库。",
                147: "画像哈希，下次用来判断要不要重算。",
                148: "开始 try。",
                149: "插入。",
                150: "捕获唯一键冲突。",
                151: "并发打分时两个线程同时算同一份简历，只有一个能插入成功。另一个走这里，不算错误。",
                152: "catch 结束。",
                153: "方法结束。",
            },
        },
        {
            "name": "parseVector(String jsonText)　私有",
            "range": (156, 166),
            "what": "把库里存的 JSON 数组字符串解析成 float[]。",
            "called_by": "getOrCreate（命中缓存时）",
            "inputs": "jsonText，形如 [0.12,-0.03,...]",
            "outputs": "Optional<float[]>",
            "lines": {
                156: "私有方法。",
                157: "解析成 JsonNode。",
                158: "解析失败、不是数组、或者空数组。",
                159: "当作没有，返回空。",
                160: "if 结束。",
                161: "按数组长度分配 float 数组。",
                162: "逐个遍历。",
                163: "JSON 里是 double，强转成 float。",
                164: "for 结束。",
                165: "包成 Optional 返回。",
                166: "方法结束。",
            },
        },
    ],
})

# ---------------------------------------------------------------- 3 CalibrationService
CLASSES.append({
    "order": 3,
    "file": "CalibrationService.java",
    "title": "CalibrationService",
    "subtitle": "234 行 · 从历史录用者里挑 3 个最像的，当打分的参照",
    "intro": "给 AI 打分提供「锚点」：这个岗位以前录用过谁、当时给了多少分。"
             "把这些人的画像和分数一起塞给模型，它才知道这个岗位的门槛在哪。"
             "挑人有两条路：有向量服务就按余弦相似度排，没有就按技能重合度、年限、学历算一个本地相似度。",
    "fields": [
        ("MAX_EXAMPLES", "最多挑 3 个参照。太多会撑长 prompt，也稀释重点。"),
        ("DIGEST_MAX", "每个参照的画像摘要最多 110 字。"),
        ("decisionMapper", "查 hiring_decision + job_application，拿历史录用者和当时的语义分。"),
        ("resumeMapper", "批量查简历实体，为了拿 parsed_json。"),
        ("embeddingService", "拿简历向量。拿不到就走向量降级。"),
        ("json", "把 parsed_json 字符串解析成 JsonNode。"),
    ],
    "methods": [
        {
            "name": "pickExamples(long jobId, long selfResumeId, JsonNode selfProfile)",
            "range": (50, 77),
            "what": "挑出最多 3 个历史录用者，转成「画像摘要 + 当时分数」的示例。没有参照就返回空列表。",
            "called_by": "MatchConsumer（打分前组装 prompt 时）",
            "inputs": "jobId 岗位；selfResumeId 当前候选人；selfProfile 当前候选人的画像",
            "outputs": "List<AiClient.Example>，0 到 3 条",
            "fails": "不抛异常。任何缺失都返回空列表，Python 侧会跳过锚点段落",
            "lines": {
                50: "公开方法。",
                51: "当前候选人没有画像。",
                52: "返回空列表。",
                53: "if 结束。",
                55: "查这个岗位录用过的人 + 当时的语义分（Mapper 手写 SQL）。",
                56: "排除自己——不能拿自己当参照。",
                57: "收集成列表。",
                58: "一个历史录用者都没有。",
                60: "冷启动阶段，返回空。系统照样能打分，只是没有锚点。",
                61: "if 结束。",
                63: "取出所有简历 id。",
                64: "一次批量查回来（selectBatchIds 是 MyBatis-Plus 通用方法），避免循环查库。",
                65: "转成 Map，key 是简历 id，value 是实体。",
                67: "先走向量路径排序。",
                68: "向量路径没结果——没配 embedding，或者都算失败。",
                69: "退回本地相似度。",
                70: "if 结束。",
                72: "转成 Python 侧要的示例格式。",
                73: "有示例才记日志。",
                74: "日志：哪个岗位、哪个候选人、用了几个参照。",
                75: "if 结束。",
                76: "返回，最多 3 条。",
                77: "方法结束。",
            },
        },
        {
            "name": "rankByVector(...)　私有",
            "range": (81, 106),
            "what": "按向量余弦相似度排序，取前 3 个。任何一步拿不到向量就返回空，交给本地路径。",
            "called_by": "pickExamples",
            "inputs": "自己、自己的画像、历史录用者列表、简历实体 Map",
            "outputs": "List<HiredCandidate>，最多 3 个；失败时为空列表",
            "lines": {
                81: "私有方法。",
                82: "后两个参数是历史录用者和他们的简历实体。",
                83: "拿自己的向量。可能返回空。",
                84: "自己的向量都算不出来。",
                85: "直接放弃，让调用方走本地路径。",
                86: "if 结束。",
                88: "装「候选人 + 相似度」的列表。",
                89: "遍历每个历史录用者。",
                90: "取他的画像。",
                91: "画像缺失。",
                92: "跳过。",
                93: "if 结束。",
                94: "拿他的向量。",
                95: "算不出来。",
                96: "跳过这个候选人。",
                97: "if 结束。",
                98: "算余弦相似度，存进列表。",
                99: "for 结束。",
                100: "一个都没算出来。",
                101: "返回空，交给本地路径。",
                102: "if 结束。",
                104: "按相似度倒序。Double.compare 避免减法比较的精度问题。",
                105: "取前 3 个，只要候选人对象，丢掉相似度。",
                106: "方法结束。",
            },
        },
        {
            "name": "cosine(float[] a, float[] b)　静态",
            "range": (113, 126),
            "what": "余弦相似度：两个向量夹角的余弦，范围 -1 到 1，越接近 1 越像。",
            "called_by": "rankByVector；单测直接调",
            "inputs": "两个 float 向量",
            "outputs": "double 相似度；维度不一致或零向量时返回 0",
            "lines": {
                113: "包可见静态方法。不加 private 是为了单测能直接调，不用起 Spring。",
                114: "空向量，或者维度不一致——换过 embedding 模型会出现。",
                115: "按 0 处理。",
                116: "if 结束。",
                117: "点积。",
                118: "a 的模长平方。",
                119: "b 的模长平方。",
                120: "逐维遍历。",
                121: "累加点积：a[i] × b[i]。",
                122: "累加 a 的平方。",
                123: "累加 b 的平方。",
                124: "for 结束。",
                125: "余弦公式：点积 ÷ (|a| × |b|)。任一为零向量就返回 0，避免除以 0。",
                126: "方法结束。",
            },
        },
        {
            "name": "rankByLocalSimilarity(...)　私有",
            "range": (136, 152),
            "what": "没有向量时的降级排序：用技能、年限、学历算一个 0 到 1 的相似度，取前 3。",
            "called_by": "pickExamples（向量路径失败时）",
            "inputs": "自己的画像、历史录用者列表、简历实体 Map",
            "outputs": "List<HiredCandidate>，最多 3 个",
            "lines": {
                136: "私有方法。",
                137: "历史录用者。",
                138: "他们的简历实体。",
                139: "装「候选人 + 相似度」。",
                140: "遍历。",
                141: "取画像。",
                142: "画像缺失。",
                143: "跳过。",
                144: "if 结束。",
                145: "算本地相似度。",
                146: "for 结束。",
                147: "一个都没有。",
                148: "返回空。",
                149: "if 结束。",
                150: "倒序。",
                151: "取前 3。",
                152: "方法结束。",
            },
        },
        {
            "name": "localSimilarity(JsonNode a, JsonNode b)　静态",
            "range": (154, 159),
            "what": "三项加权：技能重合 0.6 + 年限接近 0.25 + 学历 0.15。",
            "called_by": "rankByLocalSimilarity；单测直接调",
            "inputs": "两个简历画像",
            "outputs": "double，0 到 1",
            "lines": {
                154: "包可见静态方法，方便单测。",
                155: "技能集合的 Jaccard 相似度。",
                156: "年限接近度。",
                157: "学历匹配度。",
                158: "加权求和。技能权重最高，因为筛简历时技术栈是最硬的信号。",
                159: "方法结束。",
            },
        },
        {
            "name": "jaccard(Set<String> a, Set<String> b)　静态",
            "range": (161, 170),
            "what": "Jaccard 相似度 = 交集大小 ÷ 并集大小。",
            "called_by": "localSimilarity；单测直接调",
            "inputs": "两个技能集合",
            "outputs": "double，0 到 1",
            "lines": {
                161: "包可见静态方法。",
                162: "两个都空。",
                163: "返回 0，不给满分——避免「都没填技能」被当成完全匹配。",
                164: "if 结束。",
                165: "复制 a。",
                166: "只保留也在 b 里的，得到交集。",
                167: "再复制一份 a。",
                168: "加上 b 的全部，得到并集。",
                169: "交集 ÷ 并集。并集为空时返回 0。",
                170: "方法结束。",
            },
        },
        {
            "name": "expProximity(Double a, Double b)　静态",
            "range": (172, 178),
            "what": "年限接近度：差得越少越接近 1，差得越多越接近 0。",
            "called_by": "localSimilarity；单测直接调",
            "inputs": "两个年限，可能为 null",
            "outputs": "double，0 到 1",
            "lines": {
                172: "包可见静态方法。",
                173: "有一方没填。",
                174: "返回 0。",
                175: "if 结束。",
                176: "差距的绝对值。",
                177: "差距 ÷ 较大值（分母至少按 5 年算，避免 0.5 年 vs 1 年被判成差一倍）。1 减这个比例，结果不小于 0。",
                178: "方法结束。",
            },
        },
        {
            "name": "eduMatch(String a, String b)　静态",
            "range": (180, 191),
            "what": "学历匹配：相同 1 分，差一档 0.5 分，差更多 0 分。",
            "called_by": "localSimilarity；单测直接调",
            "inputs": "两个学历字符串",
            "outputs": "double",
            "lines": {
                180: "包可见静态方法。",
                181: "有一方没填。",
                182: "返回 0。",
                183: "if 结束。",
                184: "完全相同。",
                185: "满分。",
                186: "if 结束。",
                187: "学历阶梯，从低到高。",
                188: "a 在阶梯上的位置，不在就是 -1。",
                189: "b 的位置。",
                190: "都在阶梯上，并且相差 1 档 → 0.5；否则 0。",
                191: "方法结束。",
            },
        },
        {
            "name": "skillsOf(JsonNode p)　私有静态",
            "range": (193, 200),
            "what": "从画像里取技能集合，转小写、去重、去空串。",
            "called_by": "localSimilarity",
            "inputs": "简历画像",
            "outputs": "Set<String>",
            "lines": {
                193: "私有静态方法。",
                194: "LinkedHashSet，去重且保持顺序。",
                195: "skills 是数组。",
                196: "每个元素转小写塞进集合——大小写不同算同一个技能。",
                197: "if 结束。",
                198: "去掉空串。",
                199: "返回。",
                200: "方法结束。",
            },
        },
        {
            "name": "yearsOf(JsonNode p)　私有静态",
            "range": (202, 204),
            "what": "取总工作年限，没有就返回 null。",
            "called_by": "localSimilarity",
            "inputs": "简历画像",
            "outputs": "Double 或 null",
            "lines": {
                202: "私有静态方法。",
                203: "字段存在且非 null 就取 double，否则 null。",
                204: "方法结束。",
            },
        },
        {
            "name": "degreeOf(JsonNode p)　私有静态",
            "range": (206, 209),
            "what": "取学历，没有就返回 null。",
            "called_by": "localSimilarity",
            "inputs": "简历画像",
            "outputs": "String 或 null",
            "lines": {
                206: "私有静态方法。",
                207: "取 education.degree，缺失给空串。",
                208: "空串统一成 null，调用方只判 null。",
                209: "方法结束。",
            },
        },
        {
            "name": "toExamples(...)　私有",
            "range": (213, 222),
            "what": "把选中的候选人转成 Python 侧要的「画像摘要 + 分数」。",
            "called_by": "pickExamples",
            "inputs": "选中的候选人、简历实体 Map",
            "outputs": "List<AiClient.Example>",
            "lines": {
                213: "私有方法。",
                214: "预分配容量。",
                215: "遍历选中的候选人。",
                216: "取画像。",
                217: "画像摘要：缺失就写「画像缺失」，否则用 profileText 拍平并截到 110 字。",
                218: "当时的语义分，整数。缺失时按 80 兜底——宁可给个中间值，也不要让示例断层。",
                219: "一条示例：摘要 + 分数。",
                220: "for 结束。",
                221: "返回。",
                222: "方法结束。",
            },
        },
        {
            "name": "profileOf(Resume r)　私有",
            "range": (224, 226),
            "what": "从简历实体取画像 JSON。",
            "called_by": "rankByVector、rankByLocalSimilarity、toExamples",
            "inputs": "简历实体，可能为 null",
            "outputs": "JsonNode 或 null",
            "lines": {
                224: "私有方法。",
                225: "简历不存在或没解析过 → null；否则把 parsed_json 字符串解析成 JsonNode。",
                226: "方法结束。",
            },
        },
        {
            "name": "truncate(String s, int max)　私有静态",
            "range": (228, 233),
            "what": "截断字符串，超长加省略号。",
            "called_by": "toExamples",
            "inputs": "s 原串；max 上限",
            "outputs": "String",
            "lines": {
                228: "私有静态方法。",
                229: "null。",
                230: "返回空串。",
                231: "if 结束。",
                232: "没超长原样返回，超长截断加「…」。",
                233: "方法结束。",
            },
        },
    ],
})

# ---------------------------------------------------------------- 7 ResumeService
CLASSES.append({
    "order": 7,
    "file": "ResumeService.java",
    "title": "ResumeService",
    "subtitle": "273 行 · 简历从上传到解析完成的全过程",
    "intro": "两条上传入口（HR 线下导入、求职者官网投递）都走 storeAndEnqueue。"
             "它负责：校验 PDF、算哈希去重、落盘、插库、发解析消息。"
             "解析由 MQ 消费者异步做，这里只管把活派出去。另外还有状态查询、列表、重试。",
    "fields": [
        ("MAX_BYTES", "单文件上限 10MB。"),
        ("resumeMapper", "查/改 resume 表。"),
        ("storage", "文件落盘和读取。"),
        ("statusCache", "解析状态的 Redis 缓存，前端轮询先查它。"),
        ("rateLimiter", "上传限流，按用户名。"),
        ("producer", "发 MQ 消息。"),
        ("props", "读配置（MQ topic）。"),
        ("json", "JSON 工具。"),
        ("txTemplate", "编程式事务，包住「插库 + 注册提交后发消息」。"),
    ],
    "methods": [
        {
            "name": "record Stored(Resume resume, boolean duplicated)",
            "range": (52, 53),
            "what": "落库结果的小盒子：哪份简历 + 是不是命中去重。",
            "called_by": "upload、batchUpload、PublicApplyService.apply",
            "inputs": "构造时传两个值",
            "outputs": "用 resume() / duplicated() 读出来",
            "lines": {
                52: "record 是 JDK 16+ 的语法，一行生成构造器、访问器、equals、hashCode。",
                53: "空 body，不需要额外方法。",
            },
        },
        {
            "name": "upload(MultipartFile file, String userId)",
            "range": (56, 61),
            "what": "HR 单文件上传。限流 → 走核心链路 → 包装成前端要的结果。",
            "called_by": "ResumeController（POST /api/resumes）",
            "inputs": "file 上传的文件；userId 当前登录用户",
            "outputs": "Views.UploadResult：简历 id、状态、是否重复",
            "fails": "上传过快 → 429；文件不合法 → 400",
            "lines": {
                56: "公开方法。",
                57: "按用户名限流。太频繁会抛 429。",
                58: "核心链路：校验、去重、落盘、插库、发消息。",
                59: "返回简历 id 和当前状态。",
                60: "以及是否命中去重。前端据此决定提示语。",
                61: "方法结束。",
            },
        },
        {
            "name": "batchUpload(List<MultipartFile> files, String userId)",
            "range": (64, 88),
            "what": "批量上传，最多 20 份。整批只计一次限流，单份失败不影响其他份。",
            "called_by": "ResumeController（POST /api/resumes/batch）",
            "inputs": "files 文件列表；userId 当前用户",
            "outputs": "List<Views.BatchItem>，每份一个结果（成功带 id，失败带原因）",
            "fails": "一个文件都没有 / 超过 20 份 → 400",
            "lines": {
                64: "公开方法。",
                65: "没传文件。",
                66: "拒绝。",
                67: "if 结束。",
                68: "超过 20 份。",
                69: "拒绝，防止一次请求打满内存和 MQ。",
                70: "if 结束。",
                71: "整批只查一次限流，不是每份都算一次——否则传 10 份就被自己限死了。",
                73: "装每份文件的结果。",
                74: "逐份处理。",
                75: "先取文件名。即使处理失败，也要能告诉用户是哪一份。",
                76: "开始 try——单份失败不能中断整批。",
                77: "走和单文件一样的核心链路。",
                78: "成功：文件名、id、状态。",
                79: "是否重复、无错误信息。",
                80: "捕获业务异常（格式不对、超大小）。",
                81: "记下原因，继续下一份。",
                82: "捕获其他异常。",
                83: "打错误日志，带堆栈。",
                84: "也记进结果，不让整批失败。",
                85: "catch 结束。",
                86: "for 结束。",
                87: "返回逐份结果。",
                88: "方法结束。",
            },
        },
        {
            "name": "storeAndEnqueue(MultipartFile file)",
            "range": (94, 143),
            "what": "核心链路：校验 PDF → 算哈希 → 查重 → 落盘 → 插库 → 事务提交后发解析消息。",
            "called_by": "upload、batchUpload、PublicApplyService.apply",
            "inputs": "file 上传的文件",
            "outputs": "Stored：哪份简历 + 是否重复",
            "fails": "不是 PDF / 超过 10MB / 空文件 → 400",
            "lines": {
                94: "公开方法。两条上传入口共用，保证行为完全一致。",
                95: "三重校验：非空、≤10MB、真的是 PDF。",
                97: "文件字节。",
                98: "开始 try。",
                99: "一次读进内存。有 10MB 上限兜着，不会 OOM。",
                100: "捕获 IO 异常。",
                101: "读不出来就是坏文件。",
                102: "catch 结束。",
                103: "算文件内容的 SHA-256，64 位十六进制。",
                105: "按哈希查库。",
                106: "查询条件 WHERE file_hash = ?。唯一索引保证最多一条。",
                107: "查到了，说明这份文件传过。",
                108: "记日志：命中去重、是哪条记录、当前什么状态。",
                109: "把状态写进 Redis，后面前端轮询状态更快。",
                110: "返回已有记录，duplicated=true。",
                111: "if 结束。",
                113: "没传过，落盘。返回相对路径（不是绝对路径）。",
                115: "新建简历实体。",
                116: "原始文件名，清洗后存：去掉路径前缀、截到 255 字。",
                117: "文件相对路径。",
                118: "内容哈希。",
                119: "初始状态 PENDING（待解析）。",
                121: "开始 try——插入可能撞唯一索引。",
                122: "编程式事务，无返回值。",
                123: "插入记录，id 自动回填。",
                125: "注册「事务提交后」的回调，往解析队列发消息。",
                126: "消息体：消息 id、简历 id、文件路径、重试次数 1、时间戳。",
                127: "时间戳。",
                128: "事务结束。",
                129: "捕获唯一键冲突。",
                130: "并发场景：两个请求同时传同一份文件，都查不到，都去插入。",
                131: "第二个插入会撞唯一索引。这里把已经插进去的那条查出来。",
                132: "查不到（理论上不会）。",
                133: "抛 500，让用户重试。",
                134: "if 结束。",
                135: "返回已有记录，duplicated=true。",
                136: "catch 结束。",
                139: "日志：新简历入库，带 id、哈希、路径、大小。",
                140: "填日志参数。",
                141: "写状态缓存。",
                142: "返回新记录，duplicated=false。",
                143: "方法结束。",
            },
        },
        {
            "name": "status(long id)",
            "range": (147, 156),
            "what": "查解析状态。前端上传后轮询这个接口。",
            "called_by": "ResumeController（GET /api/resumes/{id}/status）",
            "inputs": "id 简历主键",
            "outputs": "Views.ResumeStatusView：状态、错误信息、候选人姓名",
            "fails": "简历不存在 → 404",
            "lines": {
                147: "公开方法。",
                148: "先查 Redis 缓存。",
                149: "缓存命中。",
                150: "直接用缓存构造结果，不查库。",
                151: "状态、错误信息、姓名。",
                152: "if 结束。",
                153: "缓存没有，查库。不存在会抛 1002。",
                154: "回填缓存，下次就能命中。",
                155: "返回。",
                156: "方法结束。",
            },
        },
        {
            "name": "detail(long id)",
            "range": (158, 163),
            "what": "简历详情，带解析出来的完整画像。",
            "called_by": "ResumeController（GET /api/resumes/{id}）",
            "inputs": "id 简历主键",
            "outputs": "Views.ResumeDetailView",
            "fails": "简历不存在 → 404",
            "lines": {
                158: "公开方法。",
                159: "查简历。",
                160: "构造详情：基本信息。",
                161: "文件名、状态、错误、耗时、创建时间。",
                162: "最后是 parsed_json 解析出的 JsonNode，前端用来渲染档案抽屉。",
                163: "方法结束。",
            },
        },
        {
            "name": "list(long page, long size, String status)",
            "range": (165, 186),
            "what": "简历库分页，可按状态过滤，并给每份简历补上「投过哪些岗位」。",
            "called_by": "ResumeController（GET /api/resumes）",
            "inputs": "page、size、status（可空）",
            "outputs": "Views.PageView<Views.ResumeListItem>",
            "lines": {
                165: "公开方法。",
                166: "构造查询条件。",
                167: "status 不为空才加这个 where。",
                168: "按创建时间倒序。",
                169: "同一时间按 id 倒序，保证分页稳定。",
                170: "分页查询，每页最多 100 条。",
                171: "这一页没数据。",
                172: "直接返回空列表，不用再查岗位标签。",
                173: "if 结束。",
                176: "这一页所有简历 id。",
                177: "一次查出每份简历投过哪些岗位（GROUP_CONCAT，Mapper 手写 SQL）。",
                178: "转成 Map：简历 id → 「岗位A、岗位B」。key 重复时保留第一个。",
                180: "逐条转视图。",
                181: "基本信息。",
                182: "状态、错误、耗时、创建时间。",
                183: "岗位标签，没投过给空串。",
                184: "收集成列表。",
                185: "返回分页对象。",
                186: "方法结束。",
            },
        },
        {
            "name": "retry(long id)",
            "range": (190, 205),
            "what": "解析失败的简历重新解析：状态改回 PENDING，再发一次消息。",
            "called_by": "ResumeController（POST /api/resumes/{id}/retry）",
            "inputs": "id 简历主键",
            "outputs": "Views.UploadResult：id、新状态、duplicated=false",
            "fails": "简历不存在 → 404；已经解析成功 → 400",
            "lines": {
                190: "公开方法。",
                191: "查简历，不存在抛 1002。",
                192: "已经解析完成。",
                193: "拒绝，没必要重跑，还浪费 AI 调用。",
                194: "if 结束。",
                196: "状态改回 PENDING，清空错误信息。",
                197: "同步缓存。",
                199: "重新发解析消息。sendAfterCommit 在没有事务时会立即发。",
                200: "消息体：消息 id、简历 id、文件路径、重试次数 1、时间戳。",
                201: "时间戳。",
                203: "日志：重投成功，原状态是什么。",
                204: "返回新状态。",
                205: "方法结束。",
            },
        },
        {
            "name": "require(long id)　私有",
            "range": (209, 215),
            "what": "取简历，不存在就抛 1002。",
            "called_by": "status、detail、retry",
            "inputs": "id 简历主键",
            "outputs": "Resume 实体，保证非 null",
            "fails": "不存在 → 404 / 1002",
            "lines": {
                209: "私有方法。",
                210: "按主键查。",
                211: "查不到。",
                212: "抛 1002。",
                213: "if 结束。",
                214: "返回。",
                215: "方法结束。",
            },
        },
        {
            "name": "refreshCache(Resume r)　私有",
            "range": (217, 219),
            "what": "把简历当前状态写进 Redis。",
            "called_by": "storeAndEnqueue（命中去重时）、status",
            "inputs": "r 简历实体",
            "outputs": "无返回值",
            "lines": {
                217: "私有方法。",
                218: "四个参数：id、状态、错误信息、候选人姓名。",
                219: "方法结束。",
            },
        },
        {
            "name": "validate(MultipartFile file)　私有",
            "range": (221, 245),
            "what": "上传前校验：非空、≤10MB、扩展名或 MIME 是 PDF、文件头必须是 %PDF。",
            "called_by": "storeAndEnqueue",
            "inputs": "file 上传的文件",
            "outputs": "无返回值，不合法就抛异常",
            "fails": "任何一项不过 → 400 / 1001",
            "lines": {
                221: "私有方法。",
                222: "文件为空。",
                223: "拒绝。",
                224: "if 结束。",
                225: "超过 10MB。",
                226: "拒绝。",
                227: "if 结束。",
                228: "原始文件名。",
                229: "MIME 类型，客户端可以伪造。",
                230: "扩展名是 .pdf。",
                231: "MIME 里含 pdf。",
                232: "两个都不满足。",
                233: "拒绝。",
                234: "if 结束。",
                236: "文件头 4 字节。",
                237: "开始 try。",
                238: "只读前 4 个字节，不读整个文件。",
                239: "捕获 IO 异常。",
                240: "读不出来，拒绝。",
                241: "catch 结束。",
                242: "必须是 %PDF 四个字节。扩展名可以改，文件头改不了——这是最后一道防线。",
                243: "不是有效 PDF，拒绝。",
                244: "if 结束。",
                245: "方法结束。",
            },
        },
        {
            "name": "safeName(String original)　私有静态",
            "range": (247, 257),
            "what": "清洗客户端文件名：去掉路径前缀、截到 255 字。",
            "called_by": "storeAndEnqueue",
            "inputs": "original 客户端传来的文件名",
            "outputs": "String 安全的展示名",
            "lines": {
                247: "私有静态方法。",
                248: "没名字，或者全是空格。",
                249: "给个默认名。",
                250: "if 结束。",
                251: "反斜杠统一成正斜杠——Windows 的文件名可能带 C:\\Users\\...。",
                252: "找最后一个斜杠。",
                253: "有路径。",
                254: "只留斜杠后面的文件名。",
                255: "if 结束。",
                256: "超过 255 字就截断，数据库列是 VARCHAR(255)。",
                257: "方法结束。",
            },
        },
        {
            "name": "sha256(byte[] bytes)　包可见静态",
            "range": (259, 272),
            "what": "算字节的 SHA-256，输出 64 位十六进制字符串。文件去重和画像去重都用它。",
            "called_by": "storeAndEnqueue；EmbeddingService 也调它",
            "inputs": "bytes 文件内容",
            "outputs": "String 64 位小写十六进制",
            "lines": {
                259: "包可见静态方法。不加 private 是为了让同包的 EmbeddingService 能调。",
                260: "开始 try。",
                261: "取 SHA-256 摘要算法（JDK）。",
                262: "算出 32 字节摘要。",
                263: "预分配 64 个字符。",
                264: "遍历每个字节。",
                265: "高 4 位转十六进制字符。",
                266: "低 4 位转十六进制字符。",
                267: "for 结束。",
                268: "返回 64 位字符串。",
                269: "捕获异常。",
                270: "SHA-256 是 JDK 必带的，正常不会失败。抛异常说明环境有问题。",
                271: "catch 结束。",
                272: "方法结束。",
            },
        },
    ],
})

# ---------------------------------------------------------------- 9 ApplicationService
CLASSES.append({
    "order": 9,
    "file": "ApplicationService.java",
    "title": "ApplicationService",
    "subtitle": "271 行 · HR 指派岗位、看板、TOP N",
    "intro": "HR 侧的操作：把简历指派给岗位（触发打分）、看某个岗位的候选人看板、"
             "取 TOP N。看板排序不是单纯按分数，而是先按语义分分组（高匹配 / 部分相关 / 方向不符），"
             "组内再按综合分排。TOP N 优先读 Redis，缺失时从 MySQL 重建。",
    "fields": [
        ("jobService", "取岗位、判存在。"),
        ("resumeMapper", "查简历。"),
        ("applicationMapper", "查/改 job_application 表，看板查询是手写 SQL。"),
        ("json", "JSON 工具，技能字段在库里是 JSON 字符串。"),
        ("producer", "发打分消息。"),
        ("props", "读权重和两个分组阈值。"),
        ("scoreCalculator", "重算规则分，详情页用。"),
        ("boardCache", "Redis 排行榜缓存。"),
        ("txTemplate", "编程式事务。"),
    ],
    "methods": [
        {
            "name": "apply(long jobId, long resumeId)",
            "range": (56, 112),
            "what": "把一份简历指派给一个岗位。已投过就重置旧分数，没投过就新建；最后发打分消息。",
            "called_by": "ApplicationController（POST /api/applications）",
            "inputs": "jobId 岗位；resumeId 简历",
            "outputs": "Views.ApplyResult：投递 id、状态 SCORING",
            "fails": "岗位关闭 → 1004；简历不存在 → 404；简历没解析完 → 1003",
            "lines": {
                56: "公开方法。",
                57: "岗位必须存在。",
                58: "岗位状态是 0（关闭）。",
                59: "拒绝新投递。",
                60: "if 结束。",
                62: "查简历。",
                63: "不存在。",
                64: "抛 404。",
                65: "if 结束。",
                66: "简历状态不是 EXTRACTED（解析完成）。",
                67: "抛 1003。",
                68: "把当前状态带上，前端能告诉用户还要等多久。",
                69: "if 结束。",
                71: "编程式事务，返回投递记录 id。",
                72: "查这份简历是不是已经投过这个岗位。",
                73: "条件一：岗位。",
                74: "条件二：简历。",
                76: "待赋值的投递 id。",
                77: "已经投过。",
                79: "清空旧分数，状态改回 SCORING，等重算。",
                80: "从排行榜缓存里删掉，避免读到旧分数。",
                81: "复用原来的记录 id，不新增行。",
                82: "日志：重置了哪条记录。",
                83: "没投过，新建。",
                84: "新建实体。",
                85: "绑岗位。",
                86: "绑简历。",
                87: "直接进 SCORING，马上打分。",
                88: "开始 try——并发可能撞唯一键。",
                89: "插入。",
                90: "拿到自增 id。",
                91: "捕获唯一键冲突：两个人同时把同一份简历指派到同一岗位。",
                92: "查已经插进去的那条。",
                93: "条件一：岗位。",
                94: "条件二：简历。",
                95: "查不到（理论上不会）。",
                96: "抛 500，让用户重试。",
                97: "if 结束。",
                98: "清空旧分数。",
                99: "删缓存。",
                100: "复用已有 id。",
                101: "catch 结束。",
                102: "if 结束。",
                104: "事务提交后发打分消息。",
                105: "消息体：消息 id、投递 id、简历 id、岗位 id。",
                106: "时间戳。",
                107: "事务返回值。",
                108: "事务结束。",
                110: "日志。",
                111: "返回投递 id 和状态。",
                112: "方法结束。",
            },
        },
        {
            "name": "detail(long applicationId)",
            "range": (116, 144),
            "what": "投递详情：分项分数、命中/缺失技能、AI 理由。规则分读时重算，不落库。",
            "called_by": "ApplicationController（GET /api/applications/{id}）",
            "inputs": "applicationId 投递记录 id",
            "outputs": "Views.ApplicationDetailView",
            "fails": "投递记录不存在 → 404",
            "lines": {
                116: "公开方法。",
                117: "查投递记录。",
                118: "不存在。",
                119: "抛 404。",
                120: "if 结束。",
                121: "查岗位。",
                122: "查简历。",
                123: "简历画像，简历没了就是 null。",
                126: "用当前岗位要求重新算规则分。分项分不落库，读时重算，永远和最新要求自洽。",
                127: "存储的规则分不为空。",
                128: "重算结果和存储值差超过 0.01。",
                129: "说明岗位要求改过了。只告警，仍然用重算值展示。",
                130: "日志参数：哪个投递、存的是多少、重算多少。",
                131: "if 结束。",
                133: "构造分项视图。",
                134: "学历分、年限分、技能分。",
                135: "规则分、语义分。",
                136: "两个权重，前端画占比用。",
                138: "构造完整详情。",
                139: "投递 id、岗位 id、岗位标题、简历 id。",
                140: "候选人姓名。",
                141: "状态、综合分、错误信息、分项。",
                142: "命中技能、缺失技能。",
                143: "AI 理由、完整画像、投递时间。",
                144: "方法结束。",
            },
        },
        {
            "name": "board(long jobId, long page, long size, BigDecimal minScore, String degree)",
            "range": (148, 172),
            "what": "候选人看板：先按语义分分组，组内按综合分倒序，未打分的排最后。",
            "called_by": "ApplicationController（GET /api/jobs/{id}/applications）",
            "inputs": "jobId；page/size；minScore 最低分筛选；degree 学历筛选",
            "outputs": "Views.PageView<Views.BoardItem>",
            "fails": "岗位不存在 → 404",
            "lines": {
                148: "公开方法。",
                149: "两个可选筛选条件。",
                150: "岗位必须存在。",
                151: "必备技能总数，前端显示「命中 3/5」用。",
                153: "手写 SQL 分页查询。排序逻辑在 SQL 里：先分组，组内按分数倒序。",
                154: "分页对象 + 岗位 + 两个筛选条件。",
                155: "高匹配阈值。",
                156: "部分匹配阈值。两个阈值都从配置传，SQL 不写死。",
                158: "逐行转视图。",
                159: "开始 map。",
                160: "命中技能。",
                161: "缺失技能。",
                162: "构造看板行。",
                163: "联系方式。",
                164: "学历、年限、综合分、规则分。",
                165: "语义分，以及它对应的分组 HIGH/PARTIAL/NONE。",
                166: "命中数 / 必备总数、状态。",
                167: "AI 理由、两个技能列表、错误信息、投递时间。",
                168: "map 结束。",
                169: "收集成列表。",
                171: "返回分页对象。",
                172: "方法结束。",
            },
        },
        {
            "name": "top(long jobId, int n)",
            "range": (177, 213),
            "what": "岗位 TOP N。优先读 Redis 排行榜，缺失时从 MySQL 重建；最后再按分组排一次。",
            "called_by": "ApplicationController（GET /api/jobs/{id}/top）",
            "inputs": "jobId；n 要几个",
            "outputs": "List<Views.JobTopItem>",
            "fails": "岗位不存在 → 404",
            "lines": {
                177: "公开方法。",
                178: "岗位必须存在。只做校验，不用返回值。",
                179: "n 夹在 1 到 50。",
                181: "多取 3 倍。方向不符的人综合分可能虚高，分组后会往后排，不多取就凑不满 n 个。",
                183: "从 Redis ZSet 取简历 id，按分数从高到低。",
                184: "记录数据来源，前端会显示「redis」还是「mysql」。",
                185: "缓存是空的。",
                186: "从 MySQL 重建一次。",
                187: "再取一次。",
                188: "来源标记为 mysql。",
                189: "if 结束。",
                190: "还是空，说明这个岗位没人被评分。",
                191: "返回空列表。",
                192: "if 结束。",
                194: "按 id 批量取展示信息。",
                195: "转 Map：简历 id → 行。key 重复保留第一个。",
                197: "装最终结果。",
                198: "按 Redis 给出的顺序遍历。",
                199: "取对应的行。",
                200: "数据被删了。",
                201: "跳过。",
                202: "if 结束。",
                203: "构造一条 TOP 项。",
                204: "姓名、学历、年限、综合分、分组、来源。",
                205: "for 结束。",
                208: "再排一次。ZSet 只按综合分，这里补上分组口径。",
                209: "先比分组：HIGH(0) 在前，PARTIAL(1)，NONE(2)，未打分(3)。",
                210: "同组内按分数倒序。",
                211: "sort 结束。",
                212: "超过 n 就截断。",
                213: "方法结束。",
            },
        },
        {
            "name": "levelOf(BigDecimal semantic)　私有",
            "range": (220, 232),
            "what": "语义分转分组：HIGH / PARTIAL / NONE。阈值来自配置。",
            "called_by": "board、top",
            "inputs": "semantic 语义分，可 null",
            "outputs": "String 或 null",
            "lines": {
                220: "私有方法。",
                221: "还没打分。",
                222: "返回 null。",
                223: "if 结束。",
                224: "BigDecimal 转 double。",
                225: "高于高匹配阈值。",
                226: "HIGH。",
                227: "if 结束。",
                228: "高于部分匹配阈值。",
                229: "PARTIAL。",
                230: "if 结束。",
                231: "都不满足，NONE。",
                232: "方法结束。",
            },
        },
        {
            "name": "levelRank(String level)　私有静态",
            "range": (234, 243),
            "what": "分组转排序权重，数字小的排前面。",
            "called_by": "top",
            "inputs": "level 分组名，可 null",
            "outputs": "int 0-3",
            "lines": {
                234: "私有静态方法。",
                235: "未打分。",
                236: "排最后。",
                237: "if 结束。",
                238: "switch 表达式，直接返回值。",
                239: "HIGH 最前。",
                240: "PARTIAL 第二。",
                241: "NONE 第三。",
                242: "switch 结束。",
                243: "方法结束。",
            },
        },
        {
            "name": "scoreDesc(BigDecimal a, BigDecimal b)　私有静态",
            "range": (245, 256),
            "what": "分数倒序比较器，null 排最后。",
            "called_by": "top",
            "inputs": "两个分数",
            "outputs": "负数表示 a 排前，正数表示 b 排前",
            "lines": {
                245: "私有静态方法。",
                246: "都是 null。",
                247: "并列。",
                248: "if 结束。",
                249: "a 是 null。",
                250: "a 排后面。",
                251: "if 结束。",
                252: "b 是 null。",
                253: "a 排前面。",
                254: "if 结束。",
                255: "b 和 a 比，实现降序。",
                256: "方法结束。",
            },
        },
        {
            "name": "rebuildBoard(long jobId)　私有",
            "range": (258, 270),
            "what": "从 MySQL 把某个岗位所有已打分的投递灌进 Redis ZSet。",
            "called_by": "top（缓存缺失时）",
            "inputs": "jobId 岗位",
            "outputs": "无返回值",
            "lines": {
                258: "私有方法。",
                259: "查这个岗位所有已打分的投递。",
                260: "ZSet 成员列表，每个是「简历 id + 分数」。",
                261: "遍历。",
                262: "没分数。",
                263: "跳过。",
                264: "if 结束。",
                265: "构造 ZSet 成员。",
                266: "score 是 BigDecimal，ZSet 要 double。",
                267: "for 结束。",
                268: "LinkedHashSet 再去一次重，然后整体替换缓存。",
                269: "日志：重建了多少条。",
                270: "方法结束。",
            },
        },
    ],
})

# ============================================================ 渲染
CLASSES.sort(key=lambda c: c["order"])
for i, ch in enumerate(CLASSES, start=1):
    render_class(doc, i, ch)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc.save(OUT)
print("saved:", OUT)
