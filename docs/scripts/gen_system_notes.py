# -*- coding: utf-8 -*-
"""生成《系统其余部分逐行注释》DOCX。

和《Service 层代码逐行注释》的区别：每部分开头多一节「代码外」，讲这块技术怎么运转，
再进逐行注释。因为 MQ、JWT、限流这些东西，光看代码不知道背景是学不会的。

代码从源文件按行号读取；说明写在 NOTES 里，靠行号对齐。
支持 .java 和 .py 两种源文件（Python 的注释符是 #）。
"""

import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ROOT = r"C:/Users/ZJQ/Desktop/我的/我的代码/简历智能筛选系统"
JAVA = ROOT + "/backend/src/main/java/com/resume/screening"
PY = ROOT + "/ai-service/app"
OUT = ROOT + "/docs/系统其余部分逐行注释.docx"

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


def add_rich(p, text, size=10.5, bold=False, color=INK):
    """把 `代码` 渲染成等宽字体，去掉反引号本身。"""
    for i, seg in enumerate(text.split("`")):
        if not seg:
            continue
        r = p.add_run(seg)
        if i % 2 == 1:
            run_font(r, MONO, MONO, max(size - 1.2, 8), bold, color)
        else:
            run_font(r, SERIF, SERIF, size, bold, color)


def body(doc, text, size=10.5, color=INK, bold=False, before=0, after=6, indent=0, line=1.5):
    p = para(doc, before, after, line, indent=indent)
    add_rich(p, text, size, bold, color)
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
    add_rich(p, text, 11.5, True, RGBColor(0x0C, 0x44, 0x7C))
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


def code_line(doc, lineno, text, comment=False):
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
    p = para(doc, 0, 4, 1.3, indent=1.0)
    p.paragraph_format.first_line_indent = Cm(-0.35)
    r1 = p.add_run("→ ")
    run_font(r1, SERIF, SERIF, 8.5, False, RGBColor(0xA0, 0xAA, 0xB8))
    add_rich(p, text, 8.5, False, NOTE)


def method_meta(doc, what, called_by, inputs, outputs, fails=None):
    rows = [("做什么", what), ("谁触发", called_by), ("输入", inputs), ("输出", outputs)]
    if fails:
        rows.append(("出错", fails))
    for k, v in rows:
        p = para(doc, 0, 2, 1.4, indent=0.4)
        p.paragraph_format.first_line_indent = Cm(-0.9)
        r1 = p.add_run(f"{k}　")
        run_font(r1, SANS, SANS, 8.5, True, SUB)
        add_rich(p, v, 9, False, INK)
    para(doc, 0, 4, 1.0)


def flow(doc, text):
    """ASCII 流程图：等宽、带浅底。整块不许跨页拆开。"""
    lines = text.strip("\n").splitlines()
    for i, ln in enumerate(lines):
        p = para(doc, 0, 0, 1.2, indent=0.6)
        if i < len(lines) - 1:
            p.paragraph_format.keep_with_next = True
        r = p.add_run(ln)
        run_font(r, MONO, MONO, 8.5, False, RGBColor(0x2F, 0x4A, 0x6B))
        shade(p, "F7F9FC")
    para(doc, 0, 8, 1.0)


def bullets(doc, items, size=10):
    for it in items:
        p = para(doc, 0, 3, 1.5, indent=0.7)
        p.paragraph_format.first_line_indent = Cm(-0.45)
        r1 = p.add_run("· ")
        run_font(r1, SERIF, SERIF, size, False, SUB)
        add_rich(p, it, size, False, INK)


def render_method(doc, base, fname, m):
    h2(doc, m["name"])
    method_meta(doc, m["what"], m["called_by"], m["inputs"], m["outputs"], m.get("fails"))

    path = os.path.join(base, fname)
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()

    notes = m["lines"]
    for i in range(m["range"][0] - 1, min(m["range"][1], len(lines))):
        raw = lines[i]
        lineno = i + 1
        s = raw.strip()
        if not s or s in ("}", "{", "});", "},", "]", ");", '"""'):
            continue
        is_comment = s.startswith(("//", "/*", "*", "#"))
        code_line(doc, lineno, raw, comment=is_comment)
        if not is_comment and lineno in notes:
            note_line(doc, notes[lineno])


def render_class(doc, idx, ch, part_base):
    chapter(doc, str(idx), ch["title"], ch["subtitle"])
    body(doc, ch["intro"], after=8)

    if ch.get("principles"):
        h2(doc, "先看懂它怎么运转")
        for pr in ch["principles"]:
            h3(doc, pr["title"])
            p = body(doc, pr["text"], after=4)
            if pr.get("flow"):
                # 正文跟着图走，避免「话说完了、图在下一页」
                p.paragraph_format.keep_with_next = True
                flow(doc, pr["flow"])
            if pr.get("bullets"):
                bullets(doc, pr["bullets"])
            para(doc, 0, 4, 1.0)

    if ch.get("fields"):
        body(doc, "这个类里的字段：", size=10, bold=True, after=3)
        for name, desc in ch["fields"]:
            p = para(doc, 0, 3, 1.5, indent=0.6)
            p.paragraph_format.first_line_indent = Cm(-0.4)
            r1 = p.add_run("· ")
            run_font(r1, SERIF, SERIF, 9.5, False, SUB)
            r2 = p.add_run(name)
            run_font(r2, MONO, MONO, 9, False, CODE)
            add_rich(p, "　" + desc, 9.5, False, INK)
        para(doc, 0, 6, 1.0)

    for m in ch["methods"]:
        render_method(doc, os.path.join(ROOT, part_base), ch["file"], m)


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

# 封面
for _ in range(4):
    para(doc, 0, 8, 1.0)
p = para(doc, 0, 4, 1.2)
r = p.add_run("简历智能筛选系统")
run_font(r, SANS, SANS, 13, False, ACCENT)
p = para(doc, 0, 6, 1.15)
r = p.add_run("系统其余部分逐行注释")
run_font(r, SANS, SANS, 26, True, INK)
p = para(doc, 0, 18, 1.4)
r = p.add_run("MQ 消费者 · 安全 · 限流 · AI 服务 · 数据访问")
run_font(r, SANS, SANS, 12, False, SUB)

body(doc, "怎么读这份文档", size=11, bold=True, before=10, after=6)
body(doc, "和《Service 层代码逐行注释》一样的格式：灰色等宽行是源码，下面「→」是这行的意思。", size=9.5)
body(doc, "区别是每部分开头多一节「先看懂它怎么运转」——MQ 怎么投递、JWT 怎么验签、"
          "限流怎么计数，这些代码外的背景不讲，光看代码是看不懂的。", size=9.5)
body(doc, "浅灰斜体的行是源码原有的注释，不重复解释。", size=9.5, after=10)

PARTS = []

# ---------------------------------------------------------------- 1 ExtractConsumer
PARTS.append({
    "base": "backend/src/main/java/com/resume/screening/mq",
    "file": "ExtractConsumer.java",
    "title": "ExtractConsumer",
    "subtitle": "293 行 · 消费解析消息：调 Python 抽画像 → 写回 → 接力触发打分",
    "intro": "HR 上传简历后，Java 只负责存文件、发一条消息。真正的解析在这个类里："
             "从队列拿到消息 → 加锁 → 读 PDF → 调 Python → 把画像写进数据库 → 推进等待中的投递。"
             "解析失败要重试，重试到上限要判失败，绝不能静默丢掉。",
    "principles": [
        {
            "title": "RocketMQ 里有四个角色",
            "text": "把消息队列想成一个快递系统：Producer 是寄件人，Broker 是仓库，"
                    "Consumer 是收件人，NameServer 是查地址的电话簿。",
            "flow": """
  Producer ──① 问：topic 在哪个 Broker？──→ NameServer
     │                                          │
     │ ←──────── ② 返回 Broker 地址 ────────────┘
     │
     ↓ ③ 把消息写进去
  ┌──────────────── Broker ────────────────┐
  │  topic: resume-extract                 │
  │  ┌────┬────┬────┬────┬────┐            │
  │  │msg1│msg2│msg3│msg4│ ...│  磁盘       │
  │  └────┴────┴────┴────┴────┘            │
  └────────────────┬───────────────────────┘
                   │ ④ Consumer 长轮询来取
                   ↓
              Consumer（本项目：ExtractConsumer）
""",
            "bullets": [
                "NameServer：无状态，只存路由。挂了不影响已建立的连接，但新 Consumer 找不到 Broker。",
                "Broker：消息真正落盘的地方。默认同步刷盘 + 主从，保证断电不丢。",
                "Producer：本项目就是 Java 业务代码，`producer.send(...)` 同步等 Broker 确认。",
                "Consumer：本项目两个类，各自订阅一个 topic，互不干扰。",
            ],
        },
        {
            "title": "一条消息从发出到消费完，经过什么",
            "text": "整个过程有五个节点，其中「返回成功/重试」这一步决定了消息会不会丢。",
            "flow": """
① producer.send(msg)
       ↓ 同步等待
② Broker 写入 CommitLog（磁盘）→ 返回 SendResult
       ↓
③ Consumer 长轮询拉到消息 → 执行 onMessages()
       ↓
④ 返回 CONSUME_SUCCESS ──→ Broker 记录消费位点，这条结束
   返回 RECONSUME_LATER ──→ 进重试队列，延迟后再投
       ↓
⑤ 重试超过上限 ──→ 进死信队列 %DLQ%，需要人工处理
""",
            "bullets": [
                "「长轮询」：Consumer 问 Broker「有新消息吗」，没有就挂起 30 秒等，有就立刻返回。比每秒轮询省资源。",
                "「消费位点」：Broker 记着每个 group 消费到哪了。Consumer 重启后从位点继续，不会从头再来。",
                "「重试队列」：延迟递增，10 秒 → 30 秒 → 1 分钟 → 2 分钟……不是立刻重投。",
            ],
        },
        {
            "title": "为什么用 MQ，不直接调 Python",
            "text": "三个理由，按重要性排：",
            "bullets": [
                "① 不阻塞用户：解析一份 PDF 要 10–20 秒，同步调用会让「上传」按钮转圈半天。发消息只要几毫秒。",
                "② Python 挂了不丢活：消息在 Broker 磁盘上，Python 恢复后继续消费。同步调用的话，那一刻的上传就白传了。",
                "③ 削峰：100 个人同时上传，消息排队，Python 按自己的节奏一份份处理，不会被压垮。",
            ],
        },
        {
            "title": "为什么消费逻辑必须幂等",
            "text": "RocketMQ 保证的是「至少一次」（at-least-once），不是「恰好一次」。"
                    "两种情况下同一条消息会被投两次：",
            "bullets": [
                "Consumer 处理完了，但返回 ACK 时网络断了 → Broker 以为没消费，过一会儿再投。",
                "Consumer 处理到一半崩了 → 消息重回队列，重启后再投。",
            ],
            "flow": """
第一次投递：处理成功 → ACK 丢失 → Broker 不知道
第二次投递：又处理一遍 → 如果没做幂等，就重复了
""",
        },
        {
            "title": "本项目的幂等怎么做：两层",
            "text": "不能只靠一层，因为两层挡的东西不一样。",
            "bullets": [
                "第一层 Redis SETNX 锁（resume:lock:{id}）：拿不到锁说明另一个线程正在处理，直接跳过。挡的是「并发重复」。",
                "第二层状态检查：查到 resume.status 已经是 EXTRACTED，直接返回。挡的是「串行重复」（上一次处理完了，这次又来一条）。",
                "锁必须设过期时间（120 秒），否则 Consumer 崩溃后锁永远不释放，这份简历就再也解析不了。",
            ],
        },
    ],
    "fields": [
        ("props", "读 MQ 配置：topic、group、线程数、最大重试次数。"),
        ("json", "JSON 工具，解析消息体。"),
        ("resumeMapper", "读写 resume 表：查状态、改状态、写画像。"),
        ("applicationMapper", "读写 job_application：把等待中的投递推进打分队列。"),
        ("producer", "发下一条消息（解析完成后触发打分）。"),
        ("aiClient", "调 Python 的 /extract 接口。"),
        ("storage", "按路径读 PDF 字节。"),
        ("statusCache", "把解析状态写进 Redis，前端轮询走缓存。"),
        ("lock", "Redis 分布式锁，做幂等。"),
        ("aiCallLogMapper", "写 AI 调用流水，统计用。"),
        ("consumer", "RocketMQ 消费者实例，start / shutdown 用。"),
    ],
    "methods": [
        {
            "name": "afterPropertiesSet()　启动",
            "range": (62, 90),
            "what": "Spring 创建完这个 Bean 后自动调用，在这里把 RocketMQ 消费者启动起来。",
            "called_by": "Spring 容器（实现 InitializingBean 接口，创建后自动调）",
            "inputs": "无，配置全从 props.getMq() 读",
            "outputs": "无返回值，副作用是启动一个后台消费线程",
            "fails": "启动失败只记日志，不影响应用启动（MQ 挂了系统还能用，只是不解析）",
            "lines": {
                62: "@Override：实现 InitializingBean 的方法，Spring 创建完 Bean 自动调。",
                63: "方法签名。无参无返回。",
                64: "配置里 MQ 关着（比如本地调试不想起 RocketMQ）。",
                65: "直接返回，不启动消费者。系统仍然能跑，只是上传后没人解析。",
                66: "if 结束。",
                67: "创建消费者实例，参数是 consumer group 名。同一 group 的多台机器会分摊消息，不同 group 各收一份。",
                68: "NameServer 地址，消费者靠它找到 Broker。",
                69: "消费线程数下限。",
                70: "消费线程数上限。这里两个设成一样，表示固定线程数，不动态伸缩。",
                71: "一次消费几条消息。设 1 表示逐条处理，方便精确控制重试。",
                72: "一次从 Broker 拉几条。也设 1，避免本地堆积。",
                73: "最大重试次数，超过就进死信队列。配置里控制，不写死。",
                74: "开始 try——启动过程要连网络，可能失败。",
                75: "订阅 topic，`*` 表示所有 tag 都要。",
                76: "注册消息监听器。`this::onMessages` 是方法引用，等价于 `msg -> this.onMessages(msg, ctx)`。",
                77: "真正启动：建立连接、开始长轮询。",
                78: "保存到字段，销毁时要关。",
                79: "启动日志：group、topic、线程数、最大重试次数，排查时先看这行。",
                80: "填日志参数。",
                81: "填日志参数。",
                82: "捕获启动异常。",
                83: "记错误日志，但不往上抛——MQ 起不来不该让整个应用启动失败。",
                84: "开始 try。",
                85: "启动失败要关掉半开的资源，否则线程泄漏。",
                86: "捕获关闭时的异常。",
                87: "关闭失败也没什么可做的，忽略。",
                88: "catch 结束。",
                89: "catch 结束。",
                90: "方法结束。",
            },
        },
        {
            "name": "onMessages(List<MessageExt>, ConsumeConcurrentlyContext)　批量入口",
            "range": (92, 110),
            "what": "RocketMQ 推消息时调这里。逐条解析消息体，交给 handle 处理；遇到需要重试的立刻返回。",
            "called_by": "RocketMQ 客户端（注册监听器时绑定的）",
            "inputs": "messages 这一批消息（配置成 1 条）；context 消费上下文",
            "outputs": "CONSUME_SUCCESS 表示这批处理完；RECONSUME_LATER 表示要重试",
            "fails": "消息体解析失败只丢弃这一条，不影响其他",
            "lines": {
                92: "方法签名。返回消费状态，决定 RocketMQ 是记账还是重投。",
                93: "遍历这一批消息。虽然配置成 1 条，仍按列表写，兼容批量配置。",
                94: "先声明消息体变量。",
                95: "开始 try。",
                96: "把字节数组转字符串，再反序列化成 ExtractMessage。",
                97: "捕获解析异常。",
                98: "解析失败说明消息体是坏的，重试也没用，记日志。",
                99: "跳过这一条，继续下一条。注意没有返回 RECONSUME_LATER，等于丢弃。",
                100: "catch 结束。",
                101: "消息体是 null，或者缺 resumeId。",
                102: "同样记日志。",
                103: "跳过。",
                104: "if 结束。",
                105: "交给 handle 真正处理。如果它说要重试。",
                106: "立刻返回重试，不再处理这一批剩下的（其实只有一条）。",
                107: "if 结束。",
                108: "for 结束。",
                109: "全部处理完，告诉 Broker 可以记账了。",
                110: "方法结束。",
            },
        },
        {
            "name": "handle(MessageExt, ExtractMessage)　核心",
            "range": (112, 192),
            "what": "处理一条解析消息：加锁 → 查状态 → 调 Python → 写回画像 → 触发打分。失败按可重试/不可重试分流。",
            "called_by": "onMessages",
            "inputs": "msg 原始消息（拿重试次数）；body 解析好的消息体",
            "outputs": "CONSUME_SUCCESS 或 RECONSUME_LATER",
            "fails": "任何异常都不往外抛，转成业务状态（FAILED 或重试）",
            "lines": {
                112: "方法签名。返回值决定这条消息是结束还是重投。",
                113: "从消息体拿简历 id。",
                114: "这条消息已经被重投过几次（RocketMQ 维护的）。",
                115: "attempt 是「第几次尝试」，从 1 开始，给人看的。",
                116: "锁的 key：`resume:lock:{简历id}`。按简历加锁，不是按消息。",
                118: "尝试加锁，120 秒后自动过期。拿到返回 token，拿不到返回 null。",
                119: "没拿到锁。",
                120: "说明另一个线程正在处理这份简历，记一条日志。",
                121: "直接返回成功——不是失败，是「已经有人在做了」，不该重投。",
                122: "if 结束。",
                124: "开始 try。注意 finally 里一定会解锁。",
                125: "查简历当前状态。",
                126: "简历不存在（可能被删了）。",
                127: "记警告。",
                128: "丢弃这条消息，返回成功——重投也还是不存在。",
                129: "if 结束。",
                130: "已经是 EXTRACTED（解析完成）。",
                131: "这是第二层幂等：上一次处理成功但 ACK 丢了，Broker 又投了一次。",
                132: "直接返回成功，不重复调 AI。",
                133: "if 结束。",
                135: "把状态改成 PARSING，让前端显示「解析中」。",
                136: "同步写 Redis 缓存，前端轮询立刻能看到。",
                138: "记录开始时间，用于算耗时。",
                139: "开始内层 try——只包住「调 AI + 写回」这一段。",
                140: "从磁盘读 PDF 字节。路径是上传时存的相对路径。",
                141: "调 Python 的 /extract：传 PDF 字节和文件名，拿回画像 JSON、原始文本、token 数。",
                143: "把画像 JSON 字符串解析成 JsonNode，为了下面取姓名电话。",
                144: "取姓名，没有就是 null。",
                145: "取手机。",
                146: "取邮箱。",
                147: "算这次调用的总耗时（含读文件、网络、Python 处理）。",
                149: "一次更新五样东西：画像 JSON、原文、耗时、prompt 版本、联系方式。SQL 里用 COALESCE，不会把已有值覆盖成 null。",
                150: "联系方式作为参数传进去。",
                152: "写一条 AI 调用流水（task=EXTRACT，成功）。",
                154: "状态改成 EXTRACTED，写缓存。",
                155: "把画像也缓存一份（1 小时），详情页优先读缓存。",
                158: "关键一步：这份简历如果有等待中的投递，推进打分队列。返回推进了几条。",
                160: "完成日志：耗时、token、姓名、触发了几条打分。",
                161: "填参数。",
                162: "填参数。",
                163: "返回成功，Broker 记账。",
                165: "捕获 AI 异常（AiException 带错误码和「可不可重试」的标记）。",
                166: "是不是最后一次尝试。",
                167: "不可重试（比如 PDF 没有文本层、Schema 反复不合规），或者已经到重试上限。",
                168: "错误信息截断到 480 字，数据库列有限长。",
                169: "简历判 FAILED，等它的投递也一并判失败。",
                170: "写失败流水，成功率统计要用。",
                171: "错误日志，带错误码。",
                172: "填参数。",
                173: "返回成功——因为已经判失败了，重投也没意义。",
                174: "if 结束。",
                175: "可重试且没到上限，记警告。",
                176: "填参数。",
                177: "返回重试，Broker 会延迟后再投。",
                178: "捕获其他异常（不是 AI 抛的，比如数据库连接断了）。",
                179: "是不是最后一次。",
                180: "最后一次。",
                181: "判失败，错误信息加前缀区分来源。",
                182: "错误日志，带堆栈。",
                183: "返回成功，结束。",
                184: "if 结束。",
                185: "还能重试。",
                186: "填参数。",
                187: "返回重试。",
                188: "catch 结束。",
                189: "finally：无论成功失败，都要解锁。",
                190: "用 token 解锁——只有加锁的人才能解，防止误删别人的锁。",
                191: "finally 结束。",
                192: "方法结束。",
            },
        },
        {
            "name": "promoteWaitingApplications(long)　接力",
            "range": (198, 217),
            "what": "简历解析完了，把「等这份简历」的投递记录推进打分队列。这是异步链路的接力点。",
            "called_by": "handle（解析成功后）",
            "inputs": "resumeId 刚解析完的简历",
            "outputs": "int 推进了几条投递",
            "fails": "发消息失败会把记录退回 WAITING，留给对账任务",
            "lines": {
                198: "私有方法。返回推进成功的条数。",
                199: "查所有还停在 WAITING、且用的是这份简历的投递。",
                200: "计数器。",
                201: "逐条处理。",
                202: "原子抢占：带 `AND status='WAITING'` 的 UPDATE，影响 1 行才算抢到。",
                203: "没抢到，说明别的线程已经处理了，跳过。",
                204: "if 结束。",
                205: "开始 try。",
                206: "发打分消息到 match-topic。",
                207: "消息体：消息 id、投递 id、简历 id、岗位 id。",
                208: "时间戳。",
                209: "推进数 +1。",
                210: "捕获发送异常。",
                211: "发不出去就把状态改回 WAITING，交给对账任务重来。",
                212: "不回退的话，这条记录会永远卡在 SCORING。",
                213: "记错误日志。",
                214: "catch 结束。",
                215: "for 结束。",
                216: "返回推进条数，进日志。",
                217: "方法结束。",
            },
        },
        {
            "name": "markFailed(long, String)　失败收尾",
            "range": (220, 227),
            "what": "解析彻底失败：简历判 FAILED，等它的投递也一并判失败，别让 HR 看到永远转圈的记录。",
            "called_by": "handle（不可重试或重试耗尽时）",
            "inputs": "resumeId；err 错误信息（已截断）",
            "outputs": "无返回值",
            "lines": {
                220: "私有方法。",
                221: "简历状态改 FAILED，同时写入错误信息，前端能显示失败原因。",
                222: "同步 Redis 缓存，第四个参数是姓名，失败时没有就传 null。",
                223: "把等这份简历的投递全部判失败，返回影响行数。",
                224: "有受影响的记录。",
                225: "记一条警告，带条数——方便判断一次失败牵连了多少人。",
                226: "if 结束。",
                227: "方法结束。",
            },
        },
        {
            "name": "logExtractCall(...)　成功流水",
            "range": (232, 244),
            "what": "把这次成功的 AI 调用记进 ai_call_log：模型、token、耗时。",
            "called_by": "handle（解析成功后）",
            "inputs": "resumeId、调用结果 outcome、耗时",
            "outputs": "无返回值",
            "lines": {
                232: "私有方法。",
                233: "新建流水实体。",
                234: "任务类型：EXTRACT。统计时按这个字段分组。",
                235: "关联的简历 id。",
                236: "用的哪个模型，从 Python 返回里带回来的。",
                237: "prompt 版本，换版本后能对比效果。",
                238: "输入 token 数。",
                239: "输出 token 数。",
                240: "端到端耗时（含读文件、网络）。",
                241: "抽取没有缓存，固定 0。",
                242: "1 表示成功。",
                243: "写入，失败不影响业务。",
                244: "方法结束。",
            },
        },
        {
            "name": "logExtractFailure(...)　失败流水",
            "range": (247, 260),
            "what": "失败也记一条，否则「成功率」只能靠翻日志数。",
            "called_by": "handle（不可重试或重试耗尽时）",
            "inputs": "resumeId、AI 异常、耗时",
            "outputs": "无返回值",
            "lines": {
                247: "私有方法。",
                248: "新建流水实体。",
                249: "任务类型还是 EXTRACT。",
                250: "关联简历。",
                251: "失败时拿不到模型名，写 unknown。",
                252: "prompt 版本同样 unknown。",
                253: "失败没有 token 消耗。",
                254: "同上。",
                255: "耗时还是要记，能看出是在哪一步失败的。",
                256: "没有缓存命中。",
                257: "0 表示失败。",
                258: "错误码，比如 2001 网络、2002 额度、2003 Schema。",
                259: "写入。",
                260: "方法结束。",
            },
        },
        {
            "name": "saveQuietly(AiCallLog)　工具",
            "range": (263, 269),
            "what": "写流水，失败只告警。流水是观测数据，不能影响业务。",
            "called_by": "logExtractCall、logExtractFailure",
            "inputs": "row 流水实体",
            "outputs": "无返回值",
            "lines": {
                263: "私有方法。",
                264: "开始 try。",
                265: "插入 ai_call_log。",
                266: "捕获任何异常。",
                267: "只记警告，不往上抛。",
                268: "catch 结束。",
                269: "方法结束。",
            },
        },
        {
            "name": "textOf(JsonNode, String)　工具",
            "range": (271, 277),
            "what": "从画像里安全地取一个文本字段，缺失返回 null。",
            "called_by": "handle 取姓名、手机、邮箱",
            "inputs": "node 画像 JSON；field 字段名",
            "outputs": "String 或 null",
            "lines": {
                271: "私有静态方法。",
                272: "整个画像都是 null。",
                273: "返回 null。",
                274: "if 结束。",
                275: "path 取子节点，字段不存在时返回 MissingNode，不会抛异常。",
                276: "缺失或 JSON null 都返回 null，否则转成文本。",
                277: "方法结束。",
            },
        },
        {
            "name": "truncate(String, int)　工具",
            "range": (279, 284),
            "what": "截断字符串，防止超长内容把数据库列撑爆。",
            "called_by": "错误信息落库前",
            "inputs": "s 原串；max 上限",
            "outputs": "String 或 null",
            "lines": {
                279: "私有静态方法。",
                280: "null。",
                281: "原样返回 null。",
                282: "if 结束。",
                283: "没超长就原样，超长截断。",
                284: "方法结束。",
            },
        },
        {
            "name": "shutdown()　关闭",
            "range": (286, 292),
            "what": "应用关闭时停掉消费者，释放连接和线程。",
            "called_by": "Spring 容器销毁 Bean 时（@PreDestroy）",
            "inputs": "无",
            "outputs": "无",
            "fails": "关闭异常不处理，进程都要退了",
            "lines": {
                286: "@PreDestroy：Bean 销毁前调用。",
                287: "方法签名。",
                288: "消费者已经启动过。",
                289: "关闭：停止拉取、释放线程、断开连接。",
                290: "日志。",
                291: "if 结束。",
                292: "方法结束。",
            },
        },
    ],
})

# ---------------------------------------------------------------- 2 MatchConsumer
PARTS.append({
    "base": "backend/src/main/java/com/resume/screening/mq",
    "file": "MatchConsumer.java",
    "title": "MatchConsumer",
    "subtitle": "307 行 · 消费打分消息：规则分 + 语义分 + 综合分，写库并更新排行榜",
    "intro": "一条投递进入 SCORING 状态后，消息被这个类消费。它先算规则分（纯 Java，微秒级），"
             "再查语义分缓存或调 LLM，合成综合分写库，最后更新 Redis 排行榜。"
             "打分失败只影响这一条投递，简历本身仍然可用。",
    "principles": [
        {
            "title": "为什么语义分能缓存，解析不能",
            "text": "两者的输入不同，决定了能不能复用。",
            "bullets": [
                "解析的输入是一份 PDF。同一份文件已经用 SHA-256 去重了，根本不会走到第二次，所以不需要缓存。",
                "打分的输入是「画像 + 岗位要求 + prompt 版本」。同一份简历投 5 个岗位，就要打 5 次分，但其中一部分组合可能重复（重试、对账补投、重复指派）。",
                "temperature=0 下，同样的输入给同样的输出。所以缓存是安全的，不会出现「上次 80 这次 60」。",
            ],
        },
        {
            "title": "缓存 key 为什么是「简历 + 岗位」，prompt 版本却放在 value 里",
            "text": "这是个细节，但想清楚了能省很多事。",
            "flow": """
key   = match:semantic:{resumeId}:{jobId}     ← 只这两个
value = { score: 82, reason: "...", promptVersion: "match-v4" }
                          ↑
              取出来时比对版本，不一致就当作未命中，覆盖写回
""",
            "bullets": [
                "如果版本放进 key：`match:semantic:12:3:v4`，那么每换一次 prompt 版本，旧键就永远留在 Redis 里，越积越多。",
                "放 value 里：版本一换，下次读到旧 value 发现对不上，就重新算并覆盖。旧键不会堆积，最多浪费一次读取。",
                "代价：换版本后第一次读会「假命中」，然后发现版本不对再重算。可接受。",
            ],
        },
        {
            "title": "规则分和语义分的分工",
            "text": "两个分数来自完全不同的地方，失败处理也不同。",
            "bullets": [
                "规则分：纯 Java 计算，不依赖任何外部服务。就算 AI 全挂了，它也能算出来。",
                "语义分：调 Python + LLM。可能超时、可能额度不足、可能 schema 不合规。",
                "所以代码里先算规则分（不会失败），再 try 语义分。语义分失败时整条投递判 FAILED，但规则分的结果已经拿到了，日志里能看到。",
            ],
        },
    ],
    "fields": [
        ("props", "MQ 配置 + AI 的 prompt 版本 + 评分权重。"),
        ("jobMapper / resumeMapper", "查岗位和简历，拿打分需要的原始数据。"),
        ("applicationMapper", "查投递、写打分结果、判失败。"),
        ("scoreCalculator", "规则分计算器，纯函数。"),
        ("aiClient", "调 Python 的 /match 接口。"),
        ("boardCache", "打分成功后更新 Redis 排行榜。"),
        ("lock", "按投递 id 加锁，防重复消费。"),
        ("semanticCache", "语义分缓存，同一简历+岗位不重复付费。"),
        ("aiCallLogMapper", "写调用流水。"),
        ("calibrationService", "挑历史录用者做 few-shot 锚点。"),
    ],
    "methods": [
        {
            "name": "afterPropertiesSet()　启动",
            "range": (66, 94),
            "what": "和 ExtractConsumer 几乎一样，只是订阅的 topic 和 group 不同。",
            "called_by": "Spring 容器",
            "inputs": "无",
            "outputs": "无",
            "fails": "启动失败只记日志",
            "lines": {
                66: "@Override。",
                67: "方法签名。",
                68: "MQ 关着就不启动。",
                69: "直接返回。",
                70: "if 结束。",
                71: "创建消费者，group 名是 match 专用的——和 extract 分开，互不影响。",
                72: "NameServer 地址。",
                73: "线程数下限。",
                74: "线程数上限，和下限一样。",
                75: "一次消费 1 条。",
                76: "一次拉 1 条。",
                77: "最大重试次数。",
                78: "开始 try。",
                79: "订阅打分 topic。",
                80: "注册监听器。",
                81: "启动。",
                82: "保存实例。",
                83: "启动日志。",
                84: "填参数。",
                85: "填参数。",
                86: "捕获启动异常。",
                87: "记错误。",
                88: "开始 try。",
                89: "关闭半开资源。",
                90: "捕获关闭异常。",
                91: "忽略。",
                92: "catch 结束。",
                93: "catch 结束。",
                94: "方法结束。",
            },
        },
        {
            "name": "onMessages(...)　批量入口",
            "range": (96, 114),
            "what": "解析消息体，交给 handle；遇到需要重试的立刻返回。",
            "called_by": "RocketMQ 客户端",
            "inputs": "messages 消息列表；context 上下文",
            "outputs": "CONSUME_SUCCESS / RECONSUME_LATER",
            "lines": {
                96: "方法签名。",
                97: "遍历消息。",
                98: "声明消息体。",
                99: "开始 try。",
                100: "字节转字符串，反序列化成 MatchMessage。",
                101: "捕获解析异常。",
                102: "坏消息，记日志。",
                103: "跳过。",
                104: "catch 结束。",
                105: "消息体为空或缺 applicationId。",
                106: "记日志。",
                107: "跳过。",
                108: "if 结束。",
                109: "交给 handle。",
                110: "要重试就立刻返回。",
                111: "if 结束。",
                112: "for 结束。",
                113: "全部成功。",
                114: "方法结束。",
            },
        },
        {
            "name": "handle(MessageExt, MatchMessage)　核心",
            "range": (116, 240),
            "what": "一条投递的完整打分：加锁 → 校验 → 算规则分 → 查缓存或调 LLM → 合成 → 写库 → 更新排行榜。",
            "called_by": "onMessages",
            "inputs": "msg 原始消息；body 消息体（applicationId 等）",
            "outputs": "CONSUME_SUCCESS 或 RECONSUME_LATER",
            "fails": "AI 失败按可重试/不可重试分流；其他异常同样处理",
            "lines": {
                116: "方法签名。",
                117: "从消息体拿投递 id。",
                118: "已经被重投过几次。",
                119: "第几次尝试，从 1 开始。",
                120: "锁的 key：`match:lock:{投递id}`。",
                122: "加锁，120 秒过期。",
                123: "没抢到。",
                124: "说明有别的线程在处理这条投递。",
                125: "返回成功，不重投。",
                126: "if 结束。",
                128: "开始 try，finally 解锁。",
                129: "查投递记录。",
                130: "记录不存在。",
                131: "记警告。",
                132: "丢弃消息。",
                133: "if 结束。",
                134: "已经是 SCORED。",
                135: "第二层幂等：上次处理成功但 ACK 丢了。",
                136: "直接返回，不重复花钱。",
                137: "if 结束。",
                139: "查岗位。",
                140: "查简历。",
                141: "有一个不存在（被删了）。",
                142: "拼错误原因，区分是哪个没了。",
                143: "投递判 FAILED。",
                144: "返回，消息不重投。",
                145: "if 结束。",
                146: "简历还没解析完。",
                147: "判失败，提示重新解析。",
                148: "返回。",
                149: "if 结束。",
                151: "解析画像 JSON。",
                152: "画像为空（可能解析过但字段丢了）。",
                153: "判失败。",
                154: "返回。",
                155: "if 结束。",
                157: "记录开始时间。",
                158: "算规则分：学历 40 + 年限 30 + 技能 30。纯内存，不会失败。",
                159: "加分技能列表，评分时一起传给模型参考。",
                161: "开始内层 try——只包住 AI 调用这一段。",
                162: "当前 prompt 版本，缓存要比对它。",
                163: "标记这次是否命中缓存，写流水用。",
                164: "用了几个锚点，日志用。",
                165: "语义分结果的容器。",
                167: "查缓存：同一份简历投同一个岗位，画像和岗位要求都没变时不必重复付费。",
                168: "get 的三个参数：简历 id、岗位 id、prompt 版本。",
                169: "版本在 value 里比对，不在 key 里。",
                170: "命中缓存。",
                171: "标记命中。",
                172: "用缓存的值构造结果，token 数全是 0，model 标记为 cache。",
                173: "分数和理由来自缓存。",
                174: "prompt 版本沿用当前配置。",
                175: "没命中。",
                176: "有历史录用记录就挑 3 个当参照，把分数尺度锚住。",
                177: "挑锚点：先走向量相似度，失败退本地相似度，都没有就返回空。",
                178: "参数：岗位、当前简历、画像。",
                179: "调 LLM 打分，把岗位标题、JD、必备技能、加分技能、画像、锚点一起传过去。",
                180: "岗位标题。",
                181: "JD 全文 + 技能 + 画像 + 锚点。",
                182: "记下用了几个锚点。",
                183: "写缓存，下次同一组合直接命中。",
                184: "key 只用简历+岗位，版本放 value。",
                185: "分数、理由、版本一起写进去。",
                186: "if 结束。",
                188: "规则分转 BigDecimal，后面要做精确乘法。",
                189: "语义分同样转。",
                190: "综合分 = 规则分 × 权重 + 语义分 × 权重。",
                191: "两个 multiply 分别算。",
                192: "保留 2 位小数，四舍五入。",
                194: "一次更新投递记录：三个分数、命中技能、缺失技能、理由、状态改成 SCORED。",
                195: "三个分数。",
                196: "命中技能序列化成 JSON 存库。",
                197: "缺失技能。",
                198: "AI 给的理由。",
                200: "更新 Redis 排行榜：ZADD board:{jobId} score resumeId。",
                202: "算耗时。",
                203: "写 AI 调用流水（命中缓存也写，cacheHit=1、token=0）。",
                205: "完成日志，把分项分都打出来，排查时一眼看到短板在哪。",
                206: "填参数。",
                207: "填参数。",
                208: "学历分、年限分、技能分。",
                209: "规则分、语义分、综合分。",
                210: "耗时、是否命中缓存、用了几个锚点。",
                211: "返回成功。",
                213: "捕获 AI 异常。",
                214: "是不是最后一次尝试。",
                215: "不可重试或已到上限。",
                216: "投递判 FAILED，错误信息带前缀。",
                217: "写失败流水。",
                218: "填参数。",
                219: "错误日志。",
                220: "填参数。",
                221: "返回成功，结束。",
                222: "if 结束。",
                223: "可重试，记警告。",
                224: "填参数。",
                225: "返回重试。",
                226: "catch 结束。",
                228: "捕获其他异常（数据库、序列化等）。",
                229: "是不是最后一次。",
                230: "最后一次。",
                231: "判失败。",
                232: "错误日志带堆栈。",
                233: "返回成功。",
                234: "if 结束。",
                235: "还能重试。",
                236: "填参数。",
                237: "返回重试。",
                238: "finally：一定解锁。",
                239: "用 token 解锁。",
                240: "方法结束。",
            },
        },
        {
            "name": "fail(long, String)　工具",
            "range": (242, 244),
            "what": "把投递标记成失败，写入原因。",
            "called_by": "handle 里多处",
            "inputs": "applicationId；errorMsg 已截断的错误信息",
            "outputs": "无返回值",
            "lines": {
                242: "私有方法。",
                243: "状态改 FAILED，同时写错误信息，前端能看到为什么失败。",
                244: "方法结束。",
            },
        },
        {
            "name": "logMatchCall(...)　成功流水",
            "range": (249, 264),
            "what": "记一次打分调用。命中缓存也要记，否则命中率的分母是错的。",
            "called_by": "handle（打分成功后）",
            "inputs": "投递 id、岗位 id、简历 id、结果、耗时、是否命中缓存",
            "outputs": "无返回值",
            "lines": {
                249: "私有方法。",
                250: "新建流水实体。",
                251: "任务类型 MATCH。",
                252: "关联投递。",
                253: "关联岗位。",
                254: "关联简历。",
                255: "模型名，缓存命中时是 cache。",
                256: "prompt 版本。",
                257: "输入 token，缓存命中时 0。",
                258: "输出 token。",
                259: "耗时。",
                260: "是否命中缓存，1/0。",
                261: "1 表示成功。",
                262: "写入。",
                263: "调用写入。",
                264: "方法结束。",
            },
        },
        {
            "name": "logMatchFailure(...)　失败流水",
            "range": (266, 282),
            "what": "打分失败也记一条，错误码带上，便于统计失败原因分布。",
            "called_by": "handle（AI 失败时）",
            "inputs": "投递、岗位、简历、异常、耗时",
            "outputs": "无返回值",
            "lines": {
                266: "私有方法。",
                267: "新建流水。",
                268: "任务类型 MATCH。",
                269: "关联投递。",
                270: "关联岗位。",
                271: "关联简历。",
                272: "模型 unknown。",
                273: "版本 unknown。",
                274: "没有 token。",
                275: "同上。",
                276: "耗时保留，能看出卡在哪一步。",
                277: "没有缓存命中。",
                278: "0 表示失败。",
                279: "错误码。",
                280: "写入。",
                281: "调用写入。",
                282: "方法结束。",
            },
        },
        {
            "name": "saveQuietly(AiCallLog)　工具",
            "range": (284, 290),
            "what": "写流水，失败只告警。",
            "called_by": "两个 log 方法",
            "inputs": "流水实体",
            "outputs": "无返回值",
            "lines": {
                284: "私有方法。",
                285: "开始 try。",
                286: "插入。",
                287: "捕获异常。",
                288: "只告警。",
                289: "catch 结束。",
                290: "方法结束。",
            },
        },
        {
            "name": "truncate(String, int)　工具",
            "range": (292, 297),
            "what": "截断字符串。",
            "called_by": "错误信息落库前",
            "inputs": "原串、上限",
            "outputs": "String 或 null",
            "lines": {
                292: "私有静态方法。",
                293: "null。",
                294: "返回 null。",
                295: "if 结束。",
                296: "没超长原样，超长截断。",
                297: "方法结束。",
            },
        },
        {
            "name": "shutdown()　关闭",
            "range": (299, 306),
            "what": "应用关闭时停掉消费者。",
            "called_by": "Spring 容器销毁 Bean",
            "inputs": "无",
            "outputs": "无",
            "lines": {
                299: "@PreDestroy。",
                300: "方法签名。",
                301: "启动过才需要关。",
                302: "关闭。",
                303: "日志。",
                304: "if 结束。",
                305: "方法结束。",
                306: "类结束。",
            },
        },
    ],
})

# ---------------------------------------------------------------- 3 SecurityConfig
PARTS.append({
    "base": "backend/src/main/java/com/resume/screening/security",
    "file": "SecurityConfig.java",
    "title": "SecurityConfig",
    "subtitle": "91 行 · 谁免登录、谁要身份、认证失败返回什么",
    "intro": "Spring Security 的配置类，不写业务逻辑。它做三件事："
             "定义密码加密器、规定哪些路径放行哪些要登录、把自定义的 JWT 过滤器插进安全链。",
    "principles": [
        {
            "title": "JWT 是什么：一张盖了章的身份卡",
            "text": "JWT 是三段用点连起来的字符串，形如 `xxxxx.yyyyy.zzzzz`。"
                    "三段分别是头、载荷、签名，前两段只是 Base64 编码（不是加密，谁都能解开看）。",
            "flow": """
eyJhbGciOiJIUzI1NiJ9  .  eyJzdWIiOiJociIsInJvbGUiOiJIUiJ9  .  4pcPyMD69...
        ↑                          ↑                              ↑
     header                     payload                       signature
   用什么算法                  用户名、角色、过期时间          用密钥做的签名
   （能看）                    （能看，别放密码）              （改一个字就验不过）
""",
            "bullets": [
                "「能看」意味着不能往 payload 里放密码、身份证号。本项目只放用户名、角色、版本号、过期时间。",
                "「签名」保证别人改不了。改了 payload 里的角色，签名就对不上，服务端直接拒。",
                "所以 JWT 不是「加密传输」，是「防篡改」。真需要保密得走 HTTPS。",
            ],
        },
        {
            "title": "为什么用无状态 JWT，不用 Session",
            "text": "Session 是「服务端记着谁登录了」，JWT 是「客户端自己带着凭证」。",
            "flow": """
【Session】
  登录 → 服务端建 session，存内存/Redis → 返回 sessionId（Cookie）
  每次请求 → 带 sessionId → 服务端查「这个 id 对应谁」

【JWT】
  登录 → 服务端签名发一张票 → 客户端存起来
  每次请求 → 带票 → 服务端验签，直接从票里读出「你是谁」
""",
            "bullets": [
                "好处一：服务端不用存。多实例部署时不需要「粘性会话」或共享 Session。",
                "好处二：跨端方便。App、小程序、浏览器都能带同一个 Authorization 头。",
                "代价：票签发出去就收不回来。这是 JWT 最大的坑，下一节讲怎么解决。",
            ],
        },
        {
            "title": "无状态怎么撤销：token_version",
            "text": "这是本项目对「JWT 收不回来」的答案。",
            "flow": """
用户表加一列 token_version，默认 0

登录：签发 token，里面写 ver = 当前版本号（0）
请求：过滤器验签后，查库拿当前版本号，和 token 里的比对

改密码：token_version = token_version + 1  → 变成 1
下一次请求：token 里是 0，库里是 1 → 对不上 → 401，请重新登录
""",
            "bullets": [
                "代价：每个带 token 的请求多查一次库。唯一索引，微秒级，这个量级完全划算。",
                "副作用：改密码会把所有设备踢下线（包括当前这台）。这是预期行为。",
                "为什么不维护「黑名单」：黑名单要存到 token 过期为止，还得清理，比版本号麻烦。",
            ],
        },
        {
            "title": "过滤器在安全链的哪个位置",
            "text": "Spring Security 是一串过滤器，请求依次经过。我们的 JWT 过滤器插在"
                    "「用户名密码认证过滤器」之前——因为不用表单登录，要在它之前把身份塞进上下文。",
            "flow": """
请求 → [CORS] → [JwtAuthFilter] → [UsernamePasswordAuthenticationFilter]
                                        ↑ 本项目禁用了表单登录，这个不干活
       → [授权规则 authorizeHttpRequests] → Controller
                        ↑
              在这里判断：这个路径要不要身份、角色够不够
""",
        },
    ],
    "fields": [
        ("jwtService", "签发和校验 token。"),
        ("json", "把错误响应写成 JSON。"),
        ("corsConfigurationSource", "跨域配置，从 WebConfig 来。"),
        ("userMapper", "传给 JwtAuthFilter，用来查用户状态和版本号。"),
    ],
    "methods": [
        {
            "name": "passwordEncoder()",
            "range": (47, 51),
            "what": "定义密码加密器，BCrypt。注册成 Bean 后，AuthService 注入的就是它。",
            "called_by": "Spring 容器启动时调用一次，结果放进容器",
            "inputs": "无",
            "outputs": "PasswordEncoder 实例",
            "lines": {
                47: "@Bean：这个方法返回的对象交给 Spring 管理。",
                48: "方法签名。",
                49: "默认 strength=10，单次哈希约几十毫秒。太高会拖慢登录，太低挡不住爆破。",
                50: "BCrypt 每次加密都用随机盐，同一密码两次结果不同，但都能被 matches 校验。",
                51: "方法结束。",
            },
        },
        {
            "name": "securityFilterChain(HttpSecurity)　核心",
            "range": (53, 78),
            "what": "配置整条安全链：关掉不需要的、开启 JWT、规定放行名单和角色要求。",
            "called_by": "Spring 容器启动时",
            "inputs": "http Spring 注入的配置构造器",
            "outputs": "SecurityFilterChain",
            "lines": {
                53: "@Bean。",
                54: "方法签名。throws 是因为 build() 可能抛异常。",
                55: "开始链式配置。",
                56: "注释：身份只走 Authorization 头，不靠 Cookie。",
                57: "关掉 CSRF。CSRF 攻击依赖浏览器自动带 Cookie，我们不用 Cookie，所以不存在这个攻击面。",
                58: "开启 CORS，用 WebConfig 里的配置。前端 5173/8088 跨域访问 8080 需要它。",
                59: "关掉表单登录——不需要登录页，登录走 /api/auth/login。",
                60: "关掉 HTTP Basic——不需要弹浏览器原生登录框。",
                61: "STATELESS：不创建 Session。每个请求都靠 token 自证身份。",
                62: "开始配授权规则。",
                63: "注释：CORS 预检不带 token。",
                64: "OPTIONS 请求全部放行。浏览器发预检时不带 Authorization，拦了会导致跨域失败。",
                65: "登录接口放行——不放行谁也进不来。",
                66: "求职者公开接口放行：看岗位、投简历本来就不该登录。",
                67: "/error 放行。拦了的话，404 会被改写成 401，排查时很迷惑。",
                68: "注释：后台接口。",
                69: "/api/** 其余全部要求 HR 或 ADMIN 角色。hasAnyRole 会自动加 ROLE_ 前缀。",
                70: "注释：兜底。",
                71: "非 /api 的路径也要求登录。本项目后端不提供静态资源，这条主要是兜底。",
                72: "配置异常处理。",
                73: "未认证（没带 token / token 无效）→ 401。",
                74: "已认证但角色不够 → 403。",
                75: "把自定义过滤器插到安全链里。new 而不是注入，见 JwtAuthFilter 的类注释。",
                76: "插在「用户名密码认证过滤器」之前。",
                77: "构建并返回。",
                78: "方法结束。",
            },
        },
        {
            "name": "writeError(HttpServletResponse, ErrorCode)　私有",
            "range": (84, 89),
            "what": "把错误写成项目统一的 JSON 格式。Security 链上的异常不走全局异常处理器，必须自己写。",
            "called_by": "securityFilterChain 里两个 handler 回调",
            "inputs": "response 响应对象；code 错误码枚举",
            "outputs": "无返回值，直接写响应体",
            "lines": {
                84: "私有方法。throws IOException 因为写 response 可能失败。",
                85: "设置 HTTP 状态码，401 或 403。",
                86: "Content-Type 设成 application/json。",
                87: "字符集 UTF-8，否则中文错误信息会乱码。",
                88: "把 ApiResponse 序列化成 JSON 写回去，格式和正常接口一致，前端不用特殊处理。",
                89: "方法结束。",
            },
        },
    ],
})

# ---------------------------------------------------------------- 4 JwtAuthFilter
PARTS.append({
    "base": "backend/src/main/java/com/resume/screening/security",
    "file": "JwtAuthFilter.java",
    "title": "JwtAuthFilter",
    "subtitle": "94 行 · 从 Authorization 头还原身份，顺便校验账号状态和 token 版本",
    "intro": "每个请求都会经过它。有 token 就验签、查库、比对版本，把身份塞进 SecurityContext；"
             "没 token 或 token 无效就当匿名放过去，由后面的授权规则决定拦不拦。"
             "这个「失败也放行」的设计很重要，公开接口才能带着过期 token 正常访问。",
    "fields": [
        ("PREFIX", "固定字符串 \"Bearer \"，Authorization 头的格式是 `Bearer xxx`。"),
        ("jwtService", "验签和解析 token。"),
        ("userMapper", "查用户状态和版本号。这是「JWT 能撤销」的关键一步。"),
    ],
    "methods": [
        {
            "name": "doFilterInternal(...)　每个请求都走",
            "range": (46, 56),
            "what": "从请求头取 token，能解析就认证，解析不了就放过去。",
            "called_by": "Servlet 过滤器链（每个 HTTP 请求）",
            "inputs": "request / response / chain",
            "outputs": "无返回值，副作用是往 SecurityContext 里塞身份",
            "fails": "任何解析失败都静默跳过，不在这里返回 401",
            "lines": {
                46: "@Override：实现 OncePerRequestFilter 的抽象方法，保证一个请求只走一次。",
                47: "方法签名第一行。",
                48: "三个参数：请求、响应、过滤器链。",
                49: "throws ServletException, IOException 是接口要求。",
                50: "取 Authorization 头，可能为 null。",
                51: "有值，且以 \"Bearer \" 开头。",
                52: "砍掉前缀，拿到纯 token，trim 去掉可能的首尾空格。",
                53: "解析。解析成功才执行 authenticate；失败什么都不做。",
                54: "if 结束。",
                55: "无论认证成功与否，都继续往下走。授权规则会决定这个请求能不能到 Controller。",
                56: "方法结束。",
            },
        },
        {
            "name": "authenticate(Claims)　核心",
            "range": (58, 92),
            "what": "拿 token 里的用户名查库：用户存在、状态启用、版本号一致，三者都过才认证。",
            "called_by": "doFilterInternal（token 解析成功后）",
            "inputs": "claims 已验签的 JWT 载荷",
            "outputs": "无返回值，成功时设置 SecurityContext",
            "fails": "查库异常按未认证处理（fail-closed），不放行无法验证的身份",
            "lines": {
                58: "私有方法。",
                59: "subject 里存的是用户名。",
                60: "用户名为空或全空格。",
                61: "直接返回，不认证。",
                62: "if 结束。",
                64: "声明用户变量。",
                65: "开始 try——查库可能失败。",
                66: "按用户名查一条，只 select 需要的五个字段，不查密码哈希。",
                67: "select 指定列，避免把 password_hash 读到内存里。",
                68: "五个字段：id、用户名、角色、状态、版本号。",
                69: "条件 WHERE username = ?。",
                70: "捕获查库异常。",
                71: "注释：fail-closed，宁可让人重新登录，也不放行无法验证的 token。",
                72: "这是安全设计的默认姿势——不确定的时候选择拒绝，不是放行。",
                73: "记警告日志，带用户名和错误。",
                74: "返回，不认证。",
                75: "catch 结束。",
                77: "用户不存在，或者状态不是 1（启用）。",
                78: "记 debug 日志：账号被删或被禁用，token 作废。",
                79: "返回。",
                80: "if 结束。",
                81: "库里没有版本号（null）。",
                82: "或者 token 里的版本号和库里对不上——说明改过密码。",
                83: "记 debug：token 版本不匹配，作废。",
                84: "返回，不认证。",
                85: "if 结束。",
                87: "注释：角色以库里的为准。",
                88: "管理员改了角色，不该等旧 token 过期才生效。所以每次都用库里的值。",
                89: "构造认证对象，第一个参数是 principal（这里放用户名）。",
                90: "第二个参数是密码，JWT 认证不需要，传 null；第三个是权限列表，必须加 ROLE_ 前缀。",
                91: "把认证信息放进 SecurityContext，后面的 Controller 就能用 CurrentUser 取到。",
                92: "方法结束。",
            },
        },
    ],
})

# ---------------------------------------------------------------- 5 JwtService
PARTS.append({
    "base": "backend/src/main/java/com/resume/screening/security",
    "file": "JwtService.java",
    "title": "JwtService",
    "subtitle": "114 行 · 签发 token、验签解析、读版本号",
    "intro": "纯工具类，不碰数据库、不碰业务。签发时把用户名、角色、版本号、过期时间写进去；"
             "解析时验签 + 检查过期 + 检查有没有 exp 字段。任何异常都返回 empty，不往上抛。",
    "fields": [
        ("CLAIM_ROLE / CLAIM_VERSION", "token 里两个自定义字段的名字：role 和 ver。"),
        ("MIN_KEY_BYTES", "密钥最少 32 字节。HS256 要求 256 位，短了 jjwt 会拒绝签名。"),
        ("key", "签名密钥，构造时从配置读，之后不再变。"),
        ("ttl", "有效期，从配置读，最少 1 小时。"),
    ],
    "methods": [
        {
            "name": "JwtService(AppProperties)　构造",
            "range": (38, 48),
            "what": "读配置里的密钥和有效期。密钥太短直接让启动失败，不要等第一次签发出错。",
            "called_by": "Spring 创建 Bean 时",
            "inputs": "props 配置类",
            "outputs": "无",
            "fails": "密钥为空或不足 32 字节 → IllegalStateException，应用启动中断",
            "lines": {
                38: "构造方法。",
                39: "从配置读密钥字符串。",
                40: "密钥为空，或者字节数不够 32。",
                41: "注释：与其让 jjwt 抛看不懂的 WeakKeyException，不如启动就说清楚。",
                42: "抛异常，带明确的提示。",
                43: "提示里说明要求（HS256 需要 256 bit）。",
                44: "以及当前长度，方便排查。",
                45: "if 结束。",
                46: "把字符串转成 HMAC-SHA 密钥对象。后面签发和验签都用它。",
                47: "有效期，Math.max(1, ...) 保证至少 1 小时，防止配置写成 0 导致 token 一签发就过期。",
                48: "构造方法结束。",
            },
        },
        {
            "name": "issue(String, String, int)　签发",
            "range": (54, 64),
            "what": "生成 token：用户名做 subject，角色和版本号做自定义 claim，加上签发时间和过期时间，最后签名。",
            "called_by": "AuthService.login",
            "inputs": "username 用户名；role 角色；tokenVersion 当前版本号",
            "outputs": "String 三段式 JWT",
            "lines": {
                54: "公开方法。",
                55: "当前时间，签发时间和过期时间都基于它。",
                56: "JWT 构造器。",
                57: "subject：用户名。规范字段，解析时用 getSubject() 取。",
                58: "自定义字段 role。",
                59: "自定义字段 ver：签发时的版本号。改密码后库里 +1，这张票就对不上了。",
                60: "签发时间 iat。",
                61: "过期时间 exp = 现在 + ttl。",
                62: "用密钥签名。算法由密钥长度推断（32 字节 → HS256）。",
                63: "压成三段式字符串。",
                64: "方法结束。",
            },
        },
        {
            "name": "parse(String)　验签",
            "range": (73, 94),
            "what": "校验签名和有效期，通过就返回载荷；任何问题都返回 empty。",
            "called_by": "JwtAuthFilter.doFilterInternal",
            "inputs": "token 字符串",
            "outputs": "Optional<Claims>",
            "fails": "不抛异常，签名错、过期、格式错、缺 exp 全部返回 empty",
            "lines": {
                73: "公开方法。",
                74: "token 为空或全空格。",
                75: "返回空。",
                76: "if 结束。",
                77: "开始 try。",
                78: "创建解析器。",
                79: "指定验签密钥——换了密钥，所有旧 token 立刻失效。",
                80: "构建。",
                81: "解析并验签。签名不对会抛 JwtException。",
                82: "取出载荷（payload）。",
                83: "注释：exp 在 JWT 规范里是可选的。",
                84: "本服务只签发带 exp 的 token，缺 exp 的一律不认——否则等于留了个永久有效的口子。",
                85: "没有过期时间。",
                86: "记 debug 日志。",
                87: "返回空，拒绝。",
                88: "if 结束。",
                89: "校验通过，返回载荷。",
                90: "捕获 JWT 异常和参数异常。",
                91: "记 debug，不记 error——token 过期是常态，不是故障。",
                92: "返回空。",
                93: "catch 结束。",
                94: "方法结束。",
            },
        },
        {
            "name": "ttl()",
            "range": (96, 98),
            "what": "返回有效期，登录接口用它告诉前端「几秒后过期」。",
            "called_by": "AuthService.login",
            "inputs": "无",
            "outputs": "Duration",
            "lines": {
                96: "公开方法。",
                97: "直接返回字段。",
                98: "方法结束。",
            },
        },
        {
            "name": "roleOf(Claims)　静态",
            "range": (100, 103),
            "what": "从载荷里取角色，没有就当 HR。",
            "called_by": "需要从 token 读角色的地方",
            "inputs": "claims 载荷",
            "outputs": "String 角色",
            "lines": {
                100: "公开静态方法。",
                101: "取 role 字段，可能是 null。",
                102: "null 时兜底成 HR，否则转字符串。",
                103: "方法结束。",
            },
        },
        {
            "name": "versionOf(Claims)　静态",
            "range": (109, 112),
            "what": "取 token 里的版本号，没有就按 0 处理。",
            "called_by": "JwtAuthFilter 比对版本",
            "inputs": "claims 载荷",
            "outputs": "int",
            "lines": {
                109: "公开静态方法。",
                110: "取 ver 字段。",
                111: "是数字就转 int，否则返回 0。0 正好等于新用户的初始版本，所以升级前签发的 token 不会在升级瞬间被全部踢掉。",
                112: "方法结束。",
            },
        },
    ],
})

# ---------------------------------------------------------------- 6 上传限流
PARTS.append({
    "base": "backend/src/main/java/com/resume/screening/cache",
    "file": "UploadRateLimiter.java",
    "title": "UploadRateLimiter",
    "subtitle": "40 行 · 按用户名限上传频率，Redis 挂了就放行",
    "intro": "每上传一次就记一次数，超过每分钟上限就抛 429。实现就三行 Redis 操作："
             "INCR 自增、第一次设过期、超了抛异常。",
    "principles": [
        {
            "title": "四种限流算法，为什么选最简单的",
            "text": "限流算法有四种，复杂度和精度递增。",
            "flow": """
① 固定窗口计数器（本项目用的）
   key: ratelimit:upload:hr  →  60 秒内 INCR
   ├─ 简单：两次 Redis 调用
   └─ 缺点：窗口边界可能双倍（59 秒打满 + 61 秒打满）

② 滑动窗口
   ZSet 存每次请求的时间戳，算最近 60 秒有几个
   ├─ 精确
   └─ 缺点：每次请求都要 ZADD + ZREMRANGEBYSCORE + ZCARD

③ 令牌桶
   匀速发令牌，请求来了取一个，桶空了拒绝
   ├─ 允许突发
   └─ 缺点：要维护令牌生成逻辑

④ 漏桶
   请求进桶，匀速流出
   ├─ 绝对平滑
   └─ 缺点：不允许任何突发
""",
            "bullets": [
                "本项目的目标不是「精确控制 QPS」，是「挡住手抖连点和脚本刷」。固定窗口足够。",
                "边界双倍的问题：最坏情况 1 分钟能过 2 倍请求量。对上传接口来说无所谓——它挡的是「一秒点十次」，不是「精确 60 次」。",
                "真要做精确限流，Sentinel 或网关层更合适，不该在业务代码里手写。",
            ],
        },
        {
            "title": "为什么 Redis 挂了要放行（fail-open）",
            "text": "这和 JwtAuthFilter 的处理刚好相反，值得对比。",
            "flow": """
JwtAuthFilter  → 查库失败 → 拒绝（fail-closed）
                  理由：安全。不确定身份时必须拒绝。

RateLimiter    → Redis 失败 → 放行（fail-open）
                  理由：可用性。限流是保护措施，不是业务正确性。
""",
            "bullets": [
                "如果 Redis 挂了就拒绝所有上传，等于「缓存故障升级成业务故障」——本来只是慢一点，变成完全不能用。",
                "被刷的风险呢？Redis 挂了是短时故障，这段时间的请求量不会失控；而且日志里有 warn，能看到。",
                "判断标准：这个检查挂了，是「更不安全」还是「不可用」？安全相关的 fail-closed，体验相关的 fail-open。",
            ],
        },
        {
            "title": "为什么按用户名，不按 IP",
            "text": "三个原因：",
            "bullets": [
                "IP 可以换（代理、手机热点），账号换不了。按账号限，换个 IP 也没用。",
                "办公室、学校共用出口 IP。按 IP 限会把同事的正常操作算到你头上。",
                "身份从 JWT 里取（`CurrentUser.username()`），不读请求头——改头绕不过去。",
            ],
        },
    ],
    "fields": [
        ("redis", "StringRedisTemplate，做 INCR 和 EXPIRE。"),
        ("props", "读配置里的每分钟上限。"),
    ],
    "methods": [
        {
            "name": "check(String userId)",
            "range": (22, 39),
            "what": "记一次上传，超过每分钟上限就抛 429。",
            "called_by": "ResumeService.upload、batchUpload",
            "inputs": "userId 当前登录用户（从 JWT 取）",
            "outputs": "无返回值；超限抛 BizException",
            "fails": "Redis 异常只记警告，放行",
            "lines": {
                22: "公开方法。",
                23: "从配置读每分钟上限，默认值在 application.yml。",
                24: "Redis key：`ratelimit:upload:{用户名}`。",
                25: "开始 try。",
                26: "INCR 自增，返回自增后的值。这是原子操作，多实例并发也不会算错。",
                27: "等于 1 说明这是窗口内的第一次请求。",
                28: "给 key 设 60 秒过期。只在第一次设，避免每次请求都重置过期时间导致永不过期。",
                29: "if 结束。",
                30: "超过上限。",
                31: "抛 429。",
                32: "提示里带上具体上限，用户知道等多久。",
                33: "if 结束。",
                34: "捕获自己抛的业务异常。",
                35: "原样往上抛——这是要返回给用户的，不能被下面的 catch 吞掉。",
                36: "捕获 Redis 异常（连接失败、超时）。",
                37: "只记警告，放行。理由见上面的原理章节。",
                38: "catch 结束。",
                39: "方法结束。",
            },
        },
    ],
})

# ---------------------------------------------------------------- 7 Agent 限流
PARTS.append({
    "base": "backend/src/main/java/com/resume/screening/cache",
    "file": "AgentRateLimiter.java",
    "title": "AgentRateLimiter",
    "subtitle": "62 行 · Agent 查询的双层限流：分钟级 + 日级",
    "intro": "Agent 是全项目最贵的接口，一次问句 3–5 轮 LLM、每轮上千 token。"
             "所以限流做两层：分钟级防连点，日级防通宵刷。实现复用了同一个 hit 方法，只是 key 和窗口不同。",
    "principles": [
        {
            "title": "为什么这个接口要两层限流",
            "text": "一层的限流挡不住两种不同的滥用方式。",
            "flow": """
分钟级：每分钟 5 次
  ├─ 挡住：手抖连点、脚本 1 秒发一次
  └─ 挡不住：每分钟 5 次 × 60 分钟 × 8 小时 = 2400 次

日级：每天 100 次
  ├─ 挡住：通宵慢慢刷
  └─ 这才是真正的成本闸门
""",
            "bullets": [
                "分钟级是体验保护：防止一个人卡住整个系统。",
                "日级是成本保护：算一下，100 次 × 5 轮 × 2000 token ≈ 100 万 token/天。这是能接受的账。",
                "两个都超了，先触发哪个报哪个。报错信息里带「每分钟」还是「每天」，用户知道该等多久。",
            ],
        },
        {
            "title": "两个 key，两个窗口",
            "text": "同一个 hit 方法，参数不同：",
            "flow": """
ratelimit:agent:min:{用户}   limit=5    窗口=60 秒
ratelimit:agent:day:{用户}   limit=100  窗口=24 小时
""",
        },
    ],
    "fields": [
        ("redis", "StringRedisTemplate。"),
        ("props", "读分钟级和日级的上限。"),
    ],
    "methods": [
        {
            "name": "check(String userId)",
            "range": (36, 42),
            "what": "依次检查两层限流，任何一层超了都抛异常。",
            "called_by": "AgentController.query",
            "inputs": "userId 当前用户",
            "outputs": "无返回值；超限抛 BizException",
            "fails": "Redis 异常放行",
            "lines": {
                36: "公开方法。",
                37: "取限流配置。",
                38: "第一层：分钟级 key。",
                39: "上限、窗口 1 分钟、报错用的标签和单位。",
                40: "第二层：日级 key。",
                41: "上限、窗口 1 天。",
                42: "方法结束。",
            },
        },
        {
            "name": "hit(String, int, Duration, String, String)　私有",
            "range": (44, 61),
            "what": "通用计数：INCR → 首次设过期 → 超限抛异常。两层限流共用。",
            "called_by": "check 调用两次",
            "inputs": "key、上限、窗口、标签（每分钟/每天）、单位（次查询）",
            "outputs": "无返回值；超限抛 BizException",
            "fails": "Redis 异常只记警告",
            "lines": {
                44: "私有方法。",
                45: "开始 try。",
                46: "原子自增。",
                47: "窗口内第一次。",
                48: "注释：为什么先 INCR 再 EXPIRE。",
                49: "如果先设过期再 INCR，INCR 失败就会留下一个永不过期的 key。反过来不会。",
                50: "设置过期。",
                51: "if 结束。",
                52: "超过上限。",
                53: "抛 429。",
                54: "提示里带上「每分钟」还是「每天」，以及具体上限。",
                55: "if 结束。",
                56: "捕获业务异常。",
                57: "原样抛出。",
                58: "捕获 Redis 异常。",
                59: "记警告，放行。",
                60: "catch 结束。",
                61: "方法结束。",
            },
        },
    ],
})

# ---------------------------------------------------------------- 8 extract_chain.py
PARTS.append({
    "base": "ai-service/app",
    "file": "extract_chain.py",
    "title": "extract_chain.py",
    "subtitle": "68 行 · 简历纯文本 → 画像 JSON。整个项目最脏的活在这",
    "intro": "Java 把 PDF 读成字节传给 Python，Python 先抽文本层，再用这个链把文本变成结构化画像。"
             "核心是那个 `_SYSTEM` prompt：它规定了「不许猜、不许编、技能要写标准名」。"
             "prompt 写不好，后面打分全是垃圾进垃圾出。",
    "principles": [
        {
            "title": "这个链的完整路径",
            "text": "从一段排版混乱的文字，到一份能算分的 JSON，中间有五步。",
            "flow": """
PDF 字节
  ↓ pypdf 抽文本层（扫描件没有文本层，直接报 1003）
几百到几千字的纯文本
  ↓ _SYSTEM + _user_prompt 拼成一条消息
LLM（DeepSeek，temperature=0）
  ↓ 强制输出 JSON
{"name": "孙磊", "skills": [...], ...}
  ↓ Pydantic 校验（ResumeProfile）
Python 对象
  ↓ normalize_skills：SpringBoot → Spring Boot
最终画像
  ↓ 序列化成 JSON 字符串
Java 存进 resume.parsed_json
""",
        },
        {
            "title": "为什么 prompt 里要放「今天日期」",
            "text": "这是 v1→v2 改的一个真实 bug。",
            "bullets": [
                "简历里常写「2021.05 - 至今」。模型不知道「今」是哪天，算年限时可能直接返回 null。",
                "塞一个 `【今天日期】2026-11-28` 进去，模型就能算出「至今」= 3 年 6 个月。",
                "所以 `_user_prompt` 每次调用都要重新生成——日期会变，不能写死在常量里。",
            ],
        },
        {
            "title": "三条硬约束，每一行都是为了防「模型自作聪明」",
            "text": "LLM 最危险的行为不是答错，是「合理地编」。",
            "flow": """
① 没写的信息返回 null
   学历没写 → null
   ✗ 不要因为"看起来像应届生"就填"本科"

② total_years 只算正式全职
   实习、兼职、竞赛、外包 → 不计入
   应届生只有实习 → 返回 0，不是 null
   "至今" → 按今天日期算，不要返回 null

③ skills 只收明确出现的技术名词
   ✓ Java、Spring Boot、MySQL
   ✗ "编程能力强"、"电商"、"支付"
""",
            "bullets": [
                "第 ① 条防的是「脑补」：画像里多一个编造的学历，规则分直接给 40 分，整个排序就歪了。",
                "第 ② 条防的是「口径不一」：如果实习算进年限，一个实习两年的应届生会被当成两年经验，和真正工作两年的人排在一起。",
                "第 ③ 条防的是「技能注水」：技能命中率是规则分的一部分，收进一堆描述性短语会让分母虚高。",
            ],
        },
        {
            "title": "为什么还要在 Python 侧再归一一次技能名",
            "text": "prompt 里已经要求「SpringBoot → Spring Boot」，为什么代码里还要 `normalize_skills`？",
            "bullets": [
                "prompt 是「软约束」，模型大部分时候遵守，但不是 100%。",
                "`skill_alias.json` 是「硬映射」，Java 侧和 Python 侧共用同一份，保证两边口径一致。",
                "不归一的话，同一个人写了「k8s」和「Kubernetes」，会被算成两个技能，命中率算错。",
            ],
        },
    ],
    "methods": [
        {
            "name": "_SYSTEM　系统提示词",
            "range": (17, 38),
            "what": "给模型的角色设定和三条硬约束。这段文字直接决定画像质量。",
            "called_by": "extract_profile → structured_call",
            "inputs": "无（常量字符串）",
            "outputs": "拼进 messages 的第一条 SystemMessage",
            "lines": {
                17: "角色设定：严谨的抽取引擎。强调「唯一任务」，防止模型自由发挥。",
                18: "空行。",
                19: "「硬约束」三个字是给模型看的——违反即错误输出，不是建议。",
                20: "空行。",
                21: "第 1 条：没出现的信息返回 null。",
                22: "举例：学历没写就 null，不要因为「看起来像应届生」就填本科。",
                23: "举例：电话邮箱没写就 null，不要编。",
                24: "第 2 条：年限只算正式全职。",
                25: "实习、兼职、校内项目、竞赛、外包，全部不计入。",
                26: "「至今」按给定日期算到当前月，不要返回 null。",
                27: "应届生只有实习 → 0，不是 null。0 和 null 在打分里含义不同。",
                28: "只有连起止年月都没有、或明显重叠无法判断时，才返回 null。",
                29: "第 3 条：技能只收明确出现的技术名词。",
                30: "禁止描述性短语：编程能力强、学习能力好、沟通能力佳。",
                31: "禁止业务名词：电商、支付。",
                32: "统一标准写法，给了一串映射示例。",
                33: "其他要求。",
                34: "学历只能取五个值，无法判断时整个 education 返回 null。",
                35: "工作经历倒序，只放正式工作，每段摘要 120 字以内。",
                36: "summary 一句话人物画像，200 字以内，不要复述简历。",
                37: "输出必须是合法 JSON，不要 markdown 代码块，不要解释文字。",
                38: "提示词结束。",
            },
        },
        {
            "name": "_user_prompt(String, dict)",
            "range": (41, 54),
            "what": "拼用户消息：今天日期 + JSON Schema + 简历原文。",
            "called_by": "extract_profile",
            "inputs": "text 简历纯文本；schema_json Pydantic 生成的 JSON Schema",
            "outputs": "String 完整用户消息",
            "lines": {
                41: "私有函数。",
                42: "取今天的日期，格式化成 2026-11-28。每次调用都重新取。",
                43: "用 f-string 拼模板。",
                44: "空行。",
                45: "今天日期，专门用来换算「至今」。",
                46: "空行。",
                47: "把 Schema 也塞进去——让模型知道该输出哪些字段、什么类型。",
                48: "ensure_ascii=False 保证中文不转义，indent=2 让它更易读（模型也更容易照抄结构）。",
                49: "空行。",
                50: "简历文本开始标记。",
                51: "原文。",
                52: "结束标记。用标记包起来，模型不容易把原文里的指令当成任务。",
                53: "空行。",
                54: "最后一句「请输出 JSON」，给个明确的动作指令。",
            },
        },
        {
            "name": "extract_profile(String)",
            "range": (57, 67),
            "what": "调模型抽取画像，再做一次技能归一，返回结果和 token、耗时。",
            "called_by": "main.py 的 /extract 端点",
            "inputs": "raw_text PDF 抽出来的纯文本",
            "outputs": "(ResumeProfile, tokens 字典, 耗时毫秒)",
            "fails": "LLMFailure / SchemaViolation，由上层转成 2002 / 2003",
            "lines": {
                57: "公开函数。返回三元组。",
                58: "docstring 说明返回值。",
                59: "记录开始时间。",
                60: "调通用结构化调用。",
                61: "系统提示词。",
                62: "用户提示词，把 Schema 一起传进去。",
                63: "目标 Pydantic 模型，用于校验和反序列化。",
                64: "结束调用。",
                65: "技能名再归一一次——prompt 是软约束，这里是硬映射。",
                66: "算耗时。",
                67: "返回三元组。",
            },
        },
    ],
})

# ---------------------------------------------------------------- 9 llm.py
PARTS.append({
    "base": "ai-service/app",
    "file": "llm.py",
    "title": "llm.py",
    "subtitle": "110 行 · 一个 LLM 客户端 + 一个「拿结构化结果」的封装",
    "intro": "整个 AI 服务只有这一处调模型。它干三件事：建客户端、让输出符合 Schema、"
             "Schema 不合规时把错误回灌给模型重试一次。网络错误不在这里重试——那是 Java 的事。",
    "principles": [
        {
            "title": "structured_output 是什么",
            "text": "普通调模型，返回的是一段文本，你得自己从里面抠 JSON。"
                    "`with_structured_output` 做的是：告诉模型「必须输出符合这个结构的 JSON」，"
                    "然后自动帮你反序列化成 Pydantic 对象。",
            "flow": """
普通调用：
  llm.invoke("抽简历") → "好的，这是结果：{...}"   ← 要自己找 JSON、处理 markdown 包裹

structured_output：
  runnable = llm.with_structured_output(ResumeProfile)
  runnable.invoke(...) → ResumeProfile 对象       ← 直接用，字段有类型
""",
            "bullets": [
                "Pydantic 模型就是「合同的形状」：哪些字段、什么类型、必填还是可选。",
                "模型不遵守怎么办？`parsing_error` 会有值，代码里据此重试。",
            ],
        },
        {
            "title": "为什么用 json_mode，不用 json_schema",
            "text": "两个不是一回事，能力也不同。",
            "bullets": [
                "`json_schema`：把 Schema 作为 API 参数传给模型，由模型服务端强制约束。最可靠，但 DeepSeek 不支持。",
                "`json_mode`：只要求「输出是合法 JSON」，结构靠 prompt 里塞 Schema 来保证。DeepSeek 支持这个。",
                "所以本项目把 `ResumeProfile.model_json_schema()` 序列化后拼进 user prompt——用提示词代替 API 约束。",
                "代价：模型仍可能输出缺字段的 JSON，所以有 `parsing_error` 和重试。",
            ],
        },
        {
            "title": "为什么 max_retries=0",
            "text": "这是「双层重试」的经典坑。",
            "flow": """
如果这里也重试：
  Java 重试 3 次 × Python 重试 3 次 = 最多 9 次调用
  每次 10 秒超时 → 最坏 90 秒，Java 那边早超时了

实际：
  Python 只试 1 次（网络错误），失败立刻抛
  Java 消费端统一重试，间隔和次数都可控
""",
            "bullets": [
                "重试只能有一层。放 Java 侧是因为那边知道「这条消息重试几次了」，Python 不知道。",
                "注意区分两种重试：网络错误（LLMFailure）直接抛，不重试；Schema 不合规（SchemaViolation）在 Python 内重试 1 次，因为改 prompt 就能修。",
            ],
        },
    ],
    "methods": [
        {
            "name": "get_llm()",
            "range": (24, 35),
            "what": "懒加载一个全局 LLM 客户端，第一次调用时创建，之后复用。",
            "called_by": "structured_call",
            "inputs": "无，配置从 settings 读",
            "outputs": "BaseChatModel 实例",
            "lines": {
                24: "公开函数。",
                25: "声明用了模块级变量。",
                26: "还没创建过。",
                27: "创建 ChatOpenAI。",
                28: "模型名，比如 deepseek-chat。",
                29: "API key。",
                30: "base_url，可以指向 DeepSeek、也可以指向本地 Ollama。",
                31: "温度，配置里是 0——贪心解码，尽量可复现。",
                32: "超时时间，秒。",
                33: "不重试。重试统一交给 Java 消费端，避免双层重试把延迟放大。",
                34: "构造结束。",
                35: "返回实例。第一次创建，之后直接返回同一个。",
            },
        },
        {
            "name": "SchemaViolation / LLMFailure　两个异常",
            "range": (38, 43),
            "what": "区分两种失败：输出不合规、和调用本身失败。对应不同错误码。",
            "called_by": "structured_call 抛出，main.py 捕获",
            "inputs": "异常消息",
            "outputs": "异常实例",
            "lines": {
                38: "类定义。",
                39: "docstring：模型输出不符合 Schema，对应错误码 2003。",
                40: "空类体。",
                42: "另一个异常类。",
                43: "docstring：调用失败/超时，对应 2002。",
            },
        },
        {
            "name": "_token_usage(Any)　私有",
            "range": (46, 59),
            "what": "从模型返回里取 token 用量。兼容两种字段格式。",
            "called_by": "structured_call",
            "inputs": "raw 原始响应对象",
            "outputs": "字典：prompt / completion / total",
            "lines": {
                46: "私有函数。",
                47: "先试 usage_metadata（LangChain 新版本的格式）。",
                48: "有这个字段。",
                49: "返回三个数。",
                50: "输入 token。",
                51: "输出 token。",
                52: "总数。",
                53: "结束。",
                54: "老格式在 response_metadata.token_usage 里，再兜一次。",
                55: "返回同样三个字段。",
                56: "输入。",
                57: "输出。",
                58: "总数。",
                59: "函数结束。",
            },
        },
        {
            "name": "structured_call(...)　核心",
            "range": (62, 109),
            "what": "调模型拿 Pydantic 对象。网络错直接抛，Schema 不合规重试一次（把错误告诉模型）。",
            "called_by": "extract_profile、match_profile",
            "inputs": "system/user prompt、目标 Schema、最多试几次",
            "outputs": "(Pydantic 对象, token 字典)",
            "fails": "LLMFailure（网络/超时/额度）、SchemaViolation（两次都不合规）",
            "lines": {
                62: "公开函数。",
                63: "系统提示词。",
                64: "用户提示词。",
                65: "目标 Pydantic 模型。",
                66: "最多试几次，默认 2。",
                67: "返回值是「对象 + token」。",
                68: "docstring：Schema 不合规重试，网络/超时直接抛。",
                69: "把 LLM 包成「输出结构化对象」的 runnable。`include_raw=True` 表示额外返回原始响应（为了取 token）。",
                70: "两条消息：system + human。",
                72: "记录上一次的错误。",
                73: "循环，最多 schema_attempts 次。",
                74: "记录本次开始时间。",
                75: "开始 try。",
                76: "调用模型。",
                77: "捕获所有异常——网络、超时、鉴权、额度都在这。",
                78: "记错误日志。",
                79: "转成 LLMFailure 抛出，带异常类型。不在这里重试。",
                81: "取原始响应，为了拿 token。",
                82: "取解析错误，None 表示成功。",
                83: "取解析好的对象。",
                85: "统计 token。",
                86: "记日志。",
                87: "第几次尝试、耗时。",
                88: "填参数。",
                89: "填参数。",
                90: "填参数。",
                91: "填参数。",
                92: "结束。",
                94: "没有解析错误，且类型对得上。",
                95: "成功，返回。",
                96: "结束。",
                97: "记录这次失败，包装成 SchemaViolation。",
                98: "记警告。",
                99: "注释：第二轮把错误回灌。",
                100: "在原有消息后面追加一条。",
                101: "新建一条 HumanMessage。",
                102: "把错误信息告诉模型。",
                103: "前半句。",
                104: "错误详情 + 要求只输出 JSON。",
                105: "消息内容结束。",
                106: "消息对象结束。",
                107: "消息列表结束。",
                108: "循环结束——如果还有下一次，就带着这条纠错消息再问一遍。",
                109: "两次都不行，抛 SchemaViolation。",
            },
        },
    ],
})

# ---------------------------------------------------------------- 10 match_chain.py
PARTS.append({
    "base": "ai-service/app",
    "file": "match_chain.py",
    "title": "match_chain.py",
    "subtitle": "110 行 · 语义分的全部口径都在这段 prompt 里",
    "intro": "规则分由 Java 算，语义分由这个链算。它把岗位、候选人画像、以及最多 3 个历史录用者"
             "拼成一条消息，让模型给 0–100 的整数和一个理由。prompt 里最值钱的是「五档 + 档内定位」。",
    "principles": [
        {
            "title": "语义分要经过三次判断",
            "text": "不是「一眼给个分」，是三步：先定档、再定位、最后用锚点校准。",
            "flow": """
第 1 步：定档位
  方向高度一致？ → 85-100
  方向一致？     → 70-84
  部分相关？     → 50-69
  方向不同？     → 30-49
  基本不相关？   → 0-29

第 2 步：档内定位
  命中越多（方向、技术栈、业务量级、加分项）→ 越靠上限
  只有通用能力、一项没中        → 压到下限
  同档两人差距明显              → 分差 ≥ 5

第 3 步：锚点校准
  有历史录用者 → 告诉模型「这个岗位的门槛大概在哪」
  没有 → 模型只能靠通用直觉猜
""",
            "bullets": [
                "没有第 2 步，模型会把所有人都给成 38、38、42、42——档位对了，但排序等于没排。",
                "没有第 3 步，语义分会整体偏低 26.5 分（实测），因为模型不知道这个岗位的门槛在哪。",
                "三步都写进 prompt，是因为这三件事模型不会自发做——必须明确要求。",
            ],
        },
        {
            "title": "为什么明确禁止模型管学历和年限",
            "text": "这是两个分数的分工，不写清楚模型会重复扣分。",
            "flow": """
如果模型也扣学历分：
  候选人本科，岗位要硕士
  规则分扣 25（40 → 15）
  语义分又扣 15（方向其实很匹配）
  → 同一件事被罚了两次，总分失真

所以 prompt 第 2 条写死：
  「学历年限已由系统单独算分，你不要再扣」
  年限只用来判断经验层次，校准评分尺度
""",
        },
        {
            "title": "锚点为什么能起作用",
            "text": "模型不知道「这个岗位的 80 分」是什么水平，但给它三个参照，它就能对齐。",
            "flow": """
没有锚点：
  模型内心："Java 后端？大概 75 吧"（其实是猜的）
  结果：所有候选人挤在 70-80，区分度极低

有锚点：
  【82】硕士学历。7年经验。技能：Java、Spring Boot…
  【78】本科学历。5年经验。技能：Java、MySQL…
  【75】本科学历。4年经验。技能：Java…
  模型：哦，这个岗位的门槛在 75-82 之间
""",
            "bullets": [
                "锚点用的是「当时系统给的语义分」，不是最终综合分——因为要校准的正是语义这个维度。",
                "prompt 里还加了一句警告：如果参照是不同方向，不要因为参照分高就抬高当前候选人。",
            ],
        },
    ],
    "methods": [
        {
            "name": "PROMPT_VERSION + _SYSTEM",
            "range": (9, 44),
            "what": "版本号和评分口径。改任何一句都要递增版本号，否则 Java 侧的缓存会对不上。",
            "called_by": "match_profile",
            "inputs": "无（常量）",
            "outputs": "拼进 SystemMessage",
            "lines": {
                9: "注释：改 prompt 必须递增版本。",
                10: "版本号的作用：Java 侧用它做缓存 key 的一部分。",
                11: "prompt 一改，旧缓存自动失效，不会出现「新 prompt 配旧分数」。",
                12: "v1 → v2 的变更记录。",
                13: "v1 时跨方向的人挤在 38-42，排序等于没排。",
                14: "v2 要求档内拉开，并规定最小分差。",
                15: "v2 → v3：支持注入历史录用者作为锚点。",
                17: "角色设定：资深技术面试官。",
                18: "空行。",
                19: "评分口径标题。",
                20: "空行。",
                21: "第 1 条：只评估经历契合度——做过什么方向、什么技术栈、什么量级。",
                22: "第 2 条：学历年限已由系统单独算，不要再扣。",
                23: "年限只用来判断经验层次，校准尺度，不作为扣分项。",
                24: "第 3 条：判断权重从高到低——方向 > 技术栈 > 复杂度 > 加分技能。",
                25: "第 4 条：分数 0-100，要拉开区分度。",
                26: "85-100：方向高度一致，技术栈几乎全中，有同量级经验。",
                27: "70-84：方向一致，大部分匹配，个别环节要适应。",
                28: "50-69：部分相关，有交集但上手期长。",
                29: "30-49：方向不同，只有通用工程能力可迁移。",
                30: "0-29：基本不相关。",
                31: "明确禁止「看起来还行就给 70 以上」的中庸分。",
                32: "空行。",
                33: "第 5 条：档内定位，不要一律给中点。",
                34: "命中越多越靠上限。",
                35: "一项没中压到下限。",
                36: "同档差距明显时，分差至少 5 分。",
                37: "举例：方向不同档里，命中一个核心栈 → 45 左右。",
                38: "只有可迁移能力 → 30 左右，不该都得 38。",
                39: "空行。",
                40: "第 6 条：reason 不超过 120 字，直接说结论。",
                41: "禁止「建议面试」「综合评估」这类没信息量的话。",
                42: "空行。",
                43: "第 7 条：输出必须是合法 JSON，不要解释。",
                44: "提示词结束。",
            },
        },
        {
            "name": "_profile_digest(MatchRequest)　私有",
            "range": (47, 59),
            "what": "把画像裁成「打分需要的那几个字段」，丢掉联系方式等无关信息。",
            "called_by": "_user_prompt",
            "inputs": "req 匹配请求，里面有完整画像",
            "outputs": "dict 精简后的画像",
            "lines": {
                47: "私有函数。",
                48: "取画像对象。",
                49: "返回新字典。",
                50: "一句话摘要。",
                51: "总年限。",
                52: "学历。education 可能为 null，所以要判断。",
                53: "专业。同样判空。",
                54: "技能列表，原样传。",
                55: "工作经历，只保留四个对打分有用的字段。",
                56: "公司、职位、时间段、摘要。",
                57: "列表推导，逐段转。",
                58: "结束。",
                59: "函数结束。",
            },
        },
        {
            "name": "_examples_block(MatchRequest)　私有",
            "range": (62, 79),
            "what": "把 3 个锚点拼成一段文字，带分数。没有锚点返回空串。",
            "called_by": "_user_prompt",
            "inputs": "req 里有 examples 列表",
            "outputs": "String，可能是空串",
            "lines": {
                62: "私有函数。",
                63: "docstring：锚点的作用。",
                64: "空行。",
                65: "没有参照时模型全靠猜，这是语义分偏低、跨方向扎堆的根因。",
                66: "有参照，尺度才有落点。",
                67: "结束 docstring。",
                68: "没有锚点。",
                69: "返回空串，prompt 里这一段就不出现。",
                70: "if 结束。",
                71: "每个锚点拼成「序号. 【分数】摘要」。",
                72: "返回拼好的段落。",
                73: "小标题：同岗位历史录取参照。",
                74: "解释括号里的分数是什么。",
                75: "逐行拼进去。",
                76: "告诉模型怎么用：水平相当 → 85-95，明显低 → 下调。",
                77: "关键警告：参照方向不同的情况。",
                78: "不要因为参照分高就抬高当前候选人，方向不符仍然低分。",
                79: "函数结束。",
            },
        },
        {
            "name": "_user_prompt(MatchRequest, dict)　私有",
            "range": (82, 98),
            "what": "拼用户消息：岗位 + 锚点 + 候选人 + Schema。",
            "called_by": "match_profile",
            "inputs": "req 请求；schema_json 输出结构",
            "outputs": "String",
            "lines": {
                82: "私有函数。",
                83: "先把岗位信息整理成字典。",
                84: "标题。",
                85: "必备技能。",
                86: "加分技能。",
                87: "JD 只取前 3000 字——太长会挤占 token，且前面的部分通常最核心。",
                88: "字典结束。",
                89: "开始拼模板，先放岗位。",
                90: "岗位转 JSON。",
                91: "插入锚点段落（可能是空串）。",
                92: "候选人部分。",
                93: "精简后的画像。",
                94: "空行。",
                95: "输出 Schema。",
                96: "同样序列化进去。",
                97: "空行。",
                98: "最后给动作指令。",
            },
        },
        {
            "name": "match_profile(MatchRequest)",
            "range": (101, 109),
            "what": "调模型打分，返回结果、token、耗时。",
            "called_by": "main.py 的 /match 端点",
            "inputs": "req 岗位 + 画像 + 锚点",
            "outputs": "(MatchResult, tokens, 耗时)",
            "fails": "LLMFailure / SchemaViolation",
            "lines": {
                101: "公开函数。",
                102: "记录开始时间。",
                103: "调通用结构化调用。",
                104: "系统提示词（评分口径）。",
                105: "用户提示词，带 Schema。",
                106: "目标模型：只有两个字段，分和理由。",
                107: "结束。",
                108: "算耗时。",
                109: "返回三元组。",
            },
        },
    ],
})

# ---------------------------------------------------------------- 11 SQL 篇
PARTS.append({
    "base": "backend/src/main/java/com/resume/screening/mapper",
    "file": "JobApplicationMapper.java",
    "title": "数据访问层：6 个 Mapper 在解决什么",
    "subtitle": "不逐行念 SQL，讲每条复杂查询为什么这么写",
    "intro": "Mapper 分两类：继承 BaseMapper 的通用 CRUD（框架写的，不用看），"
             "和 @Select / @Update 注解里的自研 SQL（项目写的，要读懂）。"
             "这一章挑五类最有代表性的写法讲：分组排序、原子状态流转、JSON 字段查询、动态 SQL、批量 IN。",
    "principles": [
        {
            "title": "先分清哪些方法要读",
            "text": "6 个 Mapper，方法数不少，但真正需要读懂逻辑的只有十几条。",
            "flow": """
JobMapper / SysUserMapper
  └─ 空的，只有 BaseMapper 的通用 CRUD → 不用看

AiCallLogMapper
  └─ selectTaskStats          按 task 聚合统计

HiringDecisionMapper
  └─ selectHiredWithScore     历史录用者 + 当时的语义分

ResumeMapper
  ├─ updateStatus / markExtracted / fillContact   状态流转
  ├─ selectJobTitles          批量查「投过哪些岗位」
  └─ selectStale              找卡住的简历（对账）

JobApplicationMapper
  ├─ selectBoard              看板分页（最复杂的一条）
  ├─ selectTopRows            TOP N 批量取展示信息
  ├─ claimForScoring          原子抢占 WAITING→SCORING
  ├─ resetForScoring          重复投递时清空旧分数
  ├─ failWaitingByResumeId    解析失败时连带判失败
  └─ searchForAgent           Agent 工具的多条件检索

ResumeEmbeddingMapper
  └─ selectByResumeIds        批量取向量，按 model 过滤
""",
        },
        {
            "title": "selectBoard：为什么 ORDER BY 写那么长",
            "text": "因为排序不是「按分数从高到低」，是「先按方向分组，组内再按分数」。",
            "flow": """
ORDER BY
  (ja.score IS NULL),                    -- ① 未打分的排最后
  CASE WHEN ja.semantic_score >= #{high}    THEN 0   -- ② 高匹配
       WHEN ja.semantic_score >= #{partial} THEN 1   --   部分相关
       WHEN ja.semantic_score IS NULL       THEN 3   --   未打分
       ELSE 2 END,                                    --   方向不符
  ja.score DESC,                          -- ③ 同组按综合分
  ja.id DESC                              -- ④ 同分按 id，保证稳定
""",
            "bullets": [
                "第 ① 项单独拎出来，是因为 `CASE` 里已经有 NULL 分支，但 SQL 的排序里 NULL 默认行为不直观，显式写更稳。",
                "两个阈值 `#{high}` / `#{partial}` 从 Java 传进来，不在 SQL 里写死——改配置就能调，不用改代码。",
                "第 ④ 项 `ja.id DESC` 看着多余，其实很关键：分数相同时没有二级排序，分页可能出现「第 2 页又看到第 1 页的人」。",
            ],
        },
        {
            "title": "claimForScoring：一条 UPDATE 当锁用",
            "text": "`UPDATE ... WHERE status='WAITING'`，返回影响行数。1 表示抢到，0 表示别人先抢了。",
            "flow": """
UPDATE job_application
   SET status = 'SCORING', error_msg = NULL
 WHERE id = #{id}
   AND status = 'WAITING'        ← 关键：只有还在等的人才能改
""",
            "bullets": [
                "为什么不用「先 SELECT 再 UPDATE」：两步之间有窗口，两个线程都会读到 WAITING，都以为自己该处理。",
                "为什么不加分布式锁：一条带条件的 UPDATE 本身就是原子的，数据库帮你做了，不用多引入一个组件。",
                "同样的模式还用在 `resetForScoring`（重复投递）和 `failWaitingByResumeId`（连带判失败）。",
            ],
        },
        {
            "title": "parsed_json 怎么直接查",
            "text": "画像存在 JSON 列里，但看板要按学历筛选、按年限排序。MySQL 的 JSON 函数能直接在 SQL 里取值。",
            "flow": """
JSON_UNQUOTE(JSON_EXTRACT(r.parsed_json, '$.education.degree'))
  → 把 JSON 里的字符串取出来，去掉引号

CAST(JSON_UNQUOTE(JSON_EXTRACT(r.parsed_json, '$.total_years'))
     AS DECIMAL(5,1))
  → 取出来再转成数字，才能排序和比较
""",
            "bullets": [
                "`JSON_UNQUOTE` 不能省：`JSON_EXTRACT` 返回的是 JSON 值（带引号），不脱引号比较会失败。",
                "为什么要 CAST：JSON 里的数字取出来是字符串，不转 DECIMAL 的话 `>= 5` 会按字符串比较（'10' < '5'）。",
                "代价：这种查询用不上索引。数据量上万就该考虑把学历、年限抽成独立列。",
            ],
        },
        {
            "title": "动态 SQL：`<script>` + `<if>` + `<foreach>`",
            "text": "注解里写 SQL 也能做条件拼接，靠的是 MyBatis 的 `<script>` 标签。",
            "flow": """
@Select(\"\"\"
    <script>
    SELECT ... WHERE 1 = 1
    <if test="jobId != null">   AND ja.job_id = #{jobId}   </if>
    <if test="minScore != null"> AND ja.score >= #{minScore} </if>
    ORDER BY ...
    </script>
    \"\"\")

WHERE 1 = 1 是个技巧：后面每个条件都以 AND 开头，
没有它的话，第一个条件拼上去会变成 WHERE AND ...
""",
            "bullets": [
                "`<foreach>` 用来拼 `IN` 列表：`IN (#{id1}, #{id2}, ...)`，集合为空时要提前返回，否则 SQL 语法错。",
                "注解里不写 `<script>`，`<if>` 会被当成普通字符串，直接报语法错误——这是最常见的坑。",
            ],
        },
        {
            "title": "分页：IPage 参数让插件改 SQL",
            "text": "`selectBoard` 的返回类型是 `IPage<BoardRow>`，参数里也有 `IPage`。SQL 里没有 LIMIT，但查询会自动分页。",
            "flow": """
Java:
  IPage<BoardRow> selectBoard(IPage<BoardRow> page, ...)

分页插件（MybatisPlusConfig 里注册的 PaginationInnerInterceptor）:
  ① 拦截这条 SQL
  ② 先跑一遍 COUNT(*)，拿到总数
  ③ 再给原 SQL 拼上 LIMIT ?, ?
  ④ 把结果塞进 IPage 对象返回
""",
            "bullets": [
                "所以 SQL 里**不要自己写 LIMIT**，会和插件冲突（变成 LIMIT 0,10 LIMIT 0,10）。",
                "反过来，如果返回类型是 `List` 而不是 `IPage`，插件不会分页，这时才需要手写 `LIMIT #{limit}`——`searchForAgent` 和 `selectStale` 就是这种情况。",
            ],
        },
    ],
    "methods": [],
})

# ============================================================ 渲染
idx = 0
for part in PARTS:
    idx += 1
    render_class(doc, idx, part, part["base"])

os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc.save(OUT)
print("saved:", OUT)
