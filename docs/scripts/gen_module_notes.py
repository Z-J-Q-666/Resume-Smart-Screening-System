# -*- coding: utf-8 -*-
"""生成《按模块代码解读》DOCX。

和之前两份的区别：
1. 按技术模块组织（Redis 一块、MQ 一块），不是按类排队；
2. 每块开头有「技术复习」——这个技术本身怎么运转，忘了也能捡回来；
3. 每个类先讲「它在模块里干什么、谁用它、它用谁」，再逐行；
4. 每块结尾讲「在这个项目里的位置」——依赖谁、去掉会怎样。
"""

import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ROOT = r"C:/Users/ZJQ/Desktop/我的/我的代码/简历智能筛选系统"
OUT = ROOT + "/docs/模块化代码解读.docx"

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
    """支持两种轻量标记：`代码` 走等宽，**重点** 走加粗。"""
    for j, chunk in enumerate(text.split("**")):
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
    doc.add_page_break()
    p = para(doc, 0, 2, 1.2)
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


def flow(doc, text):
    lines = text.strip("\n").splitlines()
    for i, ln in enumerate(lines):
        p = para(doc, 0, 0, 1.2, indent=0.5)
        if i < len(lines) - 1:
            p.paragraph_format.keep_with_next = True
        r = p.add_run(ln)
        run_font(r, MONO, MONO, 8, False, RGBColor(0x2F, 0x4A, 0x6B))
        shade(p, "F7F9FC")
    para(doc, 0, 8, 1.0)


def bullets(doc, items, size=10):
    for it in items:
        p = para(doc, 0, 3, 1.5, indent=0.7)
        p.paragraph_format.first_line_indent = Cm(-0.45)
        r1 = p.add_run("· ")
        run_font(r1, SERIF, SERIF, size, False, SUB)
        add_rich(p, it, size, False, INK)


def relation_box(doc, role, relations):
    """类的身份卡：一句话角色 + 谁用它 / 它用谁。"""
    p = para(doc, 2, 4, 1.45, indent=0.4)
    p.paragraph_format.first_line_indent = Cm(-0.4)
    r1 = p.add_run("角色　")
    run_font(r1, SANS, SANS, 8.5, True, SUB)
    add_rich(p, role, 9.5, True, INK)

    for label, text in relations:
        q = para(doc, 0, 3, 1.45, indent=0.4)
        q.paragraph_format.first_line_indent = Cm(-0.9)
        r1 = q.add_run(f"{label}　")
        run_font(r1, SANS, SANS, 8.5, True, SUB)
        add_rich(q, text, 9, False, INK)
    para(doc, 0, 5, 1.0)


def render_method(doc, base, fname, m):
    h3(doc, m["name"])
    rows = [("做什么", m["what"]), ("谁调用", m["called_by"]),
            ("输入", m["inputs"]), ("输出", m["outputs"])]
    if m.get("fails"):
        rows.append(("出错", m["fails"]))
    for k, v in rows:
        p = para(doc, 0, 2, 1.4, indent=0.4)
        p.paragraph_format.first_line_indent = Cm(-0.9)
        r1 = p.add_run(f"{k}　")
        run_font(r1, SANS, SANS, 8.5, True, SUB)
        add_rich(p, v, 9, False, INK)
    para(doc, 0, 4, 1.0)

    path = os.path.join(base, fname)
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()

    for i in range(m["range"][0] - 1, min(m["range"][1], len(lines))):
        raw = lines[i]
        lineno = i + 1
        s = raw.strip()
        if not s or s in ("}", "{", "});", "},", ");", "]", '"""'):
            continue
        is_comment = s.startswith(("//", "/*", "*", "#"))
        code_line(doc, lineno, raw, comment=is_comment)
        if not is_comment and lineno in m["lines"]:
            note_line(doc, m["lines"][lineno])


def render_class(doc, idx_prefix, c, base):
    h2(doc, f"{idx_prefix} {c['title']}")
    relation_box(doc, c["role"], c["relations"])
    if c.get("note"):
        body(doc, c["note"], size=9.5, color=SUB, after=6)
    for m in c["methods"]:
        render_method(doc, os.path.join(ROOT, base), c["file"], m)


# ============================================================ 骨架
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

for _ in range(4):
    para(doc, 0, 8, 1.0)
p = para(doc, 0, 4, 1.2)
r = p.add_run("简历智能筛选系统")
run_font(r, SANS, SANS, 13, False, ACCENT)
p = para(doc, 0, 6, 1.15)
r = p.add_run("按模块代码解读")
run_font(r, SANS, SANS, 27, True, INK)
p = para(doc, 0, 18, 1.4)
r = p.add_run("Redis · RocketMQ · 安全 · AI 服务 · 数据访问")
run_font(r, SANS, SANS, 12, False, SUB)

body(doc, "怎么读", size=11, bold=True, before=8, after=6)
body(doc, "按技术模块分章，不是按类排队。每章四段：", size=9.5)
body(doc, "① 技术复习——这个技术本身怎么运转，忘了也能捡回来；", size=9.5, indent=0.4, after=3)
body(doc, "② 模块地图——这些类之间谁调谁；", size=9.5, indent=0.4, after=3)
body(doc, "③ 逐个类——先给「身份卡」（它是什么角色、谁用它、它用谁），再逐行；", size=9.5, indent=0.4, after=3)
body(doc, "④ 在项目里的位置——依赖谁、去掉会怎样。", size=9.5, indent=0.4, after=8)
body(doc, "灰色等宽行是源码，下面「→」是这行的意思。反引号包住的词在正文里显示为等宽。", size=9.5, after=10)

MODULES = []

# ============================================================ 模块 1：Redis
MODULES.append({
    "num": "1",
    "title": "Redis 模块",
    "subtitle": "8 个类 · 缓存、锁、排行榜、限流、对话记忆",
    "intro": "这个项目用 Redis 做了五件事：缓存简历状态、缓存语义分、存岗位排行榜、做分布式锁、"
             "记 Agent 的对话历史。八个类各管一件，互相不依赖，只共用一套 key 命名。"
             "共同原则：**Redis 里没有唯一数据，全是 MySQL 的副本或临时状态**，挂了能退回。",
    "base": "backend/src/main/java/com/resume/screening/cache",
    "review": [
        {
            "title": "Redis 到底是什么",
            "text": "一句话：把数据放在内存里的数据库，读写是微秒级，比 MySQL 快两三个数量级。"
                    "但它不是简单的 key-value——value 有五种结构，每种适合不同的场景。",
            "bullets": [
                "**单线程执行命令**：所有命令排队执行，不会有两个命令同时改同一个 key。所以 `INCR`、`SETNX` 天然是原子的，不用加锁。",
                "**可以设过期时间**：`EXPIRE key 60`，60 秒后自动删。这是它比本地 Map 好用的关键——不用自己写清理逻辑。",
                "**持久化是可选的**：可以存磁盘（RDB/AOF），但本项目没开，就当纯缓存用。挂了数据全丢，靠 MySQL 兜底。",
                "**内存有限**：不能什么都往里塞。本项目只放「读多写少」和「临时状态」，从不放原始 PDF、完整简历列表这类大东西。",
            ],
        },
        {
            "title": "五种数据结构，各自适合什么",
            "text": "选错结构会让代码又慢又绕。这张表是本项目用到的和不用的：",
            "flow": """
结构      长什么样                      适合做什么            本项目用在哪
─────────────────────────────────────────────────────────────────────────
String   key → "abc"                  单个值、计数器        限流计数、画像 JSON
Hash     key → {f1:v1, f2:v2}         对象的多个字段        简历状态、语义分
List     key → [a, b, c]              队列、时间线          对话历史
Set      key → {a, b}                 去重、交并集          没用到
ZSet     key → {成员: 分数}（自动排序） 排行榜、延迟队列      岗位分数排行
""",
            "bullets": [
                "为什么状态用 Hash 不用 String：状态有三个字段（status、errorMsg、candidateName），Hash 可以只改其中一个，String 要整个覆盖。",
                "为什么排行榜用 ZSet 不用 List：ZSet 插入就自动按分数排好，取前 N 是 O(log N)；List 要自己排序，每次都得全读出来。",
            ],
        },
        {
            "title": "本项目用 Redis 做的五件事",
            "text": "每个都对应一个类，互相独立：",
            "flow": """
① 缓存简历状态   ResumeStatusCache    Hash，24 小时
   前端轮询「解析完了吗」，每秒一次，不能每次都查 MySQL

② 缓存语义分     SemanticScoreCache   Hash，7 天
   同一份简历投多个岗位 / 重试 / 对账补投，不该重复调 LLM

③ 岗位排行榜     BoardCache           ZSet，10 分钟
   取 TOP N 不用每次 ORDER BY 扫全表

④ 分布式锁       RedisLock            SETNX + 过期
   同一条消息被投两次时，只有一个消费者能处理

⑤ 限流           UploadRateLimiter    计数器，1 分钟
                 AgentRateLimiter     计数器，1 分钟 + 1 天

⑥ 对话记忆       ConversationStore    String（存 JSON 数组），30 分钟
   Agent 能接着上一句问「那第二个人呢」
""",
        },
        {
            "title": "缓存的读写策略：本项目用的是「旁路缓存」",
            "text": "缓存的读写有几种套路，本项目用的是最常见的一种。",
            "flow": """
【读】
  先查 Redis
    ├─ 命中 → 直接返回，不碰 MySQL
    └─ 未命中 → 查 MySQL → 写回 Redis → 返回

【写】
  改 MySQL
    ↓
  直接覆盖 Redis（不是删）

为什么写的时候是覆盖而不是删：
  本项目的缓存值都是「最新状态」，覆盖最简单；
  删的话下一次读会穿透到 MySQL，还要再回写一次。
""",
            "bullets": [
                "Cache-Aside 的问题：并发读写时可能短暂不一致（A 读完 MySQL、B 改了库、A 把旧值写回缓存）。本项目能接受，因为缓存 TTL 都不长（10 分钟到 24 小时）。",
                "严格一致要用「延迟双删」或「binlog 订阅」，那是另一个量级的复杂度，这个项目不需要。",
            ],
        },
        {
            "title": "Redis 挂了会怎样：全部降级，不报错",
            "text": "这是本项目所有 cache 类的统一姿势——**每个方法都包 try/catch，失败只记警告**。",
            "flow": """
ResumeStatusCache  读失败 → 返回 empty → 调用方查 MySQL
SemanticScoreCache 读失败 → 返回 empty → 重新调 LLM（多花钱但能跑）
BoardCache         读失败 → 返回空列表 → 从 MySQL 重建
RedisLock          加锁失败 → 退化为无锁 → 靠「状态已处理」兜底
两个 Limiter       计数失败 → 放行 → 少一层保护，但功能可用
ConversationStore  读写失败 → 当作新会话 → 最多忘了上文
""",
            "bullets": [
                "为什么敢这么设计：Redis 里没有「唯一数据」。所有东西 MySQL 里都有，或者能重算。",
                "代价：Redis 挂了系统会变慢（缓存穿透到 MySQL）、Agent 会失忆、限流失效。但**不会 500**。",
                "面试常问「缓存挂了怎么办」，答案就是这张图——每一条降级路径都要能说出来。",
            ],
        },
    ],
    "map": """
                  ┌────────────────┐
                  │   RedisKeys    │  key 怎么拼（被下面全部类引用）
                  └───────┬────────┘
        ┌─────────────────┼─────────────────┬────────────────┐
        ↓                 ↓                 ↓                ↓
  ┌───────────┐   ┌─────────────┐   ┌────────────┐   ┌──────────────┐
  │ RedisLock │   │ BoardCache  │   │StatusCache │   │SemanticCache │
  │  幂等锁    │   │ 排行榜 ZSet │   │ 状态 Hash  │   │ 语义分 Hash  │
  └─────┬─────┘   └──────┬──────┘   └──────┬─────┘   └──────┬───────┘
        ↑                ↑                 ↑                ↑
   ExtractConsumer   MatchConsumer    ResumeService    MatchConsumer
   MatchConsumer     ApplicationSvc   PublicApplySvc   （打分前查缓存）

  ┌───────────────────┐   ┌──────────────────┐   ┌──────────────────┐
  │ ConversationStore │   │UploadRateLimiter │   │ AgentRateLimiter │
  │   对话记忆 List   │   │  上传限流 计数器  │   │ Agent 限流 双层   │
  └─────────┬─────────┘   └────────┬─────────┘   └────────┬─────────┘
            ↑                      ↑                      ↑
        AgentLoop          ResumeService.upload     AgentController
""",
    "classes": [
        {
            "file": "RedisKeys.java",
            "title": "RedisKeys —— 所有 key 名字从这来",
            "role": "只做一件事：拼 key 字符串。没有它，key 会散落在各个类里，改个前缀要满项目找。",
            "relations": [
                ("谁用它", "下面 7 个缓存类全部引用它，没有例外。"),
                ("它用谁", "谁也不调。纯静态方法，连 Redis 都不碰。"),
            ],
            "note": "这个类没有一个 Redis 操作，全是字符串拼接。但它决定了「key 长什么样」，"
                    "也就是「哪些数据会被放到同一个位置」。命名规范是 `业务:对象:标识`。",
            "methods": [
                {
                    "name": "9 个 key 的拼法",
                    "range": (6, 59),
                    "what": "把「业务名 + 对象类型 + id」拼成 key，全部带 TTL（过期时间由调用方设）。",
                    "called_by": "下面所有缓存类，以及 MatchConsumer、ResumeService 等业务代码",
                    "inputs": "各种 id（简历 id、岗位 id、投递 id、用户名、会话 id）",
                    "outputs": "String，形如 `resume:status:12`",
                    "lines": {
                        6: "私有构造方法。这个类不该被 new，只用来放静态方法。",
                        7: "空方法体。",
                        9: "简历解析状态的 key。",
                        10: "拼成 `resume:status:12`。前端轮询、消费者改状态都用它。",
                        11: "方法结束。",
                        13: "简历解析锁的 key。",
                        14: "`resume:lock:12`。ExtractConsumer 用它做幂等。",
                        15: "方法结束。",
                        17: "打分锁的 key。",
                        18: "`match:lock:5`。MatchConsumer 用它做幂等。注意锁的是投递 id，不是简历 id。",
                        19: "方法结束。",
                        21: "画像缓存的 key。",
                        22: "`resume:profile:12`。解析完把画像 JSON 缓存 1 小时，详情页优先读它。",
                        23: "方法结束。",
                        30: "语义分缓存的 key。",
                        31: "`match:semantic:12:3`——简历 12 投岗位 3。两个 id 缺一不可，换岗位要重算。",
                        32: "方法结束。",
                        34: "岗位排行榜的 key。",
                        35: "`board:3`。ZSet 存「简历 id → 综合分」。",
                        36: "方法结束。",
                        38: "上传限流的 key。",
                        39: "`ratelimit:upload:hr`。按用户名，不按 IP。",
                        40: "方法结束。",
                        43: "Agent 分钟级限流的 key。",
                        44: "`ratelimit:agent:min:hr`。",
                        45: "方法结束。",
                        47: "Agent 日级限流的 key。",
                        48: "`ratelimit:agent:day:hr`。两个 key 分开计数，互不影响。",
                        49: "方法结束。",
                        57: "对话记忆的 key。",
                        58: "`agent:conv:abc123`。value 是一个 JSON 数组，存最近 3 轮问答。",
                        59: "方法结束。",
                    },
                },
            ],
        },
        {
            "file": "RedisLock.java",
            "title": "RedisLock —— 分布式锁，只用来做幂等",
            "role": "保证同一条消息不会被两个消费者同时处理。拿不到锁就当「别人在干」，直接跳过。",
            "relations": [
                ("谁用它", "ExtractConsumer（按简历 id 锁）、MatchConsumer（按投递 id 锁）。"),
                ("它用谁", "RedisKeys 拼 key；StringRedisTemplate 的 `setIfAbsent`（就是 SETNX）；一段 Lua 脚本做安全解锁。"),
            ],
            "note": "这不是一把通用锁（没有等待、没有重入、没有看门狗续期），只解决一个具体问题："
                    "RocketMQ 重投时，两个线程别同时处理同一条记录。所以实现只有 40 行。",
            "methods": [
                {
                    "name": "tryLock(String, Duration)　加锁",
                    "range": (28, 39),
                    "what": "尝试加锁：key 不存在才写入，写入成功算抢到锁。",
                    "called_by": "ExtractConsumer.handle（第 118 行）、MatchConsumer.handle（第 122 行）",
                    "inputs": "key 锁名；ttl 过期时间（本项目都是 120 秒）",
                    "outputs": "String token（抢到）或 null（没抢到）",
                    "fails": "Redis 异常时**返回 token 当作抢到**，降级为无锁",
                    "lines": {
                        28: "公开方法。",
                        29: "生成一个随机 token，代表「这次加锁的身份」。解锁时要比对它。",
                        30: "开始 try。",
                        31: "`setIfAbsent` = SETNX + EXPIRE 的原子组合：key 不存在才设值，同时带上过期时间。",
                        32: "返回 true 表示抢到，把 token 还回去；false 返回 null。",
                        33: "捕获 Redis 异常。",
                        34: "注释：Redis 不可用时不能把整条链路锁死。",
                        35: "幂等还有第二层——「状态已 EXTRACTED 就跳过」，所以锁失效不会导致重复解析。",
                        36: "记警告。",
                        37: "返回 token，相当于「当作抢到了」。这是 fail-open。",
                        38: "catch 结束。",
                        39: "方法结束。",
                    },
                },
                {
                    "name": "unlock(String, String)　解锁",
                    "range": (41, 50),
                    "what": "释放锁，但只释放自己加的——比对 token 再删。",
                    "called_by": "两个 Consumer 的 finally 块",
                    "inputs": "key；token（加锁时拿到的那个）",
                    "outputs": "无",
                    "fails": "Redis 异常只记警告，不影响业务",
                    "lines": {
                        41: "公开方法。",
                        42: "token 为 null，说明当初就没抢到锁。",
                        43: "直接返回，不能删别人的锁。",
                        44: "if 结束。",
                        45: "开始 try。",
                        46: "执行 Lua 脚本：GET 出来比对 token，相等才 DEL。整个脚本在 Redis 里原子执行。",
                        47: "捕获异常。",
                        48: "只记警告。锁过期后会自动释放，不会永久卡住。",
                        49: "catch 结束。",
                        50: "方法结束。",
                    },
                },
                {
                    "name": "RELEASE　Lua 脚本（第 22-24 行）",
                    "range": (22, 24),
                    "what": "解锁用的脚本。先比对 token，相等才删除。",
                    "called_by": "unlock 方法",
                    "inputs": "KEYS[1]=锁名，ARGV[1]=token",
                    "outputs": "1 表示删除成功，0 表示 token 不匹配",
                    "lines": {
                        22: "定义成静态常量，只编译一次，每次解锁复用。",
                        23: "脚本内容：get 出当前值，等于传入的 token 才 del，否则返回 0。",
                        24: "指定返回类型是 Long。",
                    },
                },
            ],
        },
        {
            "file": "BoardCache.java",
            "title": "BoardCache —— 岗位排行榜（ZSet）",
            "role": "把「简历 id → 综合分」存成有序集合，取 TOP N 不用扫 MySQL。",
            "relations": [
                ("谁用它", "MatchConsumer（打完分调 update）、ApplicationService（top 方法调 top/remove、rebuildBoard 调 replaceAll）。"),
                ("它用谁", "RedisKeys 拼 key；`opsForZSet()` 的 add / remove / reverseRange。"),
            ],
            "note": "注意它的定位：**只是 MySQL 的加速视图**。分页看板仍然走 MySQL（selectBoard），"
                    "只有「取前 N 名」才用它。所以 TTL 只有 10 分钟，过期了从 MySQL 重建就行。",
            "methods": [
                {
                    "name": "update(long, long, double)　更新分数",
                    "range": (28, 36),
                    "what": "把某个候选人在某个岗位的分数写进 ZSet。已存在就覆盖并自动重排。",
                    "called_by": "MatchConsumer（第 200 行，打分成功后）",
                    "inputs": "jobId 岗位；resumeId 简历；score 综合分",
                    "outputs": "无",
                    "fails": "Redis 异常只记警告，排行榜短暂不准，下次重建会修",
                    "lines": {
                        28: "公开方法。",
                        29: "开始 try。",
                        30: "拼 key：`board:3`。",
                        31: "ZADD：成员是简历 id 的字符串，分数是综合分。同一个成员会覆盖旧分数并重排。",
                        32: "刷新 10 分钟过期。每次都刷，保证活跃岗位的榜不过期。",
                        33: "捕获异常。",
                        34: "只记警告。排行榜是加速层，挂了不影响打分本身。",
                        35: "catch 结束。",
                        36: "方法结束。",
                    },
                },
                {
                    "name": "remove(long, long)　移除成员",
                    "range": (39, 45),
                    "what": "把某人从排行榜摘掉。重新打分前调用，避免榜上短暂显示旧分。",
                    "called_by": "ApplicationService.apply（第 80、99 行，重复投递重置分数前）",
                    "inputs": "jobId；resumeId",
                    "outputs": "无",
                    "fails": "只记警告",
                    "lines": {
                        39: "公开方法。",
                        40: "开始 try。",
                        41: "ZREM，把成员从有序集合删掉。",
                        42: "捕获异常。",
                        43: "只记警告。",
                        44: "catch 结束。",
                        45: "方法结束。",
                    },
                },
                {
                    "name": "top(long, int)　取前 N",
                    "range": (48, 68),
                    "what": "按分数从高到低取前 N 个简历 id。缓存缺失返回空列表。",
                    "called_by": "ApplicationService.top（第 183、187 行）",
                    "inputs": "jobId；n 取几个",
                    "outputs": "List<Long>，可能为空",
                    "fails": "Redis 异常返回空列表，调用方会从 MySQL 重建",
                    "lines": {
                        48: "公开方法。",
                        49: "开始 try。",
                        50: "ZREVRANGE：按分数从高到低取。",
                        51: "从第 0 个取到第 n-1 个。`Math.max(n-1, 0)` 防止 n=0 时传 -1 报错。",
                        52: "没有成员（缓存为空或岗位没人打分）。",
                        53: "返回空列表，调用方据此触发重建。",
                        54: "if 结束。",
                        55: "预分配容量。",
                        56: "逐个转成 Long。",
                        57: "开始 try。",
                        58: "字符串转数字。",
                        59: "捕获转换异常。",
                        60: "脏成员（不是数字）跳过，不让一条坏数据毁掉整个列表。",
                        61: "catch 结束。",
                        62: "for 结束。",
                        63: "返回 id 列表，顺序就是分数从高到低。",
                        64: "捕获 Redis 异常。",
                        65: "只记警告。",
                        66: "返回空列表。",
                        67: "catch 结束。",
                        68: "方法结束。",
                    },
                },
                {
                    "name": "exists(long)　判断存在",
                    "range": (70, 77),
                    "what": "排行榜还在不在。",
                    "called_by": "目前没有调用方（保留能力）",
                    "inputs": "jobId",
                    "outputs": "boolean",
                    "lines": {
                        70: "公开方法。",
                        71: "开始 try。",
                        72: "EXISTS 命令。",
                        73: "返回布尔。",
                        74: "捕获异常。",
                        75: "异常当作不存在，让调用方去重建——这个方向是安全的。",
                        76: "catch 结束。",
                        77: "方法结束。",
                    },
                },
                {
                    "name": "replaceAll(long, List<TypedTuple>)　整榜重建",
                    "range": (79, 90),
                    "what": "用 MySQL 查出来的全量数据，覆盖整个排行榜。",
                    "called_by": "ApplicationService.rebuildBoard（第 268 行）",
                    "inputs": "jobId；tuples 成员+分数列表",
                    "outputs": "无",
                    "fails": "只记警告，下次访问会再试",
                    "lines": {
                        79: "公开方法。",
                        80: "开始 try。",
                        81: "拼 key。",
                        82: "先删掉旧榜——不能直接累加，否则已经取消投递的人还会留在榜上。",
                        83: "有新数据才写。",
                        84: "批量 ZADD。`LinkedHashSet` 先去重，防止同一个简历出现两次。",
                        85: "设 10 分钟过期。",
                        86: "if 结束。",
                        87: "捕获异常。",
                        88: "只记警告。",
                        89: "catch 结束。",
                        90: "方法结束。",
                    },
                },
            ],
        },
        {
            "file": "ResumeStatusCache.java",
            "title": "ResumeStatusCache —— 简历解析状态的缓存",
            "role": "前端每秒轮询「解析完了吗」。这个类让轮询打在 Redis 上，不落到 MySQL。",
            "relations": [
                ("谁用它", "ResumeService（upload 后写入、status 查询先读它、retry 重置状态）、ExtractConsumer（解析中/完成/失败各写一次）。"),
                ("它用谁", "RedisKeys 拼 key；`opsForHash()` 的 putAll / entries。"),
            ],
            "note": "它缓存两样东西：状态（Hash，24 小时）和完整画像（String，1 小时）。"
                    "画像缓存是为了档案抽屉——HR 点开候选人，先读 Redis，没有再查库。",
            "methods": [
                {
                    "name": "put(long, String, String, String)　写状态",
                    "range": (30, 42),
                    "what": "把状态、错误信息、候选人姓名写进 Hash，并刷新 24 小时过期。",
                    "called_by": "ResumeService.storeAndEnqueue（第 141 行）、retry（第 197 行）；ExtractConsumer.handle（第 136、154 行）、markFailed（第 222 行）",
                    "inputs": "resumeId；status 状态；errorMsg 错误信息（可 null）；candidateName（可 null）",
                    "outputs": "无",
                    "fails": "Redis 异常只记警告，前端会穿透到 MySQL",
                    "lines": {
                        30: "公开方法。",
                        31: "开始 try。",
                        32: "拼 key：`resume:status:12`。",
                        33: "准备三个字段，用 HashMap 装。",
                        34: "状态，null 写成空串——Hash 里不能存 null。",
                        35: "错误信息，同样兜底成空串。",
                        36: "姓名，解析完成后才有。",
                        37: "HSET 批量写入三个字段。",
                        38: "设 24 小时过期。解析流程最多几分钟，24 小时足够覆盖排查窗口。",
                        39: "捕获 Redis 异常。",
                        40: "只记警告——缓存写失败不影响解析本身。",
                        41: "catch 结束。",
                        42: "方法结束。",
                    },
                },
                {
                    "name": "get(long)　读状态",
                    "range": (44, 59),
                    "what": "读回状态三个字段。缓存没有返回 empty。",
                    "called_by": "ResumeService.status（第 148 行）",
                    "inputs": "resumeId",
                    "outputs": "Optional<CachedStatus>",
                    "fails": "Redis 异常返回 empty，调用方查 MySQL",
                    "lines": {
                        44: "公开方法。",
                        45: "开始 try。",
                        46: "HGETALL，一次取出所有字段。",
                        47: "没数据（缓存过期或从没写过）。",
                        48: "返回 empty，调用方会查库并回填。",
                        49: "if 结束。",
                        50: "构造结果对象。",
                        51: "取 status，空串转成 null。",
                        52: "取错误信息。",
                        53: "取姓名。",
                        54: "构造结束。",
                        55: "捕获 Redis 异常。",
                        56: "只记警告。",
                        57: "返回 empty。",
                        58: "catch 结束。",
                        59: "方法结束。",
                    },
                },
                {
                    "name": "evict(long)　清缓存",
                    "range": (61, 68),
                    "what": "删掉状态和画像两个 key。",
                    "called_by": "目前没有调用方（保留能力，比如强制重解析时用）",
                    "inputs": "resumeId",
                    "outputs": "无",
                    "lines": {
                        61: "公开方法。",
                        62: "开始 try。",
                        63: "删状态 key。",
                        64: "删画像 key——两个要一起删，否则会出现「状态是 PENDING，画像还是旧的」。",
                        65: "捕获异常。",
                        66: "只记警告。",
                        67: "catch 结束。",
                        68: "方法结束。",
                    },
                },
                {
                    "name": "putProfile(long, String)　缓存画像",
                    "range": (70, 76),
                    "what": "把完整画像 JSON 缓存 1 小时。",
                    "called_by": "ExtractConsumer.handle（第 155 行，解析成功后）",
                    "inputs": "resumeId；profileJson 画像 JSON 字符串",
                    "outputs": "无",
                    "fails": "只记警告",
                    "lines": {
                        70: "公开方法。",
                        71: "开始 try。",
                        72: "SET 一个 String，TTL 1 小时。比状态的 24 小时短——画像可能因为重解析而变。",
                        73: "捕获异常。",
                        74: "只记警告。",
                        75: "catch 结束。",
                        76: "方法结束。",
                    },
                },
                {
                    "name": "str(Object)　私有工具",
                    "range": (78, 84),
                    "what": "Object 转 String，空串变 null。",
                    "called_by": "get 方法",
                    "inputs": "从 Hash 里取出的 Object",
                    "outputs": "String 或 null",
                    "lines": {
                        78: "私有静态方法。",
                        79: "null。",
                        80: "返回 null。",
                        81: "if 结束。",
                        82: "转字符串。",
                        83: "空串也返回 null，统一成「没有值」一种表示。",
                        84: "方法结束。",
                    },
                },
            ],
        },
        {
            "file": "SemanticScoreCache.java",
            "title": "SemanticScoreCache —— 语义分缓存（省的是真钱）",
            "role": "同一份简历投同一个岗位，不重复调 LLM。prompt 版本一变就作废。",
            "relations": [
                ("谁用它", "MatchConsumer.handle（第 168 行读、第 184 行写）。"),
                ("它用谁", "RedisKeys 拼 key；`opsForHash()`；内部 record `CachedScore` 装三个字段。"),
            ],
            "note": "这是全项目唯一一个「缓存直接等于钱」的地方。一次语义打分要调一次 LLM，"
                    "几毛钱；命中缓存就是 0。所以 TTL 给到 7 天，比别的缓存都长。",
            "methods": [
                {
                    "name": "CachedScore　record",
                    "range": (35, 36),
                    "what": "缓存里存的三个字段：分数、理由、prompt 版本。",
                    "called_by": "get 返回它",
                    "inputs": "构造时传三个值",
                    "outputs": "score() / reason() / promptVersion()",
                    "lines": {
                        35: "record 定义，一行生成构造器和访问器。",
                        36: "空 body。",
                    },
                },
                {
                    "name": "get(long, long, String)　读缓存",
                    "range": (38, 60),
                    "what": "读回缓存的分数。版本对不上就当未命中。",
                    "called_by": "MatchConsumer.handle（第 168 行）",
                    "inputs": "resumeId；jobId；promptVersion 当前配置的版本",
                    "outputs": "Optional<CachedScore>",
                    "fails": "Redis 异常或数字解析失败都返回 empty",
                    "lines": {
                        38: "公开方法。",
                        39: "开始 try。",
                        40: "HGETALL 读出整个 Hash。key 是 `match:semantic:12:3`。",
                        41: "没有缓存。",
                        42: "返回 empty。",
                        43: "if 结束。",
                        44: "取缓存里的版本号。",
                        45: "和当前版本比对。",
                        46: "注释：prompt 改过，旧分数不再和新逻辑可比。",
                        47: "记日志，方便看「换了版本之后有多少缓存失效」。",
                        48: "填参数。",
                        49: "返回 empty，触发重新打分。",
                        50: "if 结束。",
                        51: "构造返回对象。",
                        52: "分数从字符串转 int。",
                        53: "理由。",
                        54: "版本号。",
                        55: "构造结束。",
                        56: "捕获两类异常：Redis 访问失败、数字格式错误。",
                        57: "记警告。",
                        58: "返回 empty，当作没命中。",
                        59: "catch 结束。",
                        60: "方法结束。",
                    },
                },
                {
                    "name": "put(long, long, int, String, String)　写缓存",
                    "range": (62, 74),
                    "what": "写入分数、理由、版本，TTL 7 天。",
                    "called_by": "MatchConsumer.handle（第 184 行，调用 LLM 成功后）",
                    "inputs": "resumeId；jobId；score；reason；promptVersion",
                    "outputs": "无",
                    "fails": "只记警告",
                    "lines": {
                        62: "公开方法。",
                        63: "开始 try。",
                        64: "拼 key。",
                        65: "准备 Hash 的三个字段。",
                        66: "分数转字符串。",
                        67: "理由，null 写空串。",
                        68: "版本号，null 写 unknown——宁可写错也别让整个 put 失败。",
                        69: "HSET 批量写。",
                        70: "7 天过期。语义分不会天天变，给长一点能省更多钱。",
                        71: "捕获 Redis 异常。",
                        72: "只记警告——缓存写失败，下次重新算就是了。",
                        73: "catch 结束。",
                        74: "方法结束。",
                    },
                },
                {
                    "name": "str / parseInt　私有工具",
                    "range": (76, 86),
                    "what": "Object 转 String / int，空值兜底。",
                    "called_by": "get 方法",
                    "inputs": "Hash 里取出的 Object",
                    "outputs": "String 或 null；int",
                    "lines": {
                        76: "私有静态方法。",
                        77: "null。",
                        78: "返回 null。",
                        79: "if 结束。",
                        80: "转字符串。",
                        81: "空串也返回 null。",
                        82: "方法结束。",
                        84: "另一个私有静态方法。",
                        85: "null 返回 0，否则解析成 int。",
                        86: "方法结束。",
                    },
                },
            ],
        },
        {
            "file": "ConversationStore.java",
            "title": "ConversationStore —— Agent 的短期记忆",
            "role": "让 Agent 记住上一轮问了什么，能接着追问「那第二个人呢」。只存问答文本，不存工具结果。",
            "relations": [
                ("谁用它", "AgentLoop.query（启动时 newId、开头 load、结尾 append）。"),
                ("它用谁", "Redis 存 JSON 数组；进程内 ConcurrentHashMap 做兜底；Json 工具做序列化。"),
            ],
            "note": "这是 8 个类里唯一有**进程内兜底**的：Redis 挂了，至少单机能记住上下文。"
                    "因为「有时记得有时不记得」比「完全不记得」更让人抓狂。",
            "methods": [
                {
                    "name": "newId()　生成会话 id",
                    "range": (57, 59),
                    "what": "生成一个 12 位的随机 id，前端拿它做后续请求的 conversationId。",
                    "called_by": "AgentLoop.query（第一句提问时）",
                    "inputs": "无",
                    "outputs": "String 12 位十六进制",
                    "lines": {
                        57: "公开方法。",
                        58: "UUID 去掉横线，取前 12 位。够用，也短。",
                        59: "方法结束。",
                    },
                },
                {
                    "name": "load(String)　读历史",
                    "range": (62, 96),
                    "what": "读最近 3 轮问答。先查进程内，再查 Redis，都没有就返回空。",
                    "called_by": "AgentLoop.query（组装 messages 前）",
                    "inputs": "conversationId",
                    "outputs": "List<Map<String,String>>，每项是 {role, content}",
                    "fails": "任何异常都当作「没有历史」，不影响本次回答",
                    "lines": {
                        62: "公开方法。",
                        63: "会话 id 为空。",
                        64: "返回空列表。",
                        65: "if 结束。",
                        67: "先查进程内缓存。",
                        68: "有，且没过期。",
                        69: "直接返回，连 Redis 都不碰。",
                        70: "if 结束。",
                        71: "过期了就删掉。",
                        73: "开始 try。",
                        74: "GET 出来一个 JSON 字符串。",
                        75: "没有数据。",
                        76: "当作新会话。",
                        77: "if 结束。",
                        78: "解析 JSON。",
                        79: "准备结果列表。",
                        80: "是数组才处理。",
                        81: "遍历每条消息。",
                        82: "新建一条，用 LinkedHashMap 保证字段顺序。",
                        83: "角色，默认 user。",
                        84: "内容。",
                        85: "加进列表。",
                        86: "for 结束。",
                        87: "if 结束。",
                        88: "有内容。",
                        89: "写进进程内缓存，带过期时间。",
                        90: "if 结束。",
                        91: "返回历史。",
                        92: "捕获异常。",
                        93: "记警告，当作新会话。",
                        94: "返回空列表。",
                        95: "catch 结束。",
                        96: "方法结束。",
                    },
                },
                {
                    "name": "append(String, String, String)　追加一轮",
                    "range": (99, 123),
                    "what": "把这一轮的问答加进历史，超过 3 轮就砍掉最老的，刷新 TTL。",
                    "called_by": "AgentLoop.query（回答成功后）",
                    "inputs": "conversationId；question；answer",
                    "outputs": "无",
                    "fails": "Redis 写失败只记警告，进程内记忆仍然有效",
                    "lines": {
                        99: "公开方法。",
                        100: "会话 id 为空。",
                        101: "直接返回。",
                        102: "if 结束。",
                        104: "先读出已有历史，再复制一份可变的列表。",
                        105: "加用户这一句。",
                        106: "加助手这一句，答案截断到 200 字——模型不需要上一轮的完整措辞。",
                        108: "最多保留的条数：3 轮 × 2 条。",
                        109: "超了。",
                        110: "只留最后 6 条，前面的砍掉。",
                        111: "if 结束。",
                        113: "注释：先写内存，保证 Redis 挂了本轮记忆还在。",
                        114: "进程内缓存超量时清理过期项。",
                        115: "写进程内。",
                        117: "开始 try。",
                        118: "写 Redis，整个列表序列化成 JSON，TTL 30 分钟。",
                        119: "捕获异常。",
                        120: "记警告：只有进程内记忆，多实例时可能不一致。",
                        121: "填参数。",
                        122: "catch 结束。",
                        123: "方法结束。",
                    },
                },
                {
                    "name": "evictIfNeeded()　私有",
                    "range": (125, 131),
                    "what": "进程内缓存超过 1000 个会话时，清掉已过期的。",
                    "called_by": "append",
                    "inputs": "无",
                    "outputs": "无",
                    "lines": {
                        125: "私有方法。",
                        126: "没超过上限。",
                        127: "直接返回。",
                        128: "if 结束。",
                        129: "当前时间。",
                        130: "删掉所有已过期的条目。只清过期的，不清全部——避免把还在用的会话也删了。",
                        131: "方法结束。",
                    },
                },
                {
                    "name": "truncate(String, int)　私有",
                    "range": (133, 138),
                    "what": "截断答案，超长加省略号。",
                    "called_by": "append",
                    "inputs": "s 原串；max 上限",
                    "outputs": "String",
                    "lines": {
                        133: "私有静态方法。",
                        134: "null。",
                        135: "返回空串。",
                        136: "if 结束。",
                        137: "没超长原样，超长截断加「…」。",
                        138: "方法结束。",
                    },
                },
                {
                    "name": "三个常量 + 进程内缓存（第 33-55 行）",
                    "range": (33, 55),
                    "what": "TTL 30 分钟、最多 3 轮、答案截断 200 字；进程内最多 1000 个会话。",
                    "called_by": "本类各处",
                    "inputs": "无",
                    "outputs": "无",
                    "lines": {
                        33: "30 分钟没有新消息就清掉。旧上下文会污染新问题。",
                        35: "最多 3 轮问答。再多，历史会挤掉当前问题的注意力。",
                        37: "单条答案进历史时截断到 200 字。",
                        49: "进程内兜底：Redis 挂了也能记住上下文。",
                        51: "进程内缓存的条目：历史 + 过期时间。",
                        55: "进程内最多留 1000 个会话，防止内存吃光。",
                    },
                },
            ],
        },
        {
            "file": "UploadRateLimiter.java",
            "title": "UploadRateLimiter —— 上传限流（按用户名）",
            "role": "一分钟内传太多次就抛 429。挡的是手抖连点和脚本刷。",
            "relations": [
                ("谁用它", "ResumeService.upload（第 57 行）、batchUpload（第 71 行）。注意 batch 是整批只计一次。"),
                ("它用谁", "RedisKeys 拼 key；`opsForValue().increment`（原子自增）和 `expire`。"),
            ],
            "note": "实现只有 15 行：INCR → 第一次设过期 → 超了就抛。用的是「固定窗口计数器」，"
                    "最笨但足够——它要挡的是「一秒点十次」，不是精确控制 QPS。",
            "methods": [
                {
                    "name": "check(String)",
                    "range": (22, 39),
                    "what": "记一次上传，超过每分钟上限抛 429。Redis 挂了放行。",
                    "called_by": "ResumeService.upload、batchUpload",
                    "inputs": "userId 当前登录用户（从 JWT 取）",
                    "outputs": "无；超限抛 BizException",
                    "fails": "Redis 异常只记警告，放行",
                    "lines": {
                        22: "公开方法。",
                        23: "从配置读每分钟上限。",
                        24: "key：`ratelimit:upload:hr`。",
                        25: "开始 try。",
                        26: "INCR 原子自增，返回自增后的值。多实例并发也不会算错。",
                        27: "等于 1 说明这是窗口内第一次。",
                        28: "设 60 秒过期——只在第一次设，避免每次重置导致永不过期。",
                        29: "if 结束。",
                        30: "超过上限。",
                        31: "抛 429。",
                        32: "提示里带具体上限。",
                        33: "if 结束。",
                        34: "捕获自己抛的业务异常。",
                        35: "原样往上抛，不能被下面的 catch 吞掉。",
                        36: "捕获 Redis 异常。",
                        37: "只记警告，放行——限流是保护措施，不是业务正确性。",
                        38: "catch 结束。",
                        39: "方法结束。",
                    },
                },
            ],
        },
        {
            "file": "AgentRateLimiter.java",
            "title": "AgentRateLimiter —— 双层限流（分钟 + 天）",
            "role": "Agent 是全项目最贵的接口，一次问句 3–5 轮 LLM。一层限流挡不住「慢慢刷一天」。",
            "relations": [
                ("谁用它", "AgentController.query（第 44 行，进 Controller 第一件事就是限流）。"),
                ("它用谁", "RedisKeys 拼两个 key；和 UploadRateLimiter 用同一套 INCR + EXPIRE。"),
            ],
            "note": "两个 key 独立计数：`ratelimit:agent:min:hr`（1 分钟）和 `ratelimit:agent:day:hr`（1 天）。"
                    "分钟级防连点，日级才是真正的成本闸门。",
            "methods": [
                {
                    "name": "check(String)",
                    "range": (36, 42),
                    "what": "先查分钟级，再查日级。任何一层超了都抛。",
                    "called_by": "AgentController.query",
                    "inputs": "userId",
                    "outputs": "无；超限抛 BizException",
                    "fails": "Redis 异常放行",
                    "lines": {
                        36: "公开方法。",
                        37: "取限流配置。",
                        38: "第一层：分钟级 key。",
                        39: "上限、窗口 1 分钟、报错标签「每分钟」、单位「次查询」。",
                        40: "第二层：日级 key。",
                        41: "上限、窗口 1 天。",
                        42: "方法结束。",
                    },
                },
                {
                    "name": "hit(String, int, Duration, String, String)　私有",
                    "range": (44, 61),
                    "what": "通用计数：INCR → 首次设过期 → 超限抛。两层共用。",
                    "called_by": "check 调两次",
                    "inputs": "key、上限、窗口、标签、单位",
                    "outputs": "无",
                    "fails": "Redis 异常只记警告",
                    "lines": {
                        44: "私有方法。",
                        45: "开始 try。",
                        46: "原子自增。",
                        47: "窗口内第一次。",
                        48: "注释：为什么先 INCR 再 EXPIRE。",
                        49: "反过来会留下永不过期的 key——INCR 失败但过期已设。",
                        50: "设过期。",
                        51: "if 结束。",
                        52: "超过上限。",
                        53: "抛 429。",
                        54: "提示里带「每分钟」还是「每天」，用户知道等多久。",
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
        },
    ],
    "position": "Redis 在这七个容器里是**唯一可以挂的**。它存的全是「加速副本」和「临时状态」，"
                "没有一条业务数据是只存在 Redis 里的。",
    "position_bullets": [
        "去掉 ResumeStatusCache：前端轮询会打到 MySQL，一份简历解析 20 秒、每秒轮询一次，就是 20 次查询。功能正常，数据库压力涨。",
        "去掉 SemanticScoreCache：同一份简历投 5 个岗位就打 5 次分，其中重复的组合要多花一次 LLM 的钱。",
        "去掉 BoardCache：TOP N 每次都要跑那条带 CASE WHEN 的复杂 SQL。功能正常，慢。",
        "去掉 RedisLock：同一条消息被投两次时会重复解析，但「状态已是 EXTRACTED 就跳过」这层还在，不会真的解析两遍。",
        "去掉两个 Limiter：接口可以被无限刷。这是唯一一个「去掉之后不只是慢，而是有风险」的。",
    ],
})

# ============================================================ 模块 2：MQ
MODULES.append({
    "num": "2",
    "title": "RocketMQ 模块",
    "subtitle": "4 个类 · 一条消息从发到收的完整路径",
    "intro": "这个项目有两件耗时的活：解析 PDF（10–20 秒）、调 LLM 打分（3–8 秒）。"
             "都不能让用户等着。所以做成异步：接口只负责「存下来 + 发一条消息」，"
             "真正的活由消费者在后台干。这个模块就是那条异步链路的全部代码。",
    "base": "backend/src/main/java/com/resume/screening/mq",
    "review": [
        {
            "title": "为什么用消息队列，不直接调 Python",
            "text": "最直接的做法是：上传接口里直接 HTTP 调 Python，等它返回。三个问题：",
            "flow": """
【同步调用】
  用户上传 → Java 调 Python（等 15 秒）→ 返回 → 用户看到「成功」
  问题：
    ① 上传按钮转圈 15 秒，用户以为卡死了
    ② Python 挂了 → 这次上传直接失败，文件白传
    ③ 100 人同时上传 → 100 个线程都在等 Python，线程池耗尽

【消息队列】
  用户上传 → Java 存文件 + 发一条消息（几毫秒）→ 立刻返回
                    ↓
              Broker 把消息存磁盘
                    ↓
         Python 按自己的节奏消费，一次一份
  好处：
    ① 接口秒回
    ② Python 挂了消息还在，恢复后继续
    ③ 100 条消息排队，Python 不会被压垮
""",
            "bullets": [
                "代价：用户看到「上传成功」时，解析其实还没开始。所以前端要轮询状态（`/api/resumes/{id}/status`）。",
                "另一个代价：链路变长，出问题时排查要跨两个系统。所以每条消息都带 id 和重试次数。",
            ],
        },
        {
            "title": "RocketMQ 的四个角色",
            "text": "把它想成一个快递系统：寄件人、仓库、收件人、电话簿。",
            "flow": """
  Producer ──① 问：resume-extract 在哪个 Broker？──→ NameServer
     │                                                    │
     │ ←────────── ② 返回 Broker 地址 ──────────────────┘
     │
     ↓ ③ 写消息
  ┌─────────────────── Broker ─────────────────────┐
  │  topic: resume-extract                         │
  │  ┌─────┬─────┬─────┬─────┬─────┐               │
  │  │msg1 │msg2 │msg3 │msg4 │ ... │  ← 磁盘       │
  │  └─────┴─────┴─────┴─────┴─────┘               │
  └───────────────────────┬────────────────────────┘
                          │ ④ Consumer 长轮询来拉
                          ↓
                  ExtractConsumer（本项目）
""",
            "bullets": [
                "**NameServer**：无状态的路由中心，只回答「这个 topic 在哪个 Broker」。它挂了不影响已建立的连接，但新启动的 Consumer 找不到 Broker。",
                "**Broker**：消息真正落盘的地方。收到消息先写 CommitLog（顺序写磁盘），再异步建索引。所以写消息很快。",
                "**Producer**：本项目就是 `MqProducer`，发完会同步等 Broker 确认（`p.send()` 是同步的）。",
                "**Consumer**：本项目两个，各订阅一个 topic，各用各的 consumer group，互不抢消息。",
            ],
        },
        {
            "title": "一条消息从发出到消费完，经过五个节点",
            "text": "其中第 ④ 步的返回值决定了消息会不会丢。",
            "flow": """
① producer.send(msg)              同步等 Broker 确认
        ↓
② Broker 写入 CommitLog（磁盘）    返回 SendResult
        ↓
③ Consumer 长轮询拉到消息          执行 onMessages()
        ↓
④ 返回 CONSUME_SUCCESS  → Broker 记录消费位点，这条结束
   返回 RECONSUME_LATER → 进重试队列，延迟后再投
        ↓
⑤ 重试超过上限 → 进死信队列 %DLQ%group，需要人工处理
""",
            "bullets": [
                "**长轮询**：Consumer 问 Broker「有新消息吗」，没有就挂起等 30 秒，有就立刻返回。比每秒轮询省资源，也比纯推送好控制。",
                "**消费位点**：Broker 记着每个 group 消费到哪了。Consumer 重启后从位点继续，不会从头再来。",
                "**重试队列**：延迟递增，10 秒 → 30 秒 → 1 分钟 → 2 分钟……不是立刻重投。本项目配置的最大重试次数在 `app.mq.max-reconsume-times`。",
            ],
        },
        {
            "title": "为什么消费逻辑必须幂等",
            "text": "RocketMQ 保证的是「至少一次」（at-least-once），**不是**「恰好一次」。",
            "flow": """
两种情况下同一条消息会被投两次：

情况 A：处理完了，但返回 ACK 时网络断了
  Consumer: 干完了 → 返回 SUCCESS → 网络断 → Broker 没收到
  Broker: 以为没消费 → 过一会儿再投
  Consumer: 又干一遍

情况 B：处理到一半崩了
  Consumer: 干到一半 → 进程挂了
  Broker: 没收到 ACK → 重投
  Consumer: 重启后从头再干
""",
            "bullets": [
                "所以消费逻辑必须能承受「同一条消息处理两次」。",
                "本项目的两层幂等：第一层 Redis 锁（防并发），第二层状态检查（防串行）。",
                "为什么不用「恰好一次」：那需要事务消息 + 消费端事务，复杂度和性能代价都高。业务上能幂等，就没必要追求。",
            ],
        },
        {
            "title": "本项目的两个 topic",
            "text": "两个 topic 各管一段，互相不干扰。",
            "flow": """
resume-extract（解析）
  生产者：ResumeService.storeAndEnqueue（HR 上传、官网投递都发）
          ResumeService.retry（重试解析）
  消费者：ExtractConsumer
  消息体：ExtractMessage { messageId, resumeId, filePath, attempt, timestamp }

match-score（打分）
  生产者：ApplicationService.apply（HR 指派）
          PublicApplyService.apply（官网投递，简历已解析时）
          ExtractConsumer.promoteWaitingApplications（解析完成后接力）
  消费者：MatchConsumer
  消息体：MatchMessage { messageId, applicationId, resumeId, jobId, timestamp }
""",
            "bullets": [
                "为什么分两个 topic 不合成一个：解析和打分的消费者逻辑完全不同，混在一起要按类型分支，重试策略也没法分别配。",
                "两个 consumer group 名不同（`resume-extract-consumer` / `match-score-consumer`），所以就算有人误订阅同一个 topic，也不会互相抢消息。",
            ],
        },
    ],
    "map": """
  【解析链路】
  ResumeService.storeAndEnqueue ──sendAfterCommit──→ resume-extract
  ResumeService.retry ────────────sendAfterCommit──→      │
                                                          ↓
                                                  ExtractConsumer
                                                          │
                                     ┌────────────────────┼───────────────────┐
                                     ↓                    ↓                   ↓
                              读 PDF + 调 Python      写 resume 表      推进等待的投递
                              (storage + aiClient)   (parsed_json)    (promoteWaiting)
                                                                           │
  【打分链路】                                                              │
  ApplicationService.apply ────────sendAfterCommit──→ match-score ←────────┘
  PublicApplyService.apply ────────sendAfterCommit──→      │
                                                          ↓
                                                   MatchConsumer
                                                          │
                                     ┌────────────────────┼───────────────────┐
                                     ↓                    ↓                   ↓
                              规则分 + 语义分        写 job_application   更新 Redis 排行榜
                              (ScoreCalculator     (三个分数 + 技能)    (BoardCache.update)
                               + aiClient.match)
""",
    "classes": [
        {
            "file": "MqProducer.java",
            "title": "MqProducer —— 发消息的唯一出口",
            "role": "所有 topic 都从这一个类发出去，并且保证「事务提交成功后才发」。",
            "relations": [
                ("谁用它", "ResumeService（发解析消息，2 处）、PublicApplyService（发解析 + 打分）、ApplicationService（发打分）、ExtractConsumer（解析完接力发打分）。"),
                ("它用谁", "RocketMQ 的 `DefaultMQProducer`；`AppProperties` 读配置；`Json` 序列化消息体；Spring 的 `TransactionSynchronizationManager` 注册提交后回调。"),
            ],
            "note": "它只做两件事：**启动时建连接**、**发送时决定「现在发」还是「提交后发」**。"
                    "业务代码只需要记住一点：写库和发消息之间，永远用 `sendAfterCommit`。",
            "methods": [
                {
                    "name": "afterPropertiesSet()　启动",
                    "range": (33, 58),
                    "what": "Spring 创建完 Bean 后启动 RocketMQ 生产者。启动失败只记日志，不影响应用。",
                    "called_by": "Spring 容器",
                    "inputs": "无",
                    "outputs": "无；成功后 available=true",
                    "fails": "配置关闭或连接失败 → 只记日志，应用照常启动",
                    "lines": {
                        33: "@Override：实现 InitializingBean，创建后自动调。",
                        34: "方法签名。",
                        35: "配置里 MQ 关着。",
                        36: "记一条警告，说明异步链路不会启动。",
                        37: "直接返回。",
                        38: "if 结束。",
                        39: "创建生产者，指定 producer group。",
                        40: "NameServer 地址。",
                        41: "发送超时 5 秒——超过就认为失败，交给上层处理。",
                        42: "发送失败重试 2 次。注意这是**网络层重试**，不是业务重试。",
                        43: "关掉 VIP 通道。这个特性是给老版本用的，新版本不需要。",
                        44: "开始 try。",
                        45: "启动：建立到 Broker 的长连接。",
                        46: "保存实例，供 send 使用。",
                        47: "标记可用。",
                        48: "启动成功日志。",
                        49: "填参数。",
                        50: "捕获启动异常。",
                        51: "记错误：生产者起不来，异步链路降级为「等对账任务补投」。",
                        52: "开始 try。",
                        53: "关闭半开资源。",
                        54: "捕获关闭异常。",
                        55: "忽略。",
                        56: "catch 结束。",
                        57: "catch 结束。",
                        58: "方法结束。",
                    },
                },
                {
                    "name": "isAvailable()",
                    "range": (60, 62),
                    "what": "生产者是否就绪。",
                    "called_by": "目前没有调用方（保留给健康检查用）",
                    "inputs": "无",
                    "outputs": "boolean",
                    "lines": {
                        60: "公开方法。",
                        61: "直接返回字段。",
                        62: "方法结束。",
                    },
                },
                {
                    "name": "send(String, String, Object)　同步发送",
                    "range": (64, 77),
                    "what": "把对象序列化成 JSON，发到指定 topic，同步等 Broker 确认。",
                    "called_by": "sendAfterCommit 内部；以及需要「立即发」的场景",
                    "inputs": "topic；key（业务 id，用于查询和排查）；payload 消息体",
                    "outputs": "无",
                    "fails": "生产者未就绪抛 IllegalStateException；发送失败也抛",
                    "lines": {
                        64: "公开方法。",
                        65: "取生产者实例。用局部变量避免并发时被别的线程改掉。",
                        66: "还没启动。",
                        67: "直接抛异常——调用方要知道「消息发不出去」。",
                        68: "if 结束。",
                        69: "消息体序列化成 JSON，再转成 UTF-8 字节。",
                        70: "构造 RocketMQ 消息：topic、tag（`*` 表示不限）、key、body。",
                        71: "开始 try。",
                        72: "同步发送，等 Broker 返回 SendResult。",
                        73: "发送成功，记日志。**注意这里没打 msgId**——排查时要靠 key + 时间。",
                        74: "捕获发送异常。",
                        75: "包装成 IllegalStateException 抛出，带上 topic 和 key 方便定位。",
                        76: "catch 结束。",
                        77: "方法结束。",
                    },
                },
                {
                    "name": "sendAfterCommit(...)　事务后发送",
                    "range": (83, 103),
                    "what": "有事务就注册回调，等提交成功再发；没事务就立刻发。发送失败只记 ERROR，不抛。",
                    "called_by": "所有业务代码（这是对外的主入口）",
                    "inputs": "topic；key；payload",
                    "outputs": "无",
                    "fails": "发送失败只记 ERROR——上传接口不能因为 MQ 抖动而失败",
                    "lines": {
                        83: "公开方法。",
                        84: "先把「发送」包成一个 Runnable。",
                        85: "开始 try。",
                        86: "真正发送。",
                        87: "捕获异常。",
                        88: "记 ERROR：消息没发出去，等对账任务重投。",
                        89: "填参数。",
                        90: "catch 结束。",
                        91: "Runnable 结束。",
                        93: "判断当前有没有活跃事务。",
                        94: "注册一个事务同步回调。",
                        95: "@Override。",
                        96: "afterCommit：事务提交成功后执行。",
                        97: "跑那个 Runnable。",
                        98: "方法结束。",
                        99: "匿名类结束。",
                        100: "没有事务（比如 retry 方法）。",
                        101: "立刻发。",
                        102: "if 结束。",
                        103: "方法结束。",
                    },
                },
                {
                    "name": "shutdown()",
                    "range": (105, 111),
                    "what": "应用关闭时停掉生产者。",
                    "called_by": "Spring 容器销毁 Bean",
                    "inputs": "无",
                    "outputs": "无",
                    "lines": {
                        105: "@PreDestroy。",
                        106: "方法签名。",
                        107: "启动过才需要关。",
                        108: "关闭连接。",
                        109: "日志。",
                        110: "if 结束。",
                        111: "方法结束。",
                    },
                },
            ],
        },
        {
            "file": "ExtractMessage.java",
            "title": "ExtractMessage —— 解析消息的格式",
            "role": "定义「请解析这份简历」这条消息长什么样。生产者和消费者共同遵守的契约。",
            "relations": [
                ("谁用它", "ResumeService / PublicApplyService 构造它，MqProducer 序列化它，ExtractConsumer 反序列化它。"),
                ("它用谁", "谁也不调。纯数据载体，record 一行生成构造器和访问器。"),
            ],
            "note": "改字段要同时改三处：这个 record、`docs/message-contract.md`、以及消费端的解析逻辑。"
                    "所以字段刻意保持少——5 个，都是消费端真需要的。",
            "methods": [
                {
                    "name": "五个字段",
                    "range": (6, 13),
                    "what": "消息体定义。",
                    "called_by": "无（数据载体）",
                    "inputs": "构造时传五个值",
                    "outputs": "五个访问器",
                    "lines": {
                        6: "record 定义，JDK 16+ 语法。",
                        7: "消息唯一 id。目前消费端没读它，日志用的是 RocketMQ 的 msgId。",
                        8: "要解析的简历 id。消费端靠它查记录、加锁。",
                        9: "PDF 的相对路径。消费端用它读文件。",
                        10: "第几次尝试。生产端固定传 1，消费端以 reconsumeTimes 为准。",
                        11: "发送时间戳。",
                        12: "record body 开始。",
                    },
                },
            ],
        },
        {
            "file": "MatchMessage.java",
            "title": "MatchMessage —— 打分消息的格式",
            "role": "定义「请给这条投递打分」这条消息长什么样。",
            "relations": [
                ("谁用它", "ApplicationService、PublicApplyService、ExtractConsumer 构造；MatchConsumer 反序列化。"),
                ("它用谁", "纯数据载体。"),
            ],
            "note": "比解析消息多一个 `jobId`、少一个 `filePath`——打分要知道是哪个岗位，不需要读文件。",
            "methods": [
                {
                    "name": "五个字段",
                    "range": (6, 13),
                    "what": "消息体定义。",
                    "called_by": "无",
                    "inputs": "构造时传五个值",
                    "outputs": "五个访问器",
                    "lines": {
                        6: "record 定义。",
                        7: "消息唯一 id。同样没被消费端使用。",
                        8: "投递记录 id。这是消费端的主键——加锁、查记录、写结果都靠它。",
                        9: "简历 id。查画像用。",
                        10: "岗位 id。查岗位要求用。",
                        11: "发送时间戳。",
                        12: "record body 开始。",
                    },
                },
            ],
        },
        {
            "file": "ExtractConsumer.java",
            "title": "ExtractConsumer —— 解析链路的执行者",
            "role": "拿消息 → 加锁 → 读 PDF → 调 Python → 写回画像 → 推进等待中的投递。",
            "relations": [
                ("谁用它", "RocketMQ（订阅 `resume-extract`，consumer group 是 `resume-extract-consumer`）。"),
                ("它用谁", "`RedisLock` 做幂等；`StorageService.read` 读 PDF；`AiClient.extract` 调 Python；`ResumeMapper` / `JobApplicationMapper` 写库；`ResumeStatusCache` 写缓存；`MqProducer` 发下一条打分消息。"),
            ],
            "note": "这个类里三件事必须做对：**幂等**（同一条消息处理两次不能出错）、"
                    "**有界重试**（失败不能无限重投，也不能静默丢）、**不浪费调用**（注定失败的别重试）。"
                    "三件事分别在加锁、catch 分支、`isRetryable` 判断里。",
            "methods": [
                {
                    "name": "afterPropertiesSet()　启动",
                    "range": (62, 90),
                    "what": "创建并启动消费者，订阅解析 topic。",
                    "called_by": "Spring 容器",
                    "inputs": "无",
                    "outputs": "无",
                    "fails": "启动失败只记日志",
                    "lines": {
                        62: "@Override。",
                        63: "方法签名。",
                        64: "MQ 关着就不启动。",
                        65: "直接返回。",
                        66: "if 结束。",
                        67: "创建消费者，指定 consumer group。同 group 多实例会分摊消息。",
                        68: "NameServer 地址。",
                        69: "消费线程下限。",
                        70: "消费线程上限，和下限一样表示固定线程数。",
                        71: "一次消费 1 条，方便精确控制重试。",
                        72: "一次拉 1 条。",
                        73: "最大重试次数，超过进死信队列。",
                        74: "开始 try。",
                        75: "订阅 topic，`*` 表示所有 tag。",
                        76: "注册监听器，`this::onMessages` 是方法引用。",
                        77: "启动：建连接、开始长轮询。",
                        78: "保存实例，销毁时要关。",
                        79: "启动日志。",
                        80: "填参数。",
                        81: "填参数。",
                        82: "捕获启动异常。",
                        83: "记错误，不影响应用启动。",
                        84: "开始 try。",
                        85: "关掉半开资源。",
                        86: "捕获关闭异常。",
                        87: "忽略。",
                        88: "catch 结束。",
                        89: "catch 结束。",
                        90: "方法结束。",
                    },
                },
                {
                    "name": "onMessages(...)　批量入口",
                    "range": (92, 110),
                    "what": "逐条解析消息体，交给 handle。遇到要重试的立刻返回。",
                    "called_by": "RocketMQ 客户端",
                    "inputs": "messages 这一批；context 上下文",
                    "outputs": "CONSUME_SUCCESS / RECONSUME_LATER",
                    "lines": {
                        92: "方法签名。",
                        93: "遍历消息。",
                        94: "声明消息体。",
                        95: "开始 try。",
                        96: "字节转字符串，反序列化。",
                        97: "捕获解析异常。",
                        98: "坏消息，记日志。",
                        99: "跳过，**不重投**——重投也解析不了。",
                        100: "catch 结束。",
                        101: "消息体为空或缺 resumeId。",
                        102: "记日志。",
                        103: "跳过。",
                        104: "if 结束。",
                        105: "交给 handle。",
                        106: "要重试就立刻返回。",
                        107: "if 结束。",
                        108: "for 结束。",
                        109: "全部处理完。",
                        110: "方法结束。",
                    },
                },
                {
                    "name": "handle(MessageExt, ExtractMessage)　核心",
                    "range": (112, 192),
                    "what": "一条消息的完整处理：加锁 → 查状态 → 调 Python → 写回 → 触发打分。失败按可重试/不可重试分流。",
                    "called_by": "onMessages",
                    "inputs": "msg 原始消息（拿重试次数）；body 消息体",
                    "outputs": "CONSUME_SUCCESS / RECONSUME_LATER",
                    "fails": "任何异常都不外抛，转成业务状态",
                    "lines": {
                        112: "方法签名。",
                        113: "简历 id。",
                        114: "已被重投几次。",
                        115: "第几次尝试，从 1 开始。",
                        116: "锁的 key：按简历锁，不是按消息。",
                        118: "调 RedisLock.tryLock，120 秒过期。",
                        119: "没拿到锁。",
                        120: "说明另一个线程正在处理。",
                        121: "返回成功——不是失败，不该重投。",
                        122: "if 结束。",
                        124: "开始 try，finally 解锁。",
                        125: "查简历。",
                        126: "不存在。",
                        127: "记警告。",
                        128: "丢弃，重投也没用。",
                        129: "if 结束。",
                        130: "已经解析完成——**第二层幂等**。",
                        131: "上次处理成功但 ACK 丢了，Broker 又投一次。",
                        132: "直接返回，不重复调 AI。",
                        133: "if 结束。",
                        135: "状态改成 PARSING。",
                        136: "同步缓存，前端轮询立刻看到。",
                        138: "记录开始时间。",
                        139: "内层 try，只包住「调 AI + 写回」。",
                        140: "从磁盘读 PDF。",
                        141: "调 Python `/extract`，拿画像 JSON、原文、token。",
                        143: "解析画像 JSON。",
                        144: "取姓名。",
                        145: "取手机。",
                        146: "取邮箱。",
                        147: "算耗时。",
                        149: "一次更新五样：画像、原文、耗时、prompt 版本、联系方式。",
                        150: "联系方式作为参数。",
                        152: "写成功流水。",
                        154: "状态改 EXTRACTED。",
                        155: "画像缓存 1 小时。",
                        158: "推进等待中的投递——**接力点**。",
                        160: "完成日志。",
                        161: "填参数。",
                        162: "填参数。",
                        163: "返回成功。",
                        165: "捕获 AI 异常。",
                        166: "是不是最后一次。",
                        167: "不可重试，或已到上限。",
                        168: "错误信息截断到 480 字。",
                        169: "简历判 FAILED，等它的投递也判失败。",
                        170: "写失败流水。",
                        171: "错误日志。",
                        172: "填参数。",
                        173: "返回成功——已判失败，重投无意义。",
                        174: "if 结束。",
                        175: "可重试，记警告。",
                        176: "填参数。",
                        177: "返回重试。",
                        178: "捕获其他异常。",
                        179: "是不是最后一次。",
                        180: "最后一次。",
                        181: "判失败。",
                        182: "错误日志带堆栈。",
                        183: "返回成功。",
                        184: "if 结束。",
                        185: "还能重试。",
                        186: "填参数。",
                        187: "返回重试。",
                        188: "catch 结束。",
                        189: "finally：一定解锁。",
                        190: "用 token 解锁，只有加锁的人能解。",
                        191: "finally 结束。",
                        192: "方法结束。",
                    },
                },
                {
                    "name": "promoteWaitingApplications(long)　接力",
                    "range": (198, 217),
                    "what": "解析完了，把等这份简历的投递推进打分队列。",
                    "called_by": "handle（解析成功后）",
                    "inputs": "resumeId",
                    "outputs": "int 推进了几条",
                    "fails": "发消息失败会把记录退回 WAITING",
                    "lines": {
                        198: "私有方法。",
                        199: "查所有 WAITING 且用这份简历的投递。",
                        200: "计数器。",
                        201: "逐条处理。",
                        202: "原子抢占：`UPDATE ... WHERE status='WAITING'`，影响 1 行才算抢到。",
                        203: "没抢到，跳过。",
                        204: "if 结束。",
                        205: "开始 try。",
                        206: "发打分消息。",
                        207: "消息体。",
                        208: "时间戳。",
                        209: "计数 +1。",
                        210: "捕获发送异常。",
                        211: "发不出去就退回 WAITING，留给对账任务。",
                        212: "不回退的话，记录会永远卡在 SCORING。",
                        213: "记错误。",
                        214: "catch 结束。",
                        215: "for 结束。",
                        216: "返回推进条数。",
                        217: "方法结束。",
                    },
                },
                {
                    "name": "markFailed(long, String)　失败收尾",
                    "range": (220, 227),
                    "what": "简历判 FAILED，等它的投递一并判失败。",
                    "called_by": "handle（不可重试或重试耗尽）",
                    "inputs": "resumeId；err",
                    "outputs": "无",
                    "lines": {
                        220: "私有方法。",
                        221: "改状态 + 写错误信息。",
                        222: "同步缓存。",
                        223: "把等待中的投递全部判失败。",
                        224: "有受影响的。",
                        225: "记警告，带条数。",
                        226: "if 结束。",
                        227: "方法结束。",
                    },
                },
                {
                    "name": "logExtractCall / logExtractFailure / saveQuietly　三个流水方法",
                    "range": (232, 269),
                    "what": "把每次 AI 调用记进 ai_call_log：成功和失败都记，写失败只告警。",
                    "called_by": "handle",
                    "inputs": "resumeId、调用结果、耗时",
                    "outputs": "无",
                    "lines": {
                        232: "成功流水。",
                        233: "新建实体。",
                        234: "任务类型 EXTRACT。",
                        235: "简历 id。",
                        236: "模型名。",
                        237: "prompt 版本。",
                        238: "输入 token。",
                        239: "输出 token。",
                        240: "耗时。",
                        241: "抽取没有缓存。",
                        242: "1 = 成功。",
                        243: "写入。",
                        244: "方法结束。",
                        247: "失败流水。",
                        248: "新建实体。",
                        249: "任务类型。",
                        250: "简历 id。",
                        251: "失败时拿不到模型名。",
                        252: "版本也未知。",
                        253: "没有 token。",
                        254: "同上。",
                        255: "耗时保留。",
                        256: "没有缓存。",
                        257: "0 = 失败。",
                        258: "错误码。",
                        259: "写入。",
                        260: "方法结束。",
                        263: "写入方法。",
                        264: "开始 try。",
                        265: "插入。",
                        266: "捕获异常。",
                        267: "只告警，流水不影响业务。",
                        268: "catch 结束。",
                        269: "方法结束。",
                    },
                },
                {
                    "name": "textOf / truncate / shutdown　三个小工具",
                    "range": (271, 292),
                    "what": "取画像字段、截断字符串、关闭消费者。",
                    "called_by": "handle；Spring 容器",
                    "inputs": "见各方法",
                    "outputs": "见各方法",
                    "lines": {
                        271: "私有静态方法。",
                        272: "画像为 null。",
                        273: "返回 null。",
                        274: "if 结束。",
                        275: "path 取字段，缺失返回 MissingNode。",
                        276: "缺失或 null 返回 null，否则转文本。",
                        277: "方法结束。",
                        279: "私有静态方法。",
                        280: "null。",
                        281: "返回 null。",
                        282: "if 结束。",
                        283: "超长才截断。",
                        284: "方法结束。",
                        286: "@PreDestroy。",
                        287: "方法签名。",
                        288: "启动过才关。",
                        289: "关闭消费者。",
                        290: "日志。",
                        291: "if 结束。",
                        292: "方法结束。",
                    },
                },
            ],
        },
        {
            "file": "MatchConsumer.java",
            "title": "MatchConsumer —— 打分链路的执行者",
            "role": "规则分（Java 算）+ 语义分（查缓存或调 LLM）+ 综合分，写库，更新 Redis 排行榜。",
            "relations": [
                ("谁用它", "RocketMQ（订阅 `match-score`，group 是 `match-score-consumer`）。"),
                ("它用谁", "`RedisLock` 幂等；`ScoreCalculator` 算规则分；`SemanticScoreCache` 查/写语义分；`CalibrationService` 挑锚点；`AiClient.match` 调 Python；`JobApplicationMapper` 写结果；`BoardCache` 更新排行榜。"),
            ],
            "note": "它和 ExtractConsumer 结构几乎一样（锁 → 校验 → 干活 → 写回），差别在「干活」："
                    "解析是调一次 AI，打分是**先算规则分再调 AI**，而且多了两层缓存（语义分 + 锚点）。",
            "methods": [
                {
                    "name": "afterPropertiesSet()　启动",
                    "range": (66, 94),
                    "what": "订阅打分 topic 并启动消费者。",
                    "called_by": "Spring 容器",
                    "inputs": "无",
                    "outputs": "无",
                    "lines": {
                        66: "@Override。",
                        67: "方法签名。",
                        68: "MQ 关着。",
                        69: "返回。",
                        70: "if 结束。",
                        71: "创建消费者，group 是 match 专用的。",
                        72: "NameServer。",
                        73: "线程下限。",
                        74: "线程上限。",
                        75: "一次 1 条。",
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
                        86: "捕获异常。",
                        87: "记错误。",
                        88: "开始 try。",
                        89: "关闭。",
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
                    "what": "解析消息体，交给 handle。",
                    "called_by": "RocketMQ 客户端",
                    "inputs": "messages；context",
                    "outputs": "消费状态",
                    "lines": {
                        96: "方法签名。",
                        97: "遍历。",
                        98: "声明消息体。",
                        99: "开始 try。",
                        100: "反序列化。",
                        101: "捕获解析异常。",
                        102: "记日志。",
                        103: "跳过。",
                        104: "catch 结束。",
                        105: "缺 applicationId。",
                        106: "记日志。",
                        107: "跳过。",
                        108: "if 结束。",
                        109: "交给 handle。",
                        110: "要重试就返回。",
                        111: "if 结束。",
                        112: "for 结束。",
                        113: "全部成功。",
                        114: "方法结束。",
                    },
                },
                {
                    "name": "handle(MessageExt, MatchMessage)　核心",
                    "range": (116, 240),
                    "what": "加锁 → 校验 → 算规则分 → 查缓存或调 LLM → 合成 → 写库 → 更新排行榜。",
                    "called_by": "onMessages",
                    "inputs": "msg；body",
                    "outputs": "消费状态",
                    "lines": {
                        116: "方法签名。",
                        117: "投递 id。",
                        118: "重投次数。",
                        119: "第几次尝试。",
                        120: "锁的 key：按投递锁。",
                        122: "加锁 120 秒。",
                        123: "没抢到。",
                        124: "别人在处理。",
                        125: "返回成功。",
                        126: "if 结束。",
                        128: "开始 try。",
                        129: "查投递记录。",
                        130: "不存在。",
                        131: "记警告。",
                        132: "丢弃。",
                        133: "if 结束。",
                        134: "已经 SCORED——第二层幂等。",
                        135: "ACK 丢了导致的重投。",
                        136: "直接返回，不重复花钱。",
                        137: "if 结束。",
                        139: "查岗位。",
                        140: "查简历。",
                        141: "有一个不存在。",
                        142: "拼错误原因。",
                        143: "判失败。",
                        144: "返回。",
                        145: "if 结束。",
                        146: "简历还没解析完。",
                        147: "判失败。",
                        148: "返回。",
                        149: "if 结束。",
                        151: "解析画像。",
                        152: "画像为空。",
                        153: "判失败。",
                        154: "返回。",
                        155: "if 结束。",
                        157: "记录开始时间。",
                        158: "**算规则分**：纯 Java，不会失败。",
                        159: "加分技能列表。",
                        161: "内层 try。",
                        162: "当前 prompt 版本。",
                        163: "是否命中缓存。",
                        164: "用了几个锚点。",
                        165: "语义分结果容器。",
                        167: "查语义分缓存。",
                        168: "参数：简历、岗位、版本。",
                        169: "版本放在 value 里比对。",
                        170: "命中。",
                        171: "标记。",
                        172: "用缓存值构造结果，token 全 0。",
                        173: "分数和理由。",
                        174: "版本。",
                        175: "没命中。",
                        176: "挑锚点：最多 3 个历史录用者。",
                        177: "先走向量相似度，失败退本地。",
                        178: "参数。",
                        179: "调 Python `/match`。",
                        180: "岗位标题。",
                        181: "JD + 技能 + 画像 + 锚点。",
                        182: "记锚点数量。",
                        183: "写缓存。",
                        184: "key 只用简历+岗位。",
                        185: "分数、理由、版本。",
                        186: "if 结束。",
                        188: "规则分转 BigDecimal。",
                        189: "语义分转 BigDecimal。",
                        190: "**综合分 = 规则 × 0.6 + 语义 × 0.4**。",
                        191: "两个 multiply。",
                        192: "保留 2 位小数。",
                        194: "一次更新：三个分数、命中/缺失技能、理由、状态 SCORED。",
                        195: "三个分数。",
                        196: "命中技能转 JSON。",
                        197: "缺失技能。",
                        198: "AI 理由。",
                        200: "更新 Redis 排行榜：ZADD。",
                        202: "算耗时。",
                        203: "写流水（命中缓存也写）。",
                        205: "完成日志，分项分都打出来。",
                        206: "填参数。",
                        207: "填参数。",
                        208: "三个分项。",
                        209: "三个总分。",
                        210: "耗时、缓存、锚点数。",
                        211: "返回成功。",
                        213: "捕获 AI 异常。",
                        214: "是不是最后一次。",
                        215: "不可重试或到上限。",
                        216: "判失败。",
                        217: "写失败流水。",
                        218: "填参数。",
                        219: "错误日志。",
                        220: "填参数。",
                        221: "返回成功。",
                        222: "if 结束。",
                        223: "可重试。",
                        224: "填参数。",
                        225: "返回重试。",
                        226: "catch 结束。",
                        228: "捕获其他异常。",
                        229: "是不是最后一次。",
                        230: "最后一次。",
                        231: "判失败。",
                        232: "错误日志。",
                        233: "返回成功。",
                        234: "if 结束。",
                        235: "还能重试。",
                        236: "填参数。",
                        237: "返回重试。",
                        238: "finally。",
                        239: "解锁。",
                        240: "方法结束。",
                    },
                },
                {
                    "name": "fail(long, String)　工具",
                    "range": (242, 244),
                    "what": "投递判失败并写原因。",
                    "called_by": "handle 多处",
                    "inputs": "applicationId；errorMsg",
                    "outputs": "无",
                    "lines": {
                        242: "私有方法。",
                        243: "改状态 + 写原因。",
                        244: "方法结束。",
                    },
                },
                {
                    "name": "logMatchCall / logMatchFailure / saveQuietly　三个流水方法",
                    "range": (249, 290),
                    "what": "记录打分调用。命中缓存也要记，否则命中率的分母是错的。",
                    "called_by": "handle",
                    "inputs": "投递、岗位、简历、结果、耗时",
                    "outputs": "无",
                    "lines": {
                        249: "成功流水。",
                        250: "新建实体。",
                        251: "任务类型 MATCH。",
                        252: "投递 id。",
                        253: "岗位 id。",
                        254: "简历 id。",
                        255: "模型名，缓存命中时是 cache。",
                        256: "版本。",
                        257: "输入 token。",
                        258: "输出 token。",
                        259: "耗时。",
                        260: "是否命中。",
                        261: "1 = 成功。",
                        262: "写入。",
                        263: "调用。",
                        264: "方法结束。",
                        266: "失败流水。",
                        267: "新建。",
                        268: "任务类型。",
                        269: "投递。",
                        270: "岗位。",
                        271: "简历。",
                        272: "模型未知。",
                        273: "版本未知。",
                        274: "没有 token。",
                        275: "同上。",
                        276: "耗时保留。",
                        277: "没有缓存。",
                        278: "0 = 失败。",
                        279: "错误码。",
                        280: "写入。",
                        281: "调用。",
                        282: "方法结束。",
                        284: "写入方法。",
                        285: "开始 try。",
                        286: "插入。",
                        287: "捕获。",
                        288: "只告警。",
                        289: "catch 结束。",
                        290: "方法结束。",
                    },
                },
                {
                    "name": "truncate / shutdown　两个小工具",
                    "range": (292, 306),
                    "what": "截断字符串、关闭消费者。",
                    "called_by": "错误信息落库前；Spring 容器",
                    "inputs": "见各方法",
                    "outputs": "见各方法",
                    "lines": {
                        292: "私有静态方法。",
                        293: "null。",
                        294: "返回 null。",
                        295: "if 结束。",
                        296: "超长才截断。",
                        297: "方法结束。",
                        299: "@PreDestroy。",
                        300: "方法签名。",
                        301: "启动过才关。",
                        302: "关闭。",
                        303: "日志。",
                        304: "if 结束。",
                        305: "方法结束。",
                        306: "类结束。",
                    },
                },
            ],
        },
    ],
    "position": "MQ 是这条系统的「异步骨架」。没有它，上传接口会阻塞 15 秒，而且 Python 一挂整个功能就不可用。",
    "position_bullets": [
        "去掉 MQ：上传要同步调 Python，接口响应从 200ms 变成 15s；Python 不可用时上传直接失败。",
        "去掉 MQ：没有重试机制。LLM 偶尔超时（2002）只能让用户重新上传。",
        "去掉 MQ：解析和打分耦合成一条长链路，任何一步失败整个投递就废了。现在解析失败只影响简历，打分失败只影响这一条投递。",
        "MQ 本身挂了怎么办：`MqProducer.afterPropertiesSet` 启动失败只记日志，应用照常启动；上传仍能落库，只是消息发不出去，靠对账任务（`ReconcileJob`）补投。",
    ],
})

# ============================================================ 模块 3：安全
MODULES.append({
    "num": "3",
    "title": "安全模块",
    "subtitle": "4 个类 · 登录之后，每个请求怎么证明「我是谁」",
    "intro": "这个模块不写业务，只解决一个问题：**请求进来时，怎么知道是谁、能不能进**。"
             "答案是无状态 JWT：登录时发一张签了名的票，之后每个请求带着票来，服务端验签。"
             "四个类分别负责：签发（JwtService）、验证（JwtAuthFilter）、规则（SecurityConfig）、取身份（CurrentUser）。",
    "base": "backend/src/main/java/com/resume/screening/security",
    "review": [
        {
            "title": "先分清：认证（Authentication）和授权（Authorization）",
            "text": "两个词长得像，做的事完全不同。代码里也是两层。",
            "flow": """
认证：你是谁？
  ├─ 没带 token → 401 Unauthorized
  ├─ token 过期 / 签名不对 / 版本对不上 → 401
  └─ 通过 → 往 SecurityContext 里放一个「已认证」标记
                    ↓
授权：你能不能进这个接口？
  ├─ /api/public/** → 谁都行（求职者投递）
  ├─ /api/** → 必须是 HR 或 ADMIN
  └─ 角色不够 → 403 Forbidden

401 是「我不知道你是谁」，403 是「我知道你是谁，但你没权限」。
""",
            "bullets": [
                "本项目里，认证在 `JwtAuthFilter`，授权在 `SecurityConfig` 的 `authorizeHttpRequests`。",
                "为什么 401 和 403 要分开：前端处理方式不同。401 → 跳登录页；403 → 提示「没有权限」，不要跳登录。",
            ],
        },
        {
            "title": "JWT 是什么：三段字符串，前两段能随便看",
            "text": "形如 `xxxxx.yyyyy.zzzzz`。三段分别是头、载荷、签名。",
            "flow": """
eyJhbGciOiJIUzI1NiJ9 . eyJzdWIiOiJociIsInJvbGUiOiJIUiJ9 . 4pcPyMD69...
        ↑                        ↑                            ↑
     header                   payload                     signature
  用什么算法            用户名、角色、版本、过期时间      用密钥做的签名
  （Base64，能解）        （Base64，能解，别放密码）      （改一个字就验不过）
""",
            "bullets": [
                "**不是加密，是签名**。任何人拿到 token 都能解开前两段看到内容。所以绝不能放密码、身份证号。",
                "签名的作用是「防篡改」：把 payload 里的 role 从 HR 改成 ADMIN，签名立刻对不上，服务端拒绝。",
                "本项目 payload 里只有四样：`sub`（用户名）、`role`、`ver`（版本号）、`iat`/`exp`（签发和过期时间）。",
            ],
        },
        {
            "title": "无状态 vs Session：为什么选 JWT",
            "text": "Session 是「服务端记着谁登录了」，JWT 是「客户端自己带着凭证」。",
            "flow": """
【Session】
  登录 → 服务端建 session（存内存或 Redis）→ 返回 sessionId（放 Cookie）
  每次请求 → 带 Cookie → 服务端查「这个 sessionId 对应谁」
  问题：多实例部署时，A 机器建的 session，B 机器不认识
        → 要共享 Session（Redis）或做粘性会话

【JWT】
  登录 → 服务端签名发一张票 → 客户端存起来
  每次请求 → 带 Authorization: Bearer xxx → 服务端验签，直接从票里读出「你是谁」
  好处：服务端不用存，多实例天然支持
""",
            "bullets": [
                "代价一：票签发出去就收不回来。这是 JWT 最大的坑，下一节讲怎么解决。",
                "代价二：票比 sessionId 大（几百字节 vs 几十字节），每个请求都多传一点。这个项目能接受。",
            ],
        },
        {
            "title": "JWT 收不回来，怎么撤销：token_version",
            "text": "这是本项目对「无状态」代价的答案。",
            "flow": """
sys_user 表加一列 token_version，默认 0

登录：
  签发 token，payload 里写 ver = 当前版本号（0）

每个请求：
  验签通过 → 查库拿当前版本号 → 和 token 里的比对
    ├─ 相等 → 认证通过
    └─ 不等 → 401，请重新登录

改密码：
  UPDATE sys_user SET token_version = token_version + 1
  → 版本变成 1，所有 ver=0 的旧票立刻失效
""",
            "bullets": [
                "代价：每个带 token 的请求多查一次库。`username` 上有唯一索引，微秒级，这个量级完全划算。",
                "副作用：改密码会把所有设备踢下线（包括当前这台）。这是预期行为，不是 bug。",
                "为什么不用黑名单：黑名单要存到 token 过期为止，还得定期清理；版本号一个字段搞定，不用清理。",
                "为什么不把权限点塞进 token：角色只有两个，塞进去反而收不回来。要更细的权限就查库。",
            ],
        },
        {
            "title": "过滤器在 Spring Security 链的哪个位置",
            "text": "Spring Security 是一串过滤器，请求依次经过。我们的 JWT 过滤器插在「用户名密码认证」之前。",
            "flow": """
请求
  ↓
[CORS 过滤器]                    处理跨域预检
  ↓
[JwtAuthFilter]                  ← 本项目加的：验 token、查库、塞身份
  ↓
[UsernamePasswordAuthenticationFilter]  ← 本项目禁用了表单登录，不干活
  ↓
[授权规则 authorizeHttpRequests]  ← 判断这个路径要不要身份、角色够不够
  ↓
Controller
""",
            "bullets": [
                "为什么插在 `UsernamePasswordAuthenticationFilter` 前：要在授权规则做判断之前，把身份准备好。",
                "`JwtAuthFilter` 特意不加 `@Component`：加了会被 Spring Boot 自动注册到 Servlet 链，导致跑两遍。由 `SecurityConfig` 手工 `new`，只挂在 Security 链上。",
            ],
        },
    ],
    "map": """
【登录时】
  前端 POST /api/auth/login
        ↓
  AuthService.login ──→ JwtService.issue ──→ 签名，返回 token
        ↑                                        │
  sys_user 表（校验密码）                         ↓
                                          前端存起来

【之后每个请求】
  前端带 Authorization: Bearer xxx
        ↓
  ┌──────────────────────────────────────────────────────┐
  │ JwtAuthFilter                                        │
  │   ① JwtService.parse   验签 + 检查过期 + 检查有 exp   │
  │   ② 查 sys_user        用户存在？启用？版本号一致？   │
  │   ③ 写 SecurityContext 放 username + ROLE_xx         │
  └───────────────────────┬──────────────────────────────┘
                          ↓
  ┌──────────────────────────────────────────────────────┐
  │ SecurityConfig 的授权规则                             │
  │   /api/auth/login、/api/public/**、/error → 放行      │
  │   /api/** → 需要 ROLE_HR 或 ROLE_ADMIN               │
  └───────────────────────┬──────────────────────────────┘
                          ↓
                     Controller
                          ↓
                  CurrentUser.username()
""",
    "classes": [
        {
            "file": "JwtService.java",
            "title": "JwtService —— 签发和验签",
            "role": "把「用户名 + 角色 + 版本号」签成一张票；也能验票、读出里面的东西。",
            "relations": [
                ("谁用它", "AuthService.login（签发）、JwtAuthFilter（验签）、AuthController（读 ttl 告诉前端有效期）。"),
                ("它用谁", "`AppProperties` 读密钥和有效期；jjwt 库做签名和解析；`Keys.hmacShaKeyFor` 把字符串转成密钥。"),
            ],
            "note": "纯工具类，不碰数据库、不碰业务。它只保证两件事：**签名对**、**没过期**。"
                    "「这个账号还被允许登录吗」是 `JwtAuthFilter` 查库判断的，不在这。",
            "methods": [
                {
                    "name": "JwtService(AppProperties)　构造",
                    "range": (38, 48),
                    "what": "读密钥和有效期。密钥太短直接让启动失败。",
                    "called_by": "Spring 创建 Bean",
                    "inputs": "props 配置类",
                    "outputs": "无",
                    "fails": "密钥为空或不足 32 字节 → 启动中断",
                    "lines": {
                        38: "构造方法。",
                        39: "读密钥字符串。",
                        40: "为空，或字节数 < 32。",
                        41: "注释：与其让 jjwt 抛看不懂的 WeakKeyException，不如启动就说清楚。",
                        42: "抛异常，提示明确。",
                        43: "说明要求：HS256 需要 256 bit。",
                        44: "以及当前长度。",
                        45: "if 结束。",
                        46: "字符串转 HMAC-SHA 密钥。后面签发和验签都用它。",
                        47: "有效期，至少 1 小时——防止配置写 0 导致 token 一签发就过期。",
                        48: "构造结束。",
                    },
                },
                {
                    "name": "issue(String, String, int)　签发",
                    "range": (54, 64),
                    "what": "生成 token：用户名做 subject，角色和版本号做 claim，加时间，签名。",
                    "called_by": "AuthService.login（第 53 行）",
                    "inputs": "username；role；tokenVersion 当前版本号",
                    "outputs": "String 三段式 JWT",
                    "lines": {
                        54: "公开方法。",
                        55: "当前时间。",
                        56: "JWT 构造器。",
                        57: "subject 放用户名，规范字段。",
                        58: "自定义字段 role。",
                        59: "自定义字段 ver。改密码后库里 +1，这张票就对不上了。",
                        60: "签发时间。",
                        61: "过期时间 = 现在 + ttl。",
                        62: "签名。算法由密钥长度推断。",
                        63: "压成字符串。",
                        64: "方法结束。",
                    },
                },
                {
                    "name": "parse(String)　验签",
                    "range": (73, 94),
                    "what": "校验签名和有效期，通过就返回载荷；任何问题都返回 empty。",
                    "called_by": "JwtAuthFilter.doFilterInternal（第 53 行）",
                    "inputs": "token",
                    "outputs": "Optional<Claims>",
                    "fails": "不抛异常，全部返回 empty",
                    "lines": {
                        73: "公开方法。",
                        74: "空 token。",
                        75: "返回空。",
                        76: "if 结束。",
                        77: "开始 try。",
                        78: "创建解析器。",
                        79: "指定验签密钥——换密钥，所有旧 token 立刻失效。",
                        80: "构建。",
                        81: "解析并验签。签名不对会抛 JwtException。",
                        82: "取出载荷。",
                        83: "注释：exp 在规范里是可选的。",
                        84: "本服务只签发带 exp 的 token，缺 exp 一律不认——否则留了个永久有效的口子。",
                        85: "没有过期时间。",
                        86: "记 debug。",
                        87: "拒绝。",
                        88: "if 结束。",
                        89: "通过，返回载荷。",
                        90: "捕获 JWT 异常和参数异常。",
                        91: "记 debug——token 过期是常态，不是故障。",
                        92: "返回空。",
                        93: "catch 结束。",
                        94: "方法结束。",
                    },
                },
                {
                    "name": "ttl() / roleOf() / versionOf()　三个读取方法",
                    "range": (96, 112),
                    "what": "读有效期、读角色、读版本号。",
                    "called_by": "AuthService.login（ttl）、JwtAuthFilter（versionOf）",
                    "inputs": "见各方法",
                    "outputs": "见各方法",
                    "lines": {
                        96: "公开方法。",
                        97: "返回字段。",
                        98: "方法结束。",
                        100: "公开静态方法。",
                        101: "取 role 字段。",
                        102: "null 兜底成 HR。",
                        103: "方法结束。",
                        109: "公开静态方法。",
                        110: "取 ver 字段。",
                        111: "是数字转 int，否则 0。0 正好等于新用户初始版本，所以升级前签发的 token 不会被集体踢掉。",
                        112: "方法结束。",
                    },
                },
            ],
        },
        {
            "file": "CurrentUser.java",
            "title": "CurrentUser —— 取当前登录用户",
            "role": "所有需要「谁在操作」的地方都走它。从 SecurityContext 取，不读请求头。",
            "relations": [
                ("谁用它", "ResumeController（限流用用户名）、AgentController（限流）、AuthController.me、以及所有要记审计日志的地方。"),
                ("它用谁", "`SecurityContextHolder`——JwtAuthFilter 认证成功后把身份放在这。"),
            ],
            "note": "这个类只有 44 行，但它是**安全边界**：以前读 `X-User-Id` 请求头，"
                    "等于谁都能自称 HR，改个头还能绕过限流。现在身份只认服务端签发的 token。",
            "methods": [
                {
                    "name": "username()",
                    "range": (22, 32),
                    "what": "返回当前登录用户名。没登录或匿名就抛 401。",
                    "called_by": "Controller 里需要用户名的场景",
                    "inputs": "无",
                    "outputs": "String 用户名",
                    "fails": "未认证 → BizException(401)",
                    "lines": {
                        22: "公开静态方法。",
                        23: "从 SecurityContext 取认证对象。",
                        24: "为空、未认证、或没有 principal。",
                        25: "抛 401。",
                        26: "if 结束。",
                        27: "取 principal。",
                        28: "是 String 且不是匿名用户。",
                        29: "返回用户名。",
                        30: "if 结束。",
                        31: "其他情况（匿名）也抛 401。",
                        32: "方法结束。",
                    },
                },
                {
                    "name": "role()",
                    "range": (34, 43),
                    "what": "返回当前用户角色，去掉 `ROLE_` 前缀。",
                    "called_by": "目前没有调用方（保留能力）",
                    "inputs": "无",
                    "outputs": "String 角色",
                    "fails": "未认证 → 401",
                    "lines": {
                        34: "公开静态方法。",
                        35: "取认证对象。",
                        36: "为空或未认证。",
                        37: "抛 401。",
                        38: "if 结束。",
                        39: "取权限列表，找第一个。",
                        40: "findFirst。",
                        41: "去掉 `ROLE_` 前缀——Spring 内部存的是 ROLE_HR。",
                        42: "没有就默认 HR。",
                        43: "方法结束。",
                    },
                },
            ],
        },
        {
            "file": "JwtAuthFilter.java",
            "title": "JwtAuthFilter —— 每个请求的安检口",
            "role": "从 Authorization 头取 token，验签 + 查库 + 比对版本，通过就把身份放进 SecurityContext。",
            "relations": [
                ("谁用它", "Spring Security 链——由 `SecurityConfig` 手工 `new` 并插到 `UsernamePasswordAuthenticationFilter` 前面。"),
                ("它用谁", "`JwtService.parse` 验签；`SysUserMapper` 查用户状态和版本；`SecurityContextHolder` 存身份。"),
            ],
            "note": "它的关键设计是「**解析失败也往下走**」：不在这里返回 401，而是当匿名放过去。"
                    "因为公开接口（求职者投递页）也可能带着一个过期 token——用户之前在同一个浏览器登录过后台。"
                    "放过去之后，授权规则只拦需要身份的那部分。",
            "methods": [
                {
                    "name": "doFilterInternal(...)　每请求",
                    "range": (46, 56),
                    "what": "取 token，能解析就认证，解析不了就放过去。",
                    "called_by": "Servlet 过滤器链（每个请求）",
                    "inputs": "request / response / chain",
                    "outputs": "无；副作用是往 SecurityContext 塞身份",
                    "fails": "不返回错误，一律放行",
                    "lines": {
                        46: "@Override：OncePerRequestFilter 保证一个请求只走一次。",
                        47: "方法签名。",
                        48: "三个参数。",
                        49: "接口要求的异常声明。",
                        50: "取 Authorization 头。",
                        51: "有值且以 `Bearer ` 开头。",
                        52: "砍掉前缀，trim 空格。",
                        53: "解析。成功才认证；失败什么都不做。",
                        54: "if 结束。",
                        55: "无论认证成没成，都继续往下走。",
                        56: "方法结束。",
                    },
                },
                {
                    "name": "authenticate(Claims)　核心",
                    "range": (58, 92),
                    "what": "拿用户名查库：用户存在、状态启用、版本号一致，三者都过才认证。",
                    "called_by": "doFilterInternal",
                    "inputs": "claims 已验签的载荷",
                    "outputs": "无",
                    "fails": "查库异常按未认证处理（fail-closed）",
                    "lines": {
                        58: "私有方法。",
                        59: "subject 里是用户名。",
                        60: "为空或全空格。",
                        61: "不认证。",
                        62: "if 结束。",
                        64: "声明变量。",
                        65: "开始 try。",
                        66: "查用户，只 select 五个字段。",
                        67: "指定列——不查 password_hash。",
                        68: "id、用户名、角色、状态、版本号。",
                        69: "WHERE username = ?。",
                        70: "捕获查库异常。",
                        71: "注释：fail-closed，宁可让人重登，也不放行无法验证的 token。",
                        72: "安全设计的默认姿势：不确定就拒绝。",
                        73: "记警告。",
                        74: "不认证。",
                        75: "catch 结束。",
                        77: "用户不存在，或状态不是 1。",
                        78: "记 debug：token 作废。",
                        79: "不认证。",
                        80: "if 结束。",
                        81: "库里没有版本号。",
                        82: "或版本号和 token 对不上——改过密码。",
                        83: "记 debug。",
                        84: "不认证。",
                        85: "if 结束。",
                        87: "注释：角色以库里的为准。",
                        88: "管理员改了角色，不该等旧 token 过期才生效。",
                        89: "构造认证对象。",
                        90: "principal 放用户名；密码传 null；权限加 ROLE_ 前缀。",
                        91: "放进 SecurityContext，Controller 就能用 CurrentUser 取到。",
                        92: "方法结束。",
                    },
                },
            ],
        },
        {
            "file": "SecurityConfig.java",
            "title": "SecurityConfig —— 规则都在这",
            "role": "定义放行名单、角色要求、认证失败的响应格式，并把 JWT 过滤器插进链里。",
            "relations": [
                ("谁用它", "Spring 容器（生成 SecurityFilterChain Bean），整条安全链由它组装。"),
                ("它用谁", "`JwtService` 和 `SysUserMapper` 传给过滤器；`CorsConfigurationSource` 处理跨域；`Json` + `ErrorCode` 写错误响应。"),
            ],
            "note": "放行名单只有三项：登录接口、求职者公开接口、`/error`。"
                    "第三项很多人会漏——拦了 `/error` 会把 404 改写成 401，排查时非常迷惑。",
            "methods": [
                {
                    "name": "passwordEncoder()",
                    "range": (47, 51),
                    "what": "注册 BCrypt 密码加密器。",
                    "called_by": "Spring 容器；AuthService 注入使用",
                    "inputs": "无",
                    "outputs": "PasswordEncoder",
                    "lines": {
                        47: "@Bean。",
                        48: "方法签名。",
                        49: "strength=10，单次几十毫秒——够挡爆破，又不拖慢登录。",
                        50: "BCrypt 每次加密用随机盐，同一密码两次结果不同，但都能被 matches 校验。",
                        51: "方法结束。",
                    },
                },
                {
                    "name": "securityFilterChain(HttpSecurity)　核心",
                    "range": (53, 78),
                    "what": "配置整条安全链：关掉不需要的、开启 JWT、定放行名单和角色规则。",
                    "called_by": "Spring 容器",
                    "inputs": "http 配置构造器",
                    "outputs": "SecurityFilterChain",
                    "lines": {
                        53: "@Bean。",
                        54: "方法签名。",
                        55: "开始链式配置。",
                        56: "注释：身份只走 Authorization 头。",
                        57: "关 CSRF——不用 Cookie，没有这个攻击面。",
                        58: "开 CORS，用 WebConfig 的配置。",
                        59: "关表单登录。",
                        60: "关 HTTP Basic。",
                        61: "STATELESS：不建 Session。",
                        62: "开始配授权规则。",
                        63: "注释：预检请求不带 token。",
                        64: "OPTIONS 全放行，否则跨域失败。",
                        65: "登录接口放行。",
                        66: "求职者公开接口放行。",
                        67: "`/error` 放行——拦了会把 404 变 401。",
                        68: "注释：后台接口。",
                        69: "其余 `/api/**` 要 HR 或 ADMIN。",
                        70: "注释：兜底。",
                        71: "非 `/api` 也要求登录。",
                        72: "配异常处理。",
                        73: "未认证 → 401。",
                        74: "角色不够 → 403。",
                        75: "插入 JWT 过滤器（手工 new，见类注释）。",
                        76: "插在用户名密码认证之前。",
                        77: "构建。",
                        78: "方法结束。",
                    },
                },
                {
                    "name": "writeError(HttpServletResponse, ErrorCode)　私有",
                    "range": (84, 89),
                    "what": "把错误写成项目统一的 JSON 格式。",
                    "called_by": "securityFilterChain 里两个 handler 回调",
                    "inputs": "response；错误码",
                    "outputs": "无",
                    "lines": {
                        84: "私有方法。",
                        85: "设 HTTP 状态码。",
                        86: "Content-Type 设 JSON。",
                        87: "字符集 UTF-8，否则中文乱码。",
                        88: "把 ApiResponse 序列化写回去，格式和正常接口一致。",
                        89: "方法结束。",
                    },
                },
            ],
        },
    ],
    "position": "安全层是**唯一一个「去掉之后会出事」的模块**——不是变慢，是数据泄露。",
    "position_bullets": [
        "去掉 JwtAuthFilter：所有 `/api/**` 都会变成 401（没有身份），系统直接不可用。",
        "去掉 SecurityConfig 的角色规则：登录就能访问所有接口，包括删除岗位、看所有候选人联系方式。",
        "没有 token_version：密码泄露后改密码，旧 token 还能用满 8 小时——等于没改。",
        "没有 CurrentUser：又要回到读 `X-User-Id` 请求头的写法，谁都能自称 HR，限流也能改头绕过。",
    ],
})

# ============================================================ 模块 4：AI 服务
MODULES.append({
    "num": "4",
    "title": "AI 服务模块",
    "subtitle": "Python + FastAPI · 三个链、一个 LLM 客户端、四个端点",
    "intro": "这是项目里唯一一个 Python 服务。它刻意保持**无状态、不连数据库**——"
             "Java 把数据准备好传过来，它只负责调模型、返回 JSON。"
             "所以它可以随时重启、可以水平扩容，也不需要和 Java 共享任何表结构。",
    "base": "ai-service/app",
    "review": [
        {
            "title": "为什么单独拆一个 Python 服务",
            "text": "Java 也能调 LLM，为什么不用 Java 写？三个理由：",
            "bullets": [
                "**生态**：LangChain、Pydantic、各种模型的 SDK 都在 Python 侧更成熟。用 Java 调 LLM 要自己拼 HTTP、自己处理重试和 schema。",
                "**职责单一**：这个服务只做「文本进、JSON 出」，不碰数据库、不碰业务规则。所以它没有 Mapper、没有事务、没有权限。",
                "**可替换**：哪天要换成本地模型（Ollama）或者换一家 API，只改这个服务，Java 一行不动。",
            ],
        },
        {
            "title": "四个端点分别干什么",
            "text": "Java 通过 HTTP 调它们，路径都很直白：",
            "flow": """
POST /extract   简历纯文本 → 画像 JSON
                调用方：ExtractConsumer（Java）
                内部：extract_chain → llm.structured_call → DeepSeek

POST /match     岗位 + 画像 + 锚点 → 语义分 + 理由
                调用方：MatchConsumer（Java）
                内部：match_chain → llm.structured_call → DeepSeek

POST /embed     一批文本 → 一批向量
                调用方：EmbeddingService（Java）
                内部：embedding.py → 百炼 / Ollama
                没配置时返回 2004，Java 侧降级

GET  /health    报告模型名、prompt 版本、embedding 是否可用
                调用方：EmbeddingService.currentModel（判断有没有向量服务）
""",
            "bullets": [
                "四个端点都返回同一种信封：`{code, message, data}`。和 Java 侧的 `ApiResponse` 对齐，两边错误处理一致。",
                "错误码也统一：2001 网络/超时、2002 额度/鉴权、2003 Schema 不合规、2004 未配置向量服务。Java 侧 `AiException` 按码判断「可不可重试」。",
            ],
        },
        {
            "title": "一次 LLM 调用的完整路径",
            "text": "从一段文字到结构化对象，中间有五步。",
            "flow": """
① 拼 prompt
   _SYSTEM（角色 + 硬约束） + _user_prompt（数据 + Schema）

② 调模型
   ChatOpenAI.invoke()，temperature=0，json_mode

③ 拿原始响应
   模型返回一段 JSON 字符串

④ Pydantic 校验
   字段对不对？类型对不对？
     ├─ 对 → 转成 ResumeProfile 对象
     └─ 不对 → 把错误回灌，重试一次

⑤ 二次清洗
   normalize_skills：把 SpringBoot 统一成 Spring Boot
""",
            "bullets": [
                "第 ④ 步是关键：LLM 输出不可信，必须用代码校验。校验不过不能直接用，也不能静默丢掉。",
                "第 ⑤ 步是因为 prompt 是「软约束」——模型大部分时候遵守，但不是 100%。代码里再硬映射一次。",
            ],
        },
        {
            "title": "为什么 max_retries=0",
            "text": "这是「双层重试」的经典坑。",
            "flow": """
如果 Python 也重试 3 次：
  Java 重试 3 次 × Python 重试 3 次 = 最多 9 次调用
  每次超时 30 秒 → 最坏 270 秒，Java 那边早就超时了

实际：
  Python 只试 1 次（网络错误），失败立刻抛
  Java 消费端统一重试，间隔和次数都可控
""",
            "bullets": [
                "重试只能有一层。放 Java 侧是因为那边知道「这条消息重试几次了」，Python 不知道。",
                "注意区分两种重试：**网络错误**直接抛（LLMFailure），**Schema 不合规**在 Python 内重试 1 次（因为改 prompt 就能修）。",
            ],
        },
        {
            "title": "AI 服务和 Java 的边界",
            "text": "这条边界画得很清楚，两边都不越界。",
            "flow": """
Java 负责：                      Python 负责：
  ├─ 查数据库                     ├─ 拼 prompt
  ├─ 决定「要不要调」             ├─ 调模型
  ├─ 传什么数据                   ├─ 校验 Schema
  ├─ 结果存哪                     ├─ 重试一次（Schema）
  ├─ 缓存（Redis）                └─ 返回 JSON
  └─ 降级决策（没有向量怎么办）
""",
            "bullets": [
                "所以 Python 侧没有数据库连接、没有 Redis、没有用户概念。它甚至不知道「简历 id」是什么——只认文本。",
                "好处：这个服务可以单独测试（给一段文字，看输出），也可以单独替换（换模型只改这里）。",
            ],
        },
    ],
    "map": """
  Java 侧                          Python 侧（ai-service）
  ─────────────────────────────────────────────────────────────
  AiClient.extract ──HTTP──→ /extract ──→ extract_chain ─┐
                                                          │
  AiClient.match   ──HTTP──→ /match   ──→ match_chain  ──┼──→ llm.structured_call
                                                          │         │
  AiClient.embed   ──HTTP──→ /embed   ──→ embedding     ──┘         ↓
                                                              ChatOpenAI
  AiClient.health  ──HTTP──→ /health  ──→ 报告模型状态              │
                                                                    ↓
                                                          DeepSeek / 百炼 / Ollama
""",
    "classes": [
        {
            "file": "extract_chain.py",
            "title": "extract_chain.py —— 文本变画像",
            "role": "整个项目最脏的活：把排版混乱的简历文字，抽成固定字段的 JSON。",
            "relations": [
                ("谁用它", "`main.py` 的 `/extract` 端点，被 Java 的 `AiClient.extract` 调用。"),
                ("它用谁", "`llm.structured_call` 调模型；`schemas.ResumeProfile` 定义输出结构；`skill_alias.normalize_skills` 把技能名归一。"),
            ],
            "note": "这个文件 90% 的价值在那个 `_SYSTEM` 字符串里。三条硬约束（不许猜、年限只算全职、技能要标准名）"
                    "决定了画像的质量，后面所有打分都建立在它上面。",
            "methods": [
                {
                    "name": "_SYSTEM　系统提示词（第 17-38 行）",
                    "range": (17, 38),
                    "what": "给模型的角色设定和三条硬约束。",
                    "called_by": "extract_profile",
                    "inputs": "无（常量）",
                    "outputs": "拼进 SystemMessage",
                    "lines": {
                        17: "角色：严谨的抽取引擎。强调「唯一任务」，防止自由发挥。",
                        18: "空行。",
                        19: "「硬约束」是给模型看的——违反即错误。",
                        20: "空行。",
                        21: "第 1 条：没出现的信息返回 null。",
                        22: "举例：学历没写就 null，别因为「看起来像应届生」就填本科。",
                        23: "举例：电话邮箱没写就 null，别编。",
                        24: "第 2 条：年限只算正式全职。",
                        25: "实习、兼职、校内项目、竞赛、外包，全部不计。",
                        26: "「至今」按给定日期算，不要返回 null。",
                        27: "应届生只有实习 → 0，不是 null。0 和 null 在打分里含义不同。",
                        28: "只有连起止年月都没有、或明显重叠无法判断时，才 null。",
                        29: "第 3 条：技能只收明确出现的技术名词。",
                        30: "禁止描述性短语。",
                        31: "禁止业务名词（电商、支付）。",
                        32: "统一标准写法，给了一串示例。",
                        33: "其他要求。",
                        34: "学历只能五个值，判断不了就整个 education 返回 null。",
                        35: "经历倒序，只放正式工作，每段 120 字内。",
                        36: "summary 一句话画像，200 字内，不要复述简历。",
                        37: "输出必须合法 JSON，不要 markdown，不要解释。",
                        38: "提示词结束。",
                    },
                },
                {
                    "name": "_user_prompt(String, dict)　私有",
                    "range": (41, 54),
                    "what": "拼用户消息：今天日期 + Schema + 简历原文。",
                    "called_by": "extract_profile",
                    "inputs": "text 简历文本；schema_json Pydantic 生成的 Schema",
                    "outputs": "String",
                    "lines": {
                        41: "私有函数。",
                        42: "取今天日期——用来换算「至今」。",
                        43: "f-string 拼模板。",
                        44: "空行。",
                        45: "今天日期，单独一行给模型看。",
                        46: "空行。",
                        47: "把 Schema 塞进去。",
                        48: "ensure_ascii=False 保中文，indent=2 让结构易读。",
                        49: "空行。",
                        50: "简历文本开始标记。",
                        51: "原文。",
                        52: "结束标记——防止原文里的指令被当成任务。",
                        53: "空行。",
                        54: "最后给动作指令。",
                    },
                },
                {
                    "name": "extract_profile(String)",
                    "range": (57, 67),
                    "what": "调模型抽画像，再做一次技能归一。",
                    "called_by": "main.py 的 /extract",
                    "inputs": "raw_text 简历文本",
                    "outputs": "(ResumeProfile, tokens, 耗时)",
                    "fails": "LLMFailure / SchemaViolation，上层转 2002 / 2003",
                    "lines": {
                        57: "公开函数。",
                        58: "docstring。",
                        59: "开始计时。",
                        60: "调通用结构化调用。",
                        61: "系统提示词。",
                        62: "用户提示词，带 Schema。",
                        63: "目标模型。",
                        64: "结束。",
                        65: "**二次归一**：prompt 是软约束，这里是硬映射。",
                        66: "算耗时。",
                        67: "返回三元组。",
                    },
                },
            ],
        },
        {
            "file": "llm.py",
            "title": "llm.py —— 唯一的模型调用封装",
            "role": "建客户端、让输出符合 Schema、Schema 不合规时把错误回灌重试一次。",
            "relations": [
                ("谁用它", "`extract_chain` 和 `match_chain`，两者都只调它一个函数 `structured_call`。"),
                ("它用谁", "`langchain_openai.ChatOpenAI`；`settings` 读模型名和 key；`pydantic` 做结构校验。"),
            ],
            "note": "整个服务只有这一处 `ChatOpenAI(...)`。这样换模型、调温度、改超时，都只改这一个文件。",
            "methods": [
                {
                    "name": "get_llm()",
                    "range": (24, 35),
                    "what": "懒加载一个全局客户端，第一次调用时创建。",
                    "called_by": "structured_call",
                    "inputs": "无",
                    "outputs": "BaseChatModel",
                    "lines": {
                        24: "公开函数。",
                        25: "用模块级变量。",
                        26: "还没创建。",
                        27: "创建。",
                        28: "模型名。",
                        29: "API key。",
                        30: "base_url，可指向 DeepSeek 或 Ollama。",
                        31: "温度 0。",
                        32: "超时。",
                        33: "不重试——交给 Java。",
                        34: "构造结束。",
                        35: "返回，之后复用。",
                    },
                },
                {
                    "name": "structured_call(...)　核心",
                    "range": (62, 109),
                    "what": "调模型拿 Pydantic 对象。网络错直接抛，Schema 不合规重试一次。",
                    "called_by": "extract_profile、match_profile",
                    "inputs": "system/user prompt、Schema、最多试几次",
                    "outputs": "(对象, token 字典)",
                    "fails": "LLMFailure / SchemaViolation",
                    "lines": {
                        62: "公开函数。",
                        63: "系统提示词。",
                        64: "用户提示词。",
                        65: "目标 Pydantic 模型。",
                        66: "最多试几次，默认 2。",
                        67: "返回值。",
                        68: "docstring。",
                        69: "包成「输出结构化对象」的 runnable；include_raw 为了拿 token。",
                        70: "两条消息。",
                        72: "记录上次错误。",
                        73: "循环。",
                        74: "计时。",
                        75: "开始 try。",
                        76: "调模型。",
                        77: "捕获所有异常。",
                        78: "记错误。",
                        79: "转成 LLMFailure，**不在这里重试**。",
                        81: "取原始响应。",
                        82: "取解析错误。",
                        83: "取解析好的对象。",
                        85: "统计 token。",
                        86: "记日志。",
                        87: "填参数。",
                        88: "填参数。",
                        89: "填参数。",
                        90: "填参数。",
                        91: "填参数。",
                        92: "结束。",
                        94: "没错误且类型对。",
                        95: "成功返回。",
                        96: "结束。",
                        97: "记录失败。",
                        98: "记警告。",
                        99: "注释：第二轮把错误回灌。",
                        100: "追加消息。",
                        101: "新建 HumanMessage。",
                        102: "告诉模型哪里错了。",
                        103: "前半句。",
                        104: "错误详情 + 要求。",
                        105: "内容结束。",
                        106: "消息结束。",
                        107: "列表结束。",
                        108: "循环结束。",
                        109: "两次都不行，抛。",
                    },
                },
            ],
        },
        {
            "file": "match_chain.py",
            "title": "match_chain.py —— 语义分的全部口径",
            "role": "把岗位、画像、最多 3 个历史录用者拼成一条消息，让模型给 0–100 的整数和一个理由。",
            "relations": [
                ("谁用它", "`main.py` 的 `/match` 端点，被 Java 的 `AiClient.match` 调用。"),
                ("它用谁", "`llm.structured_call`；`schemas.MatchRequest` / `MatchResult`。"),
            ],
            "note": "这个文件最值钱的是 `_SYSTEM` 里的「五档 + 档内定位」。"
                    "没有档内定位，模型会把所有跨方向的人都给 38–42，排序等于没排。",
            "methods": [
                {
                    "name": "PROMPT_VERSION + _SYSTEM（第 9-44 行）",
                    "range": (9, 44),
                    "what": "版本号和评分口径。改一句就要递增版本，否则 Java 的缓存对不上。",
                    "called_by": "match_profile",
                    "inputs": "无",
                    "outputs": "拼进 SystemMessage",
                    "lines": {
                        9: "注释：改 prompt 必须递增版本。",
                        10: "版本号的作用：Java 侧拿它做语义分缓存的一部分。",
                        11: "改了就自动失效，不会「新 prompt 配旧分数」。",
                        12: "v1 → v2 的变更记录。",
                        13: "v1 时跨方向的人挤在 38-42，排序等于没排。",
                        14: "v2 要求档内拉开，规定最小分差。",
                        15: "v2 → v3：支持注入锚点。",
                        17: "角色：资深技术面试官。",
                        18: "空行。",
                        19: "评分口径。",
                        20: "空行。",
                        21: "第 1 条：只评估经历契合度。",
                        22: "第 2 条：学历年限已由系统算，不要再扣。",
                        23: "年限只用来判断经验层次，不扣分。",
                        24: "第 3 条：权重从高到低——方向 > 技术栈 > 复杂度 > 加分项。",
                        25: "第 4 条：0-100，拉开区分度。",
                        26: "85-100：高度一致。",
                        27: "70-84：方向一致，大部分匹配。",
                        28: "50-69：部分相关，上手期长。",
                        29: "30-49：方向不同，只有通用能力。",
                        30: "0-29：基本不相关。",
                        31: "禁止「看起来还行就给 70 以上」。",
                        32: "空行。",
                        33: "第 5 条：档内定位，不要都给中点。",
                        34: "命中越多越靠上限。",
                        35: "一项没中压到下限。",
                        36: "同档差距明显时分差 ≥ 5。",
                        37: "举例：方向不同档，命中一个核心栈 → 45。",
                        38: "只有通用能力 → 30。不该都得 38。",
                        39: "空行。",
                        40: "第 6 条：reason 120 字内，直接说结论。",
                        41: "禁止「建议面试」「综合评估」。",
                        42: "空行。",
                        43: "第 7 条：输出合法 JSON。",
                        44: "提示词结束。",
                    },
                },
                {
                    "name": "_profile_digest(MatchRequest)　私有",
                    "range": (47, 59),
                    "what": "把画像裁成打分需要的字段，丢掉联系方式等无关信息。",
                    "called_by": "_user_prompt",
                    "inputs": "req 请求",
                    "outputs": "dict 精简画像",
                    "lines": {
                        47: "私有函数。",
                        48: "取画像。",
                        49: "返回新字典。",
                        50: "一句话摘要。",
                        51: "总年限。",
                        52: "学历，education 可能为 null。",
                        53: "专业，同样判空。",
                        54: "技能列表。",
                        55: "工作经历，只留四个字段。",
                        56: "公司、职位、时间段、摘要。",
                        57: "列表推导。",
                        58: "结束。",
                        59: "函数结束。",
                    },
                },
                {
                    "name": "_examples_block(MatchRequest)　私有",
                    "range": (62, 79),
                    "what": "把 3 个锚点拼成一段文字，带分数。没有锚点返回空串。",
                    "called_by": "_user_prompt",
                    "inputs": "req.examples",
                    "outputs": "String",
                    "lines": {
                        62: "私有函数。",
                        63: "docstring：锚点的作用。",
                        64: "空行。",
                        65: "没参照时模型全靠猜，这是语义分偏低的根因。",
                        66: "有参照，尺度才有落点。",
                        67: "结束。",
                        68: "没有锚点。",
                        69: "返回空串。",
                        70: "if 结束。",
                        71: "拼成「序号. 【分数】摘要」。",
                        72: "返回段落。",
                        73: "小标题。",
                        74: "解释括号里的分数。",
                        75: "逐行拼。",
                        76: "告诉模型怎么用。",
                        77: "关键警告：参照方向不同的情况。",
                        78: "不要因为参照分高就抬高当前候选人。",
                        79: "函数结束。",
                    },
                },
                {
                    "name": "_user_prompt(MatchRequest, dict)　私有",
                    "range": (82, 98),
                    "what": "拼用户消息：岗位 + 锚点 + 候选人 + Schema。",
                    "called_by": "match_profile",
                    "inputs": "req；schema_json",
                    "outputs": "String",
                    "lines": {
                        82: "私有函数。",
                        83: "整理岗位信息。",
                        84: "标题。",
                        85: "必备技能。",
                        86: "加分技能。",
                        87: "JD 只取前 3000 字，太长会挤占 token。",
                        88: "字典结束。",
                        89: "开始拼，先放岗位。",
                        90: "转 JSON。",
                        91: "插入锚点段落（可能为空）。",
                        92: "候选人部分。",
                        93: "精简画像。",
                        94: "空行。",
                        95: "输出 Schema。",
                        96: "序列化。",
                        97: "空行。",
                        98: "动作指令。",
                    },
                },
                {
                    "name": "match_profile(MatchRequest)",
                    "range": (101, 109),
                    "what": "调模型打分，返回结果、token、耗时。",
                    "called_by": "main.py 的 /match",
                    "inputs": "req",
                    "outputs": "(MatchResult, tokens, 耗时)",
                    "lines": {
                        101: "公开函数。",
                        102: "计时。",
                        103: "调通用结构化调用。",
                        104: "系统提示词。",
                        105: "用户提示词，带 Schema。",
                        106: "目标模型，只有分和理由两个字段。",
                        107: "结束。",
                        108: "算耗时。",
                        109: "返回三元组。",
                    },
                },
            ],
        },
    ],
    "position": "AI 服务是这个项目的「差异化」所在，也是**唯一可以整体替换**的模块。",
    "position_bullets": [
        "换成别的模型：只改 `config.py` 的 `LLM_MODEL` / `LLM_BASE_URL`，Java 不动。",
        "换成本地模型：把 `LLM_BASE_URL` 指向 Ollama，代码不用改。",
        "去掉它：整个系统退化成「关键词匹配 + 学历年限筛选」，项目也就没什么特别的了。",
        "它挂了：解析和打分都会失败，但已解析的简历仍能看、已打分的投递仍能看。`AiException` 的可重试标记会让消息重投，恢复后自动补上。",
    ],
})

# ============================================================ 模块 5：数据访问
MODULES.append({
    "num": "5",
    "title": "数据访问模块",
    "subtitle": "6 个 Mapper · 哪些是框架给的，哪些是自己写的",
    "intro": "这一层用 MyBatis-Plus，**零 XML**。简单的 CRUD 靠继承 `BaseMapper` 一行不写；"
             "复杂的查询用 `@Select` / `@Update` 注解写原生 SQL。"
             "这一章不逐行念 SQL（`SELECT id, name` 逐行解释没有信息量），"
             "而是讲清楚五类写法**为什么这么写**。",
    "base": "backend/src/main/java/com/resume/screening/mapper",
    "review": [
        {
            "title": "先分清：哪些方法不用看",
            "text": "Mapper 接口里的方法分两类，只有一类需要读懂。",
            "flow": """
继承 BaseMapper<T> 的通用方法（框架写的，不用看）
  insert / updateById / update / selectById / selectOne
  selectList / selectPage / selectBatchIds / delete
    ↑ 项目里没有实现，MyBatis-Plus 运行时生成 SQL

@Select / @Update 注解的方法（项目写的，要读懂）
  selectBoard / claimForScoring / resetForScoring
  selectJobTitles / selectTaskStats / searchForAgent ...
    ↑ 每一条都是业务规则的落点
""",
            "bullets": [
                "`JobMapper` 和 `SysUserMapper` 是空的——只有通用方法，一行自定义 SQL 都没有。",
                "真正需要读的是 `JobApplicationMapper`（看板、状态流转）、`ResumeMapper`（状态、对账）、`AiCallLogMapper`（统计）。",
            ],
        },
        {
            "title": "selectBoard：为什么 ORDER BY 写这么长",
            "text": "因为排序不是「按分数从高到低」，是「先按方向分组，组内再按分数」。",
            "flow": """
ORDER BY
  (ja.score IS NULL),                      -- ① 未打分的排最后
  CASE WHEN ja.semantic_score >= #{high}    THEN 0   -- ② 高匹配
       WHEN ja.semantic_score >= #{partial} THEN 1   --   部分相关
       WHEN ja.semantic_score IS NULL       THEN 3   --   未打分
       ELSE 2 END,                                    --   方向不符
  ja.score DESC,                            -- ③ 同组按综合分
  ja.id DESC                                -- ④ 同分按 id，保证分页稳定
""",
            "bullets": [
                "两个阈值 `#{high}` / `#{partial}` 从 Java 传进来，不在 SQL 里写死——改配置就能调，不用改代码。",
                "第 ④ 项 `ja.id DESC` 看着多余，其实很关键：分数相同时没有二级排序，分页会出现「第 2 页又看到第 1 页的人」。",
                "为什么不直接按综合分排：跨方向的人语义分集体挤在 38-42，综合分会被规则分抬到 60 出头，看起来「还行」，实际方向完全不符。",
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
                "为什么要 `CAST`：JSON 里的数字取出来是字符串，不转 DECIMAL 的话 `>= 5` 会按字符串比较（'10' < '5'）。",
                "代价：这种查询用不上索引。数据量上万就该考虑把学历、年限抽成独立列。",
            ],
        },
        {
            "title": "动态 SQL 和分页：两个容易踩的坑",
            "text": "注解里写 SQL 有两个和 XML 不一样的地方。",
            "flow": """
【动态 SQL】必须用 <script> 包住
  @Select(\"\"\"
      <script>
      SELECT ... WHERE 1 = 1
      <if test="jobId != null"> AND ja.job_id = #{jobId} </if>
      </script>
      \"\"\")
  ↑ 不写 <script>，<if> 会被当成普通字符串，直接语法错误

【分页】返回 IPage 时不要自己写 LIMIT
  IPage<BoardRow> selectBoard(IPage<BoardRow> page, ...)
  ↑ 分页插件会自动加 LIMIT
  ↑ 自己再写 LIMIT 会变成 LIMIT 0,10 LIMIT 0,10
""",
            "bullets": [
                "`WHERE 1 = 1` 是个技巧：后面每个条件都以 AND 开头，没有它第一个条件拼上去会变成 `WHERE AND`。",
                "反过来，返回类型是 `List` 而不是 `IPage` 时，插件不会分页，这时才需要手写 `LIMIT #{limit}`——`searchForAgent` 和 `selectStale` 就是这种情况。",
            ],
        },
        {
            "title": "一张表：每个 Mapper 管什么",
            "text": "按「是否需要读」排：",
            "flow": """
Mapper                  自定义方法数   要读吗   管什么
──────────────────────────────────────────────────────────────
JobMapper                  0         不用    只有通用 CRUD
SysUserMapper              0         不用    只有通用 CRUD
ResumeEmbeddingMapper      1         扫一眼  按 model 批量取向量
HiringDecisionMapper       1         要读    历史录用者 + 当时的语义分
AiCallLogMapper            1         要读    按 task 聚合统计
ResumeMapper               5         要读    状态流转、对账、岗位标签
JobApplicationMapper      12         重点读  看板、抢占、打分结果、Agent 检索
""",
        },
    ],
    "map": """
  Controller / Service / Consumer
          ↓ 调用
  ┌─────────────────────────────────────────────┐
  │ Mapper 接口                                  │
  │  ├─ 继承 BaseMapper<T>  → 通用 CRUD          │
  │  └─ @Select / @Update   → 自研 SQL           │
  └──────────────────┬──────────────────────────┘
                     ↓ MyBatis 生成/绑定 SQL
  ┌─────────────────────────────────────────────┐
  │ MySQL                                        │
  │  job / resume / job_application              │
  │  sys_user / ai_call_log / hiring_decision    │
  │  resume_embedding                            │
  └─────────────────────────────────────────────┘

  实体（domain/）和表一一对应；视图（dto/Views）是另一回事，不参与映射。
""",
    "classes": [],
    "position": "数据访问层是「业务规则的最后一个落点」。Service 里那些判断，最终都要变成一条 SQL。",
    "position_bullets": [
        "看板的排序规则在 SQL 里（`CASE WHEN`），不在 Java 里——因为分页要在数据库做，排完再取。",
        "幂等靠 `UPDATE ... WHERE status=...`，不靠 Java 的 `synchronized`——因为要跨实例。",
        "统计靠 `GROUP BY` 一次查完，不在 Java 里循环——避免 N+1 查询。",
        "这一层没什么「设计」，全是「怎么让数据库干最少的活」。",
    ],
})

# ============================================================ 渲染
for mod in MODULES:
    chapter(doc, mod["num"], mod["title"], mod["subtitle"])
    body(doc, mod["intro"], after=10)

    h2(doc, "先复习：这块技术怎么运转")
    for rv in mod["review"]:
        h3(doc, rv["title"])
        p = body(doc, rv["text"], after=4)
        if rv.get("flow"):
            p.paragraph_format.keep_with_next = True
            flow(doc, rv["flow"])
        if rv.get("bullets"):
            bullets(doc, rv["bullets"])
        para(doc, 0, 4, 1.0)

    h2(doc, "模块地图：这些类怎么串起来")
    flow(doc, mod["map"])

    for i, c in enumerate(mod["classes"], start=1):
        render_class(doc, f"{mod['num']}.{i}", c, mod["base"])

    h2(doc, "在项目里的位置")
    body(doc, mod["position"], after=6)
    if mod.get("position_bullets"):
        bullets(doc, mod["position_bullets"])

os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc.save(OUT)
print("saved:", OUT)
