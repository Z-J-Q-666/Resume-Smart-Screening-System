# -*- coding: utf-8 -*-
"""《模块实现详解》内容：第 0–3 章。"""

from gen_impl_notes import DOCS, body, bullets

# ============================================================ 00 全景
DOCS.append({
    "title": "系统全景",
    "subtitle": "一条简历从上传到进入排行榜，中间经过哪些模块",
    "what": [
        "这是一个面向 HR 的简历筛选后台，外加一个不登录就能用的官网投递页。"
        "它解决的不是「把简历存起来」，而是「一百份简历里，先看谁」。",

        "输入端有两条：HR 在后台批量导入（内推、邮件附件、招聘会收的 PDF），"
        "或者求职者在 `/apply/{jobId}` 自己上传。两条路最后汇到同一张 `resume` 表，"
        "之后共用同一条解析、打分、排序的流水线。",

        "技术上是三块：Vue 3 的前端、Spring Boot 3 的后端、FastAPI 的 AI 服务。"
        "七个容器跑起来：MySQL、Redis、RocketMQ 的 NameServer 与 Broker、AI 服务、后端、前端。",
    ],
    "parts_head": ("容器 / 组件", "职责", "谁在用"),
    "parts_widths": (4.6, 7.6, 4.2),
    "parts": [
        ("rs-web（nginx）", "托管前端静态资源；把 `/api` 反代到后端，避免跨域", "浏览器，统一入口 8088"),
        ("rs-backend（Spring Boot）", "全部业务逻辑、状态机、权限、打分规则、Agent 循环", "前端、MQ、AI 服务"),
        ("rs-ai（FastAPI）", "只做四件事：抽 PDF、打语义分、算向量、跑一轮对话", "后端（唯一调用方）"),
        ("rs-mysql（MySQL 8）", "七张业务表，唯一数据源", "后端"),
        ("rs-redis（Redis 7）", "状态缓存、分布式锁、排行榜 ZSet、限流计数、会话", "后端"),
        ("rs-mq-namesrv", "RocketMQ 的注册中心，broker 报到、客户端查路由", "broker、后端"),
        ("rs-mq-broker", "存消息、投消息；两个 topic：解析与打分", "后端的生产者与消费者"),
    ],
    "how": [
        {
            "title": "主链路：一次上传之后发生什么",
            "text": "把七个模块串起来看，就是下面这条线。左半边是同步的（用户要等），"
                    "右半边是异步的（用户只等一个「已受理」）。",
            "flow": r"""
  浏览器                 后端（同步）                       异步链路
  ──────                 ───────────                       ────────
  POST /api/resumes
        │
        ├─► 限流（Redis INCR）
        ├─► 五道校验（大小/扩展名/MIME/文件头）
        ├─► SHA-256 查重 ──命中──► 直接返回已有记录（不再解析）
        ├─► 落盘（yyyy/MM/dd/uuid.pdf）
        ├─► 事务：插 resume 表 + 登记投递回调
        │        └─ 提交成功 ──► 发 MQ「解析」消息
        └─► 返回 {resumeId, status=PENDING}
                                        │
                                        ▼
                              ExtractConsumer（消费线程）
                                        │ SETNX 锁 → 状态判断 → PARSING
                                        ├─► 读盘 + HTTP 调 AI /extract
                                        ├─► 写回 parsed_json、raw_text、姓名电话
                                        ├─► 状态 EXTRACTED，刷缓存
                                        └─► 推进等待中的投递 → 发 MQ「打分」
                                        │
                                        ▼
                              MatchConsumer（消费线程）
                                        ├─► 规则分（Java，纯函数）
                                        ├─► 语义分（LLM，可命中缓存）
                                        ├─► 综合分 = 规则×0.6 + 语义×0.4
                                        ├─► 写 job_application
                                        └─► 更新 Redis 排行榜 ZSet
""",
        },
        {
            "title": "五个层次，各自只依赖下一层",
            "text": "代码按职责分五层，依赖方向单向向下。跨层调用只有一处例外——Controller 直接用了 "
                    "Mapper（`DecisionController`），那是为了省掉一个只有一个方法的 Service。",
            "table": (
                ("层次", "包", "放什么"),
                [
                    ("接入层", "controller", "8 个 Controller，只做参数校验与视图转换"),
                    ("编排层", "service / agent / mq", "业务规则、状态流转、异步编排"),
                    ("基础设施", "ai / cache / match / security", "外部调用、缓存、打分算法、鉴权"),
                    ("数据层", "mapper / domain / dto", "SQL、表映射、出入参"),
                    ("存储", "MySQL · Redis · MQ · 磁盘 · LLM", "没有代码，只有外部系统"),
                ],
                (2.6, 6.2, 7.6),
            ),
        },
        {
            "title": "两张表的状态机，是整个系统的主轴",
            "text": "所有异步流程都在推进这两个字段。看懂状态怎么变，就看懂了系统怎么跑。"
                    "第一行是简历表 `resume.status`，第二行是投递表 `job_application.status`。",
            "table": (
                ("状态字段", "取值与含义", "谁会写它"),
                [
                    ("resume.status", "PENDING 待解析 → PARSING 解析中 → EXTRACTED 成功 / FAILED 失败",
                     "上传、ExtractConsumer、retry 接口"),
                    ("投递 status",
                     "WAITING 等简历解析 → SCORING 打分中 → SCORED 已出分 / FAILED 打分失败",
                     "投递接口、ExtractConsumer、MatchConsumer、对账任务"),
                ],
                (4.2, 8.2, 3.8),
            ),
        },
        {
            "title": "一次请求的耗时分布，决定了哪里该异步",
            "text": "下图是实测的大致量级。同步部分控制在 1 秒内，用户才不觉得卡；"
                    "两次 LLM 调用（各 5–20 秒）全部推给后台。",
            "table": (
                ("环节", "量级", "同步 / 异步"),
                [
                    ("校验 + 哈希 + 落盘（10MB 以内）", "几十毫秒", "同步"),
                    ("插库 + 发消息", "十几毫秒", "同步"),
                    ("PDF 抽文本（pdfplumber）", "0.3–3 秒", "异步"),
                    ("LLM 抽画像", "5–20 秒", "异步"),
                    ("LLM 打语义分", "5–15 秒", "异步"),
                ],
                (7.0, 4.0, 4.0),
            ),
        },
    ],
    "why": [
        {
            "title": "为什么拆成 Java + Python 两个服务，而不是一个",
            "text": "不是「微服务更高级」，是因为两边的依赖和变更节奏完全不同。"
                    "Java 侧要连 MySQL、Redis、RocketMQ，依赖重、启动慢；Python 侧只有 LLM SDK 和 pdfplumber，"
                    "改一句 prompt 就要重启。混在一起的话，调 prompt 要连带重启整个业务服务，"
                    "而且 Python 的 GIL 会让「解析 10 份简历」的并发变得很难看。",
        },
        {
            "title": "为什么用 MQ，而不是 @Async 或线程池",
            "text": "三个理由，按重要性排：一是**进程重启不丢任务**，线程池里的任务会随进程一起消失；"
                    "二是**能重试**，失败的消息可以由 broker 重投，线程池失败了就没了；"
                    "三是**能对账**，消息在 broker 里是可查的，丢了能补。代价是多一个中间件、多一层排查成本，"
                    "以及必须自己处理幂等。",
        },
        {
            "title": "为什么 Redis 里没有「唯一数据」",
            "text": "每个写 Redis 的地方都包着 try/catch，失败只记 warn。因为 Redis 里存的全部是 MySQL 的副本"
                    "或临时状态：状态缓存丢了查库、排行榜丢了重建、会话丢了最多忘上文。"
                    "这条原则一旦破，比如把「解析状态」只存 Redis，一重启所有简历就永远卡在解析中。",
        },
        {
            "title": "为什么前端只做薄壳",
            "text": "排序、分组、权限判断、状态机合法性全部在后端。前端只做三件事：发请求、渲染、"
                    "按状态显示不同文案。这样换前端（或加小程序）不用重写业务规则，"
                    "也避免「前端以为能投、后端说岗位已关闭」这类不一致。",
        },
    ],
    "issues": [
        {
            "title": "单机部署，文件存在本地磁盘",
            "text": "现象：`storage.save` 写的是容器内目录，挂了一个命名卷。后果：后端一旦扩到两个实例，"
                    "A 实例上传的文件 B 实例读不到，解析直接失败。现在能跑是因为只有一个实例。"
                    "解法：换对象存储（MinIO/OSS），把 `StorageService` 抽成接口——它的方法只有四个，改造成本很低，"
                    "这也是当初没抽接口留下的债。",
        },
        {
            "title": "只有一个角色，没有权限分级",
            "text": "现象：`sys_user` 没有 role 字段，任何登录用户都能改岗位、看全部候选人、标录用。"
                    "后果：多 HR 协作时无法限制「只能看自己负责的岗位」。解法：加 role + 岗位归属表，"
                    "在 Service 层做数据范围过滤，而不是在 Controller 上加注解——按岗位过滤必须知道岗位 id。",
        },
        {
            "title": "可观测性只有日志和一张流水表",
            "text": "现象：`ai_call_log` 记了每次 LLM 调用的 token、耗时、成功与否，`/api/stats/ai` 能汇总；"
                    "但没有 metrics、没有 trace id、没有告警。后果：出问题只能翻日志，且跨服务（Java→Python）"
                    "无法按一个 id 串起来——消息体里的 `messageId` 目前没人消费。解法：接 Micrometer + OTel，"
                    "把 messageId 打进 MDC。",
        },
        {
            "title": "没有备份与数据保留策略",
            "text": "现象：MySQL 数据在命名卷里，没有定时备份；`raw_text` 全文长期保留，简历 PDF 也永不清理。"
                    "后果：磁盘会一直涨，误删无法恢复。解法：mysqldump 定时任务 + 冷存储；"
                    "给 `resume` 加归档标记，超过 N 个月的原始文件转低频存储。",
        },
    ],
})


# ============================================================ 01 简历接入
DOCS.append({
    "title": "简历接入模块",
    "subtitle": "把一个上传的文件，变成库里的一条 PENDING 记录 + 队列里的一条消息",
    "what": [
        "这个模块负责「收进来」：接收文件、判断它是不是一份能处理的 PDF、算出它的内容指纹、"
        "存到磁盘、写一条数据库记录、再通知后台去解析。",

        "它对外的承诺只有一句：**调用返回时，文件已经在磁盘上、记录已经在库里、解析任务已经安排好了**。"
        "至于解析成什么样，不归它管。",

        "边界很清楚：不碰岗位、不碰投递、不调 LLM。所以它既能被 HR 后台调用，也能被官网投递调用——"
        "后者只是在这之上多包一层投递逻辑（见第 5 章）。",
    ],
    "parts": [
        ("ResumeController", "三个入口：单文件上传、批量上传、重试解析", "前端"),
        ("ResumeService", "编排：校验 → 去重 → 落盘 → 插库 → 发消息；同时管状态查询与列表", "Controller、PublicApplyService"),
        ("StorageService", "唯一的磁盘读写口：按日期分目录、UUID 命名、越界校验", "ResumeService、ExtractConsumer"),
        ("UploadRateLimiter", "按用户名做分钟级计数，防连点与脚本刷", "ResumeService.upload"),
        ("ResumeStatusCache", "把状态写进 Redis，承接前端的高频轮询", "ResumeService、两个 Consumer"),
        ("MqProducer", "事务提交后投递解析消息", "ResumeService"),
    ],
    "how": [
        {
            "title": "第一步：限流，在解析文件之前",
            "text": "`upload` 的第一行不是校验文件，是查限流。因为限流的目的是「阻止这次请求消耗资源」，"
                    "放在读 10MB 字节之后就晚了。键是 `ratelimit:upload:{username}`，"
                    "用户名从 token 里取，不读请求头（见第 8 章）。",
            "code": r"""
// ResumeService.upload
rateLimiter.check(userId);          // 超了抛 1006，前端提示「操作太频繁」
Views.UploadResult r = upload0(file);
""",
        },
        {
            "title": "第二步：五道校验，一道都不能省",
            "text": "这五道不是重复劳动，每一道挡的是不同层面的伪造。前两道挡「明显不对」，"
                    "后三道挡「故意伪装」。",
            "table": (
                ("检查", "挡什么", "为什么不能靠前一道"),
                [
                    ("isEmpty / size ≤ 10MB", "空文件、超大文件", "10MB 是 `getBytes()` 的安全上限，超了会撑爆堆"),
                    ("扩展名必须是 .pdf", "手滑传错文件", "只看名字，1 毫秒，能挡掉 90% 的误操作"),
                    ("Content-Type 必须含 pdf", "普通表单误传", "客户端可伪造，但伪造的人通常不会只伪造这一层"),
                    ("文件头必须是 %PDF", "改名伪装（virus.exe → 简历.pdf）", "扩展名和 MIME 都能改，字节头改不了"),
                    ("解析后的文本长度 ≥ 60 字", "扫描件、图片型 PDF", "字节是合法 PDF，但没有文本层，喂给模型也是空转"),
                ],
                (5.2, 6.0, 5.2),
            ),
        },
        {
            "title": "第三步：算内容指纹，先查一次库",
            "text": "`sha256(file.getBytes())` 得到 64 位十六进制，拿它查 `resume.file_hash`。"
                    "查到就直接返回，后面的落盘、插库、发消息全部跳过。",
            "code": r"""
byte[] bytes = file.getBytes();
String hash  = sha256(bytes);                       // 内容指纹，不是文件名

Resume existing = resumeMapper.selectOne(
        new LambdaQueryWrapper<Resume>().eq(Resume::getFileHash, hash));
if (existing != null) {
    return new Stored(existing, true);              // 命中：短路，不再解析
}
""",
        },
        {
            "title": "第四步：落盘，路径由服务端决定",
            "text": "`StorageService.save` 生成 `yyyy/MM/dd/{uuid}.{ext}`，按日期分目录是为了避免几十万个文件"
                    "堆在一个目录里（很多文件系统在单目录几万文件时性能会掉）。扩展名取白名单里的 `.pdf`，"
                    "不直接用用户传的后缀。",
            "code": r"""
String relative = sub + "/" + UUID.randomUUID().toString().replace("-", "") + ext;
// 例：2026/12/05/9f3a1c7b2e4d4a8fb1c0d5e6f7a8b9c0.pdf
""",
        },
        {
            "title": "第五步：一个短事务，只包住数据库和「发消息的登记」",
            "text": "文件已经在磁盘上了，这一步只剩两个动作：插库、登记「提交成功后发 MQ」。"
                    "事务边界必须小——读文件、算哈希、写磁盘都不能进来，否则数据库连接会被白占几十毫秒。",
            "code": r"""
txTemplate.executeWithoutResult(status -> {
    resumeMapper.insert(resume);                    // 自增 id 回填到 resume
    producer.sendAfterCommit(props.getMq().getExtractTopic(),
            String.valueOf(resume.getId()),
            new ExtractMessage(UUID.randomUUID().toString(), resume.getId(),
                    relativePath, 1, System.currentTimeMillis()));
});
""",
        },
        {
            "title": "第六步：刷新状态缓存，为接下来的轮询做准备",
            "text": "返回给前端的是 `PENDING`，前端会立刻开始轮询 `/api/resumes/{id}/status`。"
                    "如果这条缓存不写，第一批轮询会全部落到 MySQL 上。所以这里顺手写 `resume:status:{id}`，"
                    "TTL 24 小时。",
        },
        {
            "title": "批量上传：一个循环，每条独立成败",
            "text": "`batchUpload` 对每个文件单独 try/catch，成功记一条 `BatchItem`，失败也记一条（带错误信息）。"
                    "所以返回列表的长度一定等于文件数量，前端能逐行显示「第 3 个格式不对」。",
            "code": r"""
List<Views.BatchItem> results = new ArrayList<>(files.size());
for (MultipartFile file : files) {
    String name = file.getOriginalFilename();
    try {
        Stored s = storeAndEnqueue(file);
        results.add(new Views.BatchItem(name, s.resume().getId(), s.resume().getStatus(),
                s.duplicated(), null));
    } catch (BizException e) {
        results.add(new Views.BatchItem(name, null, null, false, e.getMessage()));
    }
}
""",
        },
    ],
    "why": [
        {
            "title": "为什么用内容哈希，不用文件名",
            "text": "一万份简历可能都叫「个人简历.pdf」；同一个人也可能把同一份文件下载两次变成「简历(1).pdf」。"
                    "文件名是用户随手起的，内容才是身份。代价是：同一份简历被 WPS 重新导出、加了个水印，"
                    "字节变了就判成两份——这是「文件级去重」而不是「人级去重」，取舍是宁可多存一条，"
                    "不把两个人的简历合并错。",
        },
        {
            "title": "为什么还要数据库唯一索引，应用层查过不就够了",
            "text": "「先查再插」有竞态：两个请求同时到达，都查不到，都去插入。唯一索引 `uk_file_hash` 是唯一能"
                    "在数据库内部原子拦住第二个的东西。代码里 catch `DuplicateKeyException` 再回查一次，"
                    "把并发伪装成普通的重复上传。应用层查是为了快（99% 的情况不用走异常），索引是为了对。",
        },
        {
            "title": "为什么文件名要单独洗一遍（safeName）",
            "text": "用户传的名字只用于「展示」，不用于存储。但展示也要防守：某些客户端会传完整路径 "
                    "`C:\\Users\\张三\\Desktop\\简历.pdf`，不清洗的话列表里会出现一串本机目录；"
                    "名字超过 255 字符会直接撞 `VARCHAR(255)` 报错，整个上传失败。`safeName` 做三件事："
                    "空值兜底、去掉路径、截到 255。",
        },
        {
            "title": "为什么返回一个 record，而不是 boolean 或抛异常",
            "text": "调用方需要两件信息：哪条记录（要拿 id 去建投递）、是不是重复（要决定提示语）。"
                    "Java 只能返回一个值，所以打包成 `Stored(resume, duplicated)`。"
                    "如果改成「重复就抛异常」，调用方会被迫用 try/catch 写正常流程，catch 里还得再查一次库拿 id——"
                    "把正常业务当成了错误。",
        },
        {
            "title": "为什么事务里要「登记」而不是直接发消息",
            "text": "如果先发消息再提交，消费者可能查到一条还不存在的记录（事务未提交，别的连接看不见）；"
                    "如果提交后直接发、发送失败，记录就永远停在 PENDING 没人解析。`sendAfterCommit` 把"
                    "「发消息」挂到事务提交成功的回调上：提交成功才发，回滚就不发，两边状态永远一致。",
        },
    ],
    "issues": [
        {
            "title": "并发上传同一份文件时，会浪费一次落盘",
            "text": "现象：两个请求同时上传同一份 PDF，都查不到哈希，都会执行 `storage.save`，"
                    "第二个的文件成了孤儿（磁盘上有、库里没有）。原因：去重检查在落盘之前，而唯一索引在插库时。"
                    "代价：少量磁盘垃圾，不影响正确性。解法：把落盘挪到插入成功之后，"
                    "或者起一个清理任务扫「磁盘有、库里无」的文件。",
        },
        {
            "title": "10MB 文件全量进内存",
            "text": "现象：`file.getBytes()` 一次性读进堆，同时内存里还有一份用于算哈希的副本。"
                    "并发 20 个上传就是 200MB+ 的瞬时占用。原因：哈希需要完整字节，落盘也需要。"
                    "解法：改用流式——先写临时文件同时用 `DigestInputStream` 算哈希，校验通过再改名；"
                    "或者把上限降到 5MB（简历很少超过 2MB）。",
        },
        {
            "title": "扫描件只能判失败，没有补救路径",
            "text": "现象：图片型 PDF 没有文本层，直接判 `FAILED`，提示「请上传文本型 PDF」。"
                    "但现实中大量简历是拍照或扫描的。原因：没接 OCR。解法：加一层 OCR 兜底"
                    "（PaddleOCR / 云 OCR），只在 `NoTextLayerError` 时触发——成本可控，覆盖率提升明显。",
        },
        {
            "title": "重试解析不区分失败原因",
            "text": "现象：`retry` 只拒绝已 `EXTRACTED` 的简历，`FAILED` 的原因无论是「没文本层」"
                    "还是「LLM 超时」都能重试。前者重试一百次也一样失败，白烧钱。"
                    "解法：把失败原因分类落库（`error_code` 已有），只允许可重试的错误码走 retry。",
        },
        {
            "title": "状态缓存 24 小时，但解析可能永远不结束",
            "text": "现象：如果对账任务也没能把消息补出去，简历会一直 PENDING，缓存 24 小时后过期，"
                    "之后每次轮询都查库。这不影响正确性，但会让「卡住的简历」在缓存层看不出来。"
                    "解法：加一个「PENDING 超过 10 分钟」的告警指标，而不是靠人发现。",
        },
    ],
})


# ============================================================ 02 异步解析
DOCS.append({
    "title": "异步解析模块",
    "subtitle": "把「读 PDF + 调 LLM」从请求里摘出去，交给消息队列和消费线程",
    "what": [
        "这个模块负责把一份 PENDING 的简历变成 EXTRACTED：读磁盘上的 PDF、调 AI 服务抽成结构化画像、"
        "写回数据库、刷新缓存，最后把等着这份简历的投递推进到打分队列。",

        "它跑在三个地方：发送端（`MqProducer`，在业务线程里）、消费端（`ExtractConsumer`，在 MQ 消费线程里）、"
        "兜底端（`ReconcileJob`，在定时任务线程里）。三处共同保证一件事——**每份简历最终都会被解析一次，且只有一次**。",

        "边界：它不认识岗位、不算分、不管录用。它只回答「这份 PDF 里写了什么」。",
    ],
    "parts": [
        ("MqProducer", "唯一出口：发消息、事务提交后发、失败不阻塞业务", "ResumeService、ApplicationService、两个 Consumer、ReconcileJob"),
        ("ExtractMessage", "消息体：messageId、resumeId、filePath、attempt、timestamp", "序列化进消息"),
        ("ExtractConsumer", "解析主流程：幂等锁 → 状态判断 → 调 AI → 写回 → 推进等待投递", "MQ 消费线程（2 条）"),
        ("ReconcileJob", "每 60 秒扫一次「卡住的」记录并补投消息", "Spring 调度线程"),
        ("AiClient.extract", "HTTP multipart 调 Python `/extract`", "ExtractConsumer"),
        ("ai-service /extract", "pdfplumber 抽文本 → LLM 抽画像 → 返回 JSON", "AiClient"),
    ],
    "how": [
        {
            "title": "发送端：两个硬约定",
            "text": "`MqProducer` 只有 100 行，但两条约定决定了整条链路的可靠性。",
            "bullets": [
                "**只在事务提交后投递**——`sendAfterCommit` 把 Runnable 注册到 Spring 的事务同步器上，"
                "`afterCommit()` 才真正 send。没有活动事务时立即发送。",
                "**投递失败不抛给业务**——`sendAfterCommit` 内部 catch 掉异常只记 ERROR。"
                "上传接口不能因为 MQ 抖动而失败，代价是消息可能丢，由对账任务补。",
            ],
            "code": r"""
public void sendAfterCommit(String topic, String key, Object payload) {
    Runnable task = () -> {
        try { send(topic, key, payload); }
        catch (Exception e) { log.error("事务提交后投递失败，等待对账任务重投 ..."); }
    };
    if (TransactionSynchronizationManager.isSynchronizationActive()) {
        TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
            @Override public void afterCommit() { task.run(); }
        });
    } else { task.run(); }
}
""",
        },
        {
            "title": "消息体：五个字段，但只有两个真被用",
            "text": "`ExtractMessage(messageId, resumeId, filePath, attempt, timestamp)`。"
                    "实际消费时只读 `resumeId`（`filePath` 会重新从库里取，防止消息里的路径过期）。"
                    "`messageId` 是契约预留，幂等用的是 `resumeId`——因为业务语义是「一份简历只解析一次」，"
                    "不是「一条消息只处理一次」。",
        },
        {
            "title": "消费端：九步，每一步都在挡一种失败",
            "text": "`handle()` 是整条链路最密的 80 行。按顺序：",
            "table": (
                ("步骤", "动作", "不做会怎样"),
                [
                    ("1", "反序列化消息体，缺 resumeId 直接丢弃", "一条坏消息会让消费线程反复重试到死信"),
                    ("2", "`SETNX` 抢锁 `resume:lock:{id}`，120 秒过期", "两条重复消息被两个线程同时处理，调两次 LLM"),
                    ("3", "查简历，不存在则丢弃", "消息指向已删除的记录，白跑"),
                    ("4", "状态已是 EXTRACTED 则跳过", "重投的消息把已完成的简历重新解析一遍"),
                    ("5", "状态置 PARSING，刷缓存", "前端看不到进度，一直显示「待解析」"),
                    ("6", "读磁盘 + 调 `/extract`", "—"),
                    ("7", "写回 parsed_json、raw_text、姓名/电话/邮箱", "打分没有输入"),
                    ("8", "状态置 EXTRACTED，刷状态缓存与画像缓存", "前端轮询看不到「完成」，等于卡住"),
                    ("9", "把 WAITING 的投递推进到打分队列", "官网投递的简历解析完了却永远不打分"),
                ],
                (1.6, 9.4, 5.0),
            ),
            "code": r"""
String token = lock.tryLock(lockKey, Duration.ofSeconds(120));
if (token == null) {
    return ConsumeConcurrentlyStatus.CONSUME_SUCCESS;   // 别人在干，这条消息算处理完
}
try {
    Resume resume = resumeMapper.selectById(resumeId);
    if (ResumeStatus.EXTRACTED.name().equals(resume.getStatus())) { ... return SUCCESS; }
    resumeMapper.updateStatus(resumeId, ResumeStatus.PARSING.name(), null);
    ...
} finally { lock.unlock(lockKey, token); }
""",
        },
        {
            "title": "重试：有界，且分「值不值得重试」",
            "text": "`attempt = msg.getReconsumeTimes() + 1`，配置 `max-reconsume-times: 3`，"
                    "所以同一份简历最多尝试 4 次（首次 + 3 次重投）。两条分支的判定逻辑不同：",
            "table": (
                ("错误类型", "例子", "处理"),
                [
                    ("不可重试（`isRetryable=false`）", "2001 无文本层、2003 Schema 不合规、1001 参数错",
                     "立刻判 FAILED，不浪费重试次数"),
                    ("可重试但未到上限", "2002 LLM 超时、网络错误、Python 502",
                     "返回 RECONSUME_LATER，交给 broker 延迟重投"),
                    ("可重试且已到上限", "同上，第 4 次仍失败", "判 FAILED，把错误写进 error_msg"),
                    ("未知异常", "数据库连接断、空指针", "按可重试处理，到上限后判 FAILED"),
                ],
                (5.6, 7.4, 5.0),
            ),
            "text2": "",
        },
        {
            "title": "解析成功后的「接力」",
            "text": "官网投递的场景：简历还没解析完，求职者就已经提交了投递，那条投递只能先落 `WAITING`。"
                    "解析成功这一刻，消费线程顺手把它们的打分任务发出去。",
            "code": r"""
List<JobApplication> waiting = applicationMapper.selectWaitingByResumeId(resumeId);
for (JobApplication app : waiting) {
    if (applicationMapper.claimForScoring(app.getId()) != 1) continue;  // 原子抢占
    try {
        producer.send(matchTopic, String.valueOf(app.getId()), new MatchMessage(...));
    } catch (Exception e) {
        applicationMapper.updateStatus(app.getId(), WAITING.name(), null);  // 发不出去就退回
    }
}
""",
        },
        {
            "title": "兜底：对账任务每 60 秒扫三条线",
            "text": "`ReconcileJob` 并不「聪明」，它只是把三种卡住的状态重新推一遍。"
                    "因为消费端有幂等锁和状态判断，重复投递不会造成重复解析。",
            "table": (
                ("扫描对象", "条件", "动作"),
                [
                    ("简历", "PENDING 超过 60 秒，或 PARSING 超过 300 秒", "重投解析消息"),
                    ("投递", "简历已 EXTRACTED 但投递仍 WAITING", "抢占后补投打分消息"),
                    ("投递", "SCORING 超过 300 秒", "重投打分消息"),
                ],
                (4.2, 8.4, 4.4),
            ),
        },
    ],
    "why": [
        {
            "title": "为什么不用 @Async 或线程池",
            "text": "线程池里的任务会随进程重启消失，而且失败之后没有「重投」这个概念。"
                    "MQ 的价值不在「异步」，在「任务可以被持久化、被重投、被对账」。"
                    "这也是为什么对账任务存在——它是 MQ 方案的必要组成部分，不是补丁。",
        },
        {
            "title": "为什么锁是 120 秒，LLM 超时是 90 秒",
            "text": "锁必须比单次处理的最长可能耗时长。`AiClient` 的 `read-timeout` 是 90 秒，"
                    "加上读盘、写库、刷新缓存，120 秒留了 30 秒余量。锁短了会出现「第一个人还在跑，锁过期，"
                    "第二个人进来重跑」——两份 LLM 账单。锁长了会在进程崩溃后让别人干等。",
        },
        {
            "title": "为什么拿不到锁要返回 CONSUME_SUCCESS 而不是重试",
            "text": "拿不到锁说明**别人正在处理同一份简历**，这条消息的使命已经完成——它想做的事正在被做。"
                    "如果返回 RECONSUME_LATER，broker 会过一会儿再投一次，而那时简历早就 EXTRACTED 了，"
                    "等于白白浪费一次投递。直接确认掉最干净。",
        },
        {
            "title": "为什么「无文本层」不重试",
            "text": "这份 PDF 里就是没有文字，重试一百次也不会有。重试的语义是「这次运气不好」，"
                    "而扫描件是「确定不行」。把它归到不可重试，能让用户立刻看到明确原因"
                    "（「请上传文本型 PDF」），而不是等 3 次重试、几分钟后才收到同样的结论。",
        },
        {
            "title": "为什么解析失败要连带作废等待中的投递",
            "text": "`markFailed` 里调了 `failWaitingByResumeId`。因为那些投递正在等这份简历，"
                    "简历永远不会解析成功了，它们等下去只会永远停在 WAITING。"
                    "主动判失败，前端能显示「简历解析失败，请重新上传」，比无限等待诚实。",
        },
        {
            "title": "为什么消息体里带 filePath，消费端却重新查",
            "text": "带 filePath 是为了消息自解释（排查时能直接看出指向哪个文件），"
                    "但真正读盘用的是库里的值——因为消息可能在队列里躺了几分钟，期间运维可能改过路径。"
                    "以数据库为准，消息只提供 id 和线索。",
        },
    ],
    "issues": [
        {
            "title": "两个消费线程，吞吐上限很低",
            "text": "现象：`consume-threads: 2`，单份简历解析 10–30 秒，理论上限约 4–12 份/分钟。"
                    "批量导入 200 份要等半小时以上。原因：线程数是全局配置，且 LLM 调用是阻塞的。"
                    "解法：按 CPU/IO 比例调大（LLM 是 IO 等待，可以开到 8–16），或者把「读盘 + 校验」"
                    "和「调 LLM」拆成两级队列。",
        },
        {
            "title": "锁过期与「僵尸 PARSING」",
            "text": "现象：消费线程在 `finally` 里解锁，正常路径没问题。但如果进程被 kill -9，"
                    "锁要等 120 秒自然过期，而简历状态停在 PARSING，对账任务要等 300 秒才重投。"
                    "这段时间前端一直显示「解析中」。解法：把「心跳续期」加上（watchdog），"
                    "或者缩短对账的 PARSING 阈值到 120 秒。",
        },
        {
            "title": "对账任务在消费线程之外重复发消息",
            "text": "现象：对账的 `resendResumes` 直接 `producer.send`，没有先抢占状态。"
                    "如果同一时刻消费者正在处理，会多发一条消息——靠消费端的锁兜住，不产生重复解析，"
                    "但会产生一条无用的队列消息。解法：补投前先做一次「CAS 式」状态推进，"
                    "或者接受这点浪费（一条消息的成本可以忽略）。",
        },
        {
            "title": "raw_text 全文入库，体积不可控",
            "text": "现象：`resume.raw_text` 存 PDF 抽出的全文，10 页简历约 5–15KB，几百份就是几 MB，"
                    "上千份开始拖慢 `SELECT *`。现在列表查询用了显式列，所以还没暴露。"
                    "解法：把 `raw_text` 拆到单独的 `resume_text` 表，或者只存前 N 字 + 文件路径。",
        },
        {
            "title": "推进等待投递在消费线程里同步做",
            "text": "现象：一份简历被 20 个岗位的投递等着，`promoteWaitingApplications` 会在消费线程里"
                    "串行发 20 条消息。这期间锁一直被占着，其他消息排队。解法：批量发或者丢给一个"
                    "独立线程池；不过现实中一份简历很少同时投 20 个岗位，优先级不高。",
        },
        {
            "title": "AI 服务不可用时，整批简历都会被判失败",
            "text": "现象：AI 服务挂掉时，所有解析请求都会在 4 次尝试后判 FAILED，已经不是「暂时不可用」"
                    "而是「数据被标成失败」。恢复后需要人工点重试。原因：重试预算只有 3 次、"
                    "间隔很短（RocketMQ 默认退避），扛不住几分钟的服务重启。解法：区分「服务级故障」"
                    "和「单条故障」——服务级故障时返回 RECONSUME_LATER 但不消耗重试次数，"
                    "或者直接把消费暂停（`suspend`）等健康检查恢复。",
        },
    ],
})


# ============================================================ 03 打分
DOCS.append({
    "title": "打分模块",
    "subtitle": "规则分算「硬条件够不够」，语义分算「方向对不对」，合成一个可排序的数字",
    "what": [
        "这个模块把一份简历和一个岗位放在一起，输出三个数：规则分（0–100，Java 算）、"
        "语义分（0–100，LLM 给）、综合分（加权合成）。综合分决定这个人在这条岗位的排行榜上排第几。",

        "它由两部分组成，边界按「能不能复现」划：**能复现的放 Java，不能复现的放模型**。"
        "学历、年限、技能命中都是确定性的字段比较，几微秒算完；「做过物流中台和做过电商后台，"
        "哪个更贴近这个岗位」只能靠模型读经历。",

        "它不负责排序展示（第 5 章），也不负责校准参照（第 4 章）。它只回答「这条投递值多少分」。",
    ],
    "parts": [
        ("MatchConsumer", "打分主流程：锁 → 校验 → 规则分 → 语义分 → 合成 → 落库 → 刷榜", "MQ 消费线程"),
        ("ScoreCalculator", "规则分：学历 40 + 年限 30 + 技能 30，纯函数，无副作用", "MatchConsumer、ApplicationService.detail"),
        ("SkillNormalizer", "把 `SpringBoot` / `spring boot` / `Spring Boot` 归一到同一个 key", "ScoreCalculator"),
        ("AiClient.match", "HTTP 调 Python `/match`，带 JD、技能、画像、锚点", "MatchConsumer"),
        ("ai-service /match", "拼 prompt、调 LLM、按五档口径打分、返回理由", "AiClient"),
        ("SemanticScoreCache", "语义分缓存，避免同一对（简历, 岗位）重复付费", "MatchConsumer"),
        ("BoardCache", "把综合分写进 Redis ZSet", "MatchConsumer"),
    ],
    "how": [
        {
            "title": "触发：三条路都会让一条投递进入打分",
            "text": "三条路最后都落到同一个 topic，消费端靠 `claimForScoring` 的原子抢占保证只算一次。",
            "bullets": [
                "HR 在简历库点「指派岗位」→ `ApplicationService.apply` 插记录并发消息",
                "求职者在官网投递，简历已解析完 → `PublicApplyService.apply` 立刻发消息",
                "求职者投递时简历还在解析 → 先落 WAITING，解析成功后由 `ExtractConsumer` 接力发消息",
            ],
        },
        {
            "title": "规则分：三项，每项都有「不达标怎么扣」的明确阶梯",
            "text": "规则分不用 LLM，就是一个方法、几十行 if。三项相加满分 100。",
            "table": (
                ("维度", "满分", "判分规则"),
                [
                    ("学历", "40", "达标或不限 40；差一档 15；差两档及以上 0（大专 1 → 本科 2 → 硕士 3 → 博士 4）"),
                    ("年限", "30", "要求 0 年或达标 30；差不到 2 年 15；差 2 年及以上 0；简历没写年限按 0"),
                    ("技能", "30", "命中数 ÷ 必备技能总数 × 30，四舍五入；岗位没填必备技能时给满分"),
                ],
                (2.8, 2.2, 11.6),
            ),
            "code": r"""
int edu  = educationScore(req, profile);   // 0 / 15 / 40
int exp  = expScore(req, profile);         // 0 / 15 / 30
int skill = must.isEmpty() ? 30
        : (int) Math.round(hit.size() * 30.0 / must.size());
return new Breakdown(edu, exp, skill, edu + exp + skill, hitList, missList);
""",
        },
        {
            "title": "技能比对：先归一，再做集合运算",
            "text": "简历里写「SpringBoot」，岗位要求写「Spring Boot」，字面不等但显然是同一个技能。"
                    "所以两侧都过一遍 `SkillNormalizer.normalize`，取 canonical，再比集合。"
                    "命中侧用 `Set` 去重，未命中侧不去重——这是 `normalizeSkills` 存在的意义（见第 5 章的问题清单）。",
            "code": r"""
String k = normalizer.key(normalizer.normalize(raw));
if (candidateKeys.contains(k) || hitKeys.contains(k)) {
    if (hitKeys.add(k)) hit.add(canonical);      // 同一个技能只算一次命中
} else {
    miss.add(canonical);                         // 未命中的重复项会重复计入分母
}
""",
        },
        {
            "title": "语义分：五档口径 + 三条纪律",
            "text": "prompt 里把 0–100 切成五段，每段给判断标准。模型不是「自由发挥一个分数」，"
                    "而是「先归到某档，再在档内定位」。",
            "table": (
                ("区间", "判断标准", "典型情况"),
                [
                    ("85–100", "核心方向高度一致，主力技术栈几乎全中，有同量级项目经验", "一直做同类系统"),
                    ("70–84", "方向一致，主力技术栈大部分匹配，个别环节要适应", "同领域不同业务"),
                    ("50–69", "方向部分相关，技术栈有交集但上手期较长", "后端转全栈"),
                    ("30–49", "方向不同，只有通用工程能力可迁移", "测试/运维转开发"),
                    ("0–29", "基本不相关", "销售、行政"),
                ],
                (2.6, 9.6, 4.4),
            ),
            "text2": "",
        },
        {
            "title": "语义分的三条纪律，比分数段更重要",
            "text": "光给分段，模型会偷懒——所有像样的人都打 80。所以 prompt 里另加了三条硬约束：",
            "bullets": [
                "**不许因为学历、年限扣分**——那是规则分的职责。语义分只看「方向」，否则同一件事被扣两次。",
                "**档内必须定位**——命中越多越靠上限，只有通用能力就压到下限，不许一律给档位中点。",
                "**同档两人差距明显时分差 ≥ 5**——逼模型拉开区分度，否则排行榜上一堆并列。",
            ],
        },
        {
            "title": "锚点：拿历史录用者当标尺",
            "text": "`CalibrationService.pickExamples` 挑最多 3 个同岗位的历史录用者，"
                    "把「画像摘要 + 当时分数」作为参照塞进 prompt。作用是校准模型的分数尺度——"
                    "没有参照时，模型只能凭通用直觉猜，分数会整体偏低且挤在一起。",
            "code": r"""
List<AiClient.Example> examples = calibrationService.pickExamples(jobId, resumeId, profile);
semantic = aiClient.match(job.getTitle(), job.getJdText(),
        mustSkills, plusSkills, profile, examples);
""",
        },
        {
            "title": "缓存：同一对（简历, 岗位）只付一次钱",
            "text": "key 是 `match:semantic:{resumeId}:{jobId}`，value 里带 `promptVersion`，TTL 7 天。"
                    "命中时构造一个 `tokens=0` 的假 outcome，后面的合成逻辑完全不用改。",
            "code": r"""
String promptVersion = props.getAi().getMatchPromptVersion();   // 与 Python 侧一致
Optional<CachedScore> cached = semanticCache.get(resumeId, jobId, promptVersion);
if (cached.isPresent()) {
    semantic = new MatchOutcome(cached.get().score(), cached.get().reason(), 0, 0, 0,
            "cache", promptVersion);
} else {
    ... 调 LLM ...
    semanticCache.put(resumeId, jobId, semantic.semanticScore(), semantic.reason(), promptVersion);
}
""",
        },
        {
            "title": "合成与落库：一个 BigDecimal，四舍五入两位",
            "text": "`rule × 0.6 + semantic × 0.4`，`setScale(2, HALF_UP)`。"
                    "落库时同时写 `hit_skills` / `miss_skills`（JSON 数组）和 `reason`，"
                    "这样详情页不用重算技能差距。",
        },
        {
            "title": "刷榜：写 ZSet，10 分钟过期",
            "text": "`boardCache.update(jobId, resumeId, total)` 只是 `ZADD`。排行榜丢了会从 MySQL 重建，"
                    "所以这里失败不影响正确性——只是下一次 `top` 会慢一点。",
        },
    ],
    "why": [
        {
            "title": "为什么规则分不让 LLM 算",
            "text": "三个原因。**可复现**：同一份简历今天 94 分，明天还是 94 分，HR 不会怀疑系统在乱跳。"
                    "**可解释**：详情页能直接说「学历 40、年限 30、技能 24」，每一分都有出处。"
                    "**零成本**：一次打分要跑几十次，全交给 LLM 是几十倍的账单。"
                    "LLM 只做它擅长的事——读经历、判方向。",
        },
        {
            "title": "为什么拆成两个分，而不是让模型直接给一个总分",
            "text": "拆开才能定位问题。一个人 62 分，是「学历不够」还是「方向不对」？"
                    "合成一个数就说不清了。拆开之后详情页能直接显示四行：学历、年限、技能、语义，"
                    "短板一眼可见。而且两个分的稳定性不同——规则分永远可复现，语义分有波动，"
                    "混在一起会让「分数变了」这件事无法归因。",
        },
        {
            "title": "为什么语义分要分档而不是连续值",
            "text": "跨方向的候选人，语义分会集体挤在低分段（实测 38 / 38 / 42 / 42），"
                    "这几个数字看起来有高有低，实际全是「方向不符」。分档把 38 和 42 归到同一档，"
                    "抹掉这种虚假的区分度——排序时先按档、档内再按综合分，才不会被噪声带偏。",
        },
        {
            "title": "为什么缓存 key 要带 prompt 版本",
            "text": "改了 prompt，分数口径就变了，旧缓存必须失效。把版本拼进 key（或存进 value 再比对），"
                    "改版本号等于换了一个命名空间，旧缓存自然不再命中、7 天后过期。"
                    "这也是为什么 `AiVersionCheck` 要在启动时比对 Java 与 Python 的版本号——"
                    "不一致会导致「缓存永远不命中」，表现为「明明写了缓存却不生效」，极难排查。",
        },
        {
            "title": "为什么权重是 0.6 / 0.4",
            "text": "没有理论依据，是调出来的。规则分回答「硬条件」，在招聘里通常是先筛后看，权重高一些合理；"
                    "语义分回答「方向」，重要但不宜压过硬条件，否则一个方向很对口但年限差一半的人会排到前面。"
                    "两个值放在 `application.yml` 里，改权重不用改代码——但改了要重跑评估集，"
                    "否则无法判断变好还是变坏。",
        },
    ],
    "issues": [
        {
            "title": "缓存 key 不含岗位内容，改完 JD 仍命中旧分",
            "text": "现象：key 是 `(resumeId, jobId, promptVersion)`。HR 改了 JD、加了必备技能之后，"
                    "重新打分仍会命中 7 天前的缓存，语义分还是按旧 JD 算的。原因：岗位内容没有参与 key。"
                    "代价：改岗位要求后，语义分要等缓存过期才更新，期间看板上的分数是错的。"
                    "解法：把岗位的「评分指纹」（JD + 技能 + 标题的哈希）拼进 key，或者改岗位时主动删缓存。",
        },
        {
            "title": "规则分「读时重算」与看板「快照分」不一致",
            "text": "现象：详情页每次都按当前岗位要求重算规则分，看板排序用的是库里的综合分。"
                    "岗位要求改完之后、重新打分之前，同一个人在看板排第 3，点进去按新标准算可能只该排第 10。"
                    "原因：重算只解决「展示准确」，不解决「排序准确」。解法：改岗位时批量触发重打分"
                    "（几百条，可异步），或者在看板上标注「分数基于旧要求」。",
        },
        {
            "title": "语义分不可复现，同一份简历两次打分可能不同",
            "text": "现象：`temperature=0` 也只是「mostly deterministic」，模型服务端的批处理与浮点累加"
                    "顺序会让结果有微小差异。原因：LLM 的固有性质。代价：HR 点「重新打分」后分数变了，"
                    "会怀疑系统不稳定。解法：明确产品语义——「重新打分是重算，不是复现」；"
                    "或者把「上次分数」和「本次分数」都展示出来，让人看到差异。",
        },
        {
            "title": "技能归一化只覆盖词表里的词",
            "text": "现象：`skill_alias.json` 里没有的技能，会原样保留大小写，导致「K8s」和「Kubernetes」"
                    "可能被当成两个。原因：归一化是查表 + 去括号，不是语义理解。"
                    "代价：技能命中数偏低，规则分低估。解法：定期从简历里挖高频未命中技能补充词表；"
                    "或者让 LLM 在抽取阶段就输出标准名（现在已经在做，但受 prompt 约束不严）。",
        },
        {
            "title": "规则分对「没写年限」的人过严",
            "text": "现象：`total_years` 缺失时按 0 算，年限项直接 0 分。应届生或简历格式不规范的人会被误伤。"
                    "原因：设计上「没证据 = 不达标」比「没证据 = 达标」安全。代价：漏掉一部分合格候选人。"
                    "解法：区分「应届」和「没写」——抽取阶段让模型输出 `is_fresh_graduate`，"
                    "应届生按 30 分给，而不是 0。",
        },
        {
            "title": "0.6 / 0.4 是拍的，没有用评估集验证过",
            "text": "现象：`evals/` 下有 20 条标注样本，但没有脚本自动跑「不同权重下的排序一致性」。"
                    "原因：评估集是后加的，还没接进 CI。代价：调权重靠感觉。解法：写一个离线脚本，"
                    "对每组权重算 NDCG 或 Top-3 命中率，用数据选权重——这也是最能说服面试官的一步。",
        },
    ],
})


# ============================================================ 04 校准
DOCS.append({
    "title": "校准与向量模块",
    "subtitle": "让模型知道「这个岗位的门槛大概在哪」，而不是凭通用直觉猜",
    "what": [
        "语义分有个先天问题：模型不知道你这个岗位的「80 分」是什么水平。同一份简历投一个大厂岗位"
        "和一个小公司岗位，模型可能给一样的分数——但 HR 心里的标准完全不同。",

        "这个模块提供两样东西：**参照**（这个岗位以前录过什么样的人、当时多少分）和**相似度**"
        "（在这些历史录用者里，谁跟当前候选人最像）。前者塞进 prompt 校准尺度，后者决定挑谁当参照。",

        "它同时是系统里唯一的「人工反馈入口」——录用/淘汰的结果落库后，会反过来成为下一次打分的锚点。"
        "这条闭环是整个项目里最像「产品」而不是「demo」的地方。",
    ],
    "parts": [
        ("CalibrationService", "挑最多 3 个历史录用者，压成「摘要 + 分数」的示例", "MatchConsumer、DecisionController"),
        ("EmbeddingService", "画像 → 向量：缓存优先，算不出就降级", "CalibrationService"),
        ("HiringDecisionMapper", "查同岗位的历史录用者及其分数", "CalibrationService"),
        ("DecisionController", "录用/淘汰的录入；校准预览接口", "前端"),
        ("hiring_decision 表", "一条投递一条决策，唯一键 `uk_application`", "—"),
        ("resume_embedding 表", "向量缓存：(resume_id, model) 唯一，存 sourceHash", "—"),
    ],
    "how": [
        {
            "title": "第一步：找出「参照候选人」",
            "text": "从 `hiring_decision` 里取这个岗位 `outcome=HIRED` 的记录，关联出当时的综合分。"
                    "排除当前候选人自己（他可能已经被录用了）。没有记录就返回空列表——不是错误，是冷启动。",
            "code": r"""
List<HiredCandidate> hired = decisionMapper.selectHiredWithScore(jobId);
// SQL 里已经过滤掉 selfResumeId，并按分数倒序取前 N 条
if (hired.isEmpty()) return List.of();          // 冷启动：没有参照，prompt 里跳过锚点段落
""",
        },
        {
            "title": "第二步：按「像不像」排序，取前 3",
            "text": "两条路，优先走向量。向量能捕捉「Java 后端」和「Spring Boot 工程师」是一回事，"
                    "字面比对做不到。",
            "table": (
                ("路径", "怎么算", "什么时候用"),
                [
                    ("向量相似度", "两份画像各转成向量，算余弦相似度，降序取前 3", "embedding 服务可用"),
                    ("本地相似度", "技能重合数 + 年限接近度 + 学历接近度，加权打分", "没配 embedding，或调用失败"),
                ],
                (3.4, 9.2, 4.4),
            ),
            "code": r"""
Optional<float[]> selfVec = embeddingService.getOrCreate(selfResumeId, selfProfile);
for (HiredCandidate c : others) {
    Optional<float[]> v = embeddingService.getOrCreate(c.getResumeId(), profileOf(c));
    if (selfVec.isPresent() && v.isPresent()) {
        scored.add(new Scored(c, cosine(selfVec.get(), v.get())));   // -1..1，越大越像
    }
}
scored.sort(...);  return scored.stream().limit(3)...;
""",
        },
        {
            "title": "第三步：压成 110 字的摘要",
            "text": "一个参照不能太长。`DIGEST_MAX = 110`，只保留会影响判断的字段："
                    "学历、年限、技能、最近一段经历。三个参照加起来约 330 字、500 token，"
                    "是算过预算的上限。",
        },
        {
            "title": "第四步：注入 prompt，让模型「看着标尺打分」",
            "text": "参照以「这个岗位以前录过的人，画像这样，当时 82 分」的形式出现在 prompt 里。"
                    "模型的任务从「给个分」变成「跟这些参照比，这个人在哪」。",
            "code": r"""
## 该岗位的历史录用参照（分数是当时的综合分）
[1] 本科 · 9.3 年 · Java/Spring Boot/Redis · 技术负责人@物流科技   → 88 分
[2] 硕士 · 6.1 年 · Java/MySQL/Spring Cloud · 后端开发@电商       → 82 分
[3] 本科 · 5.4 年 · Java/MyBatis · Java 开发@外包                → 76 分
""",
        },
        {
            "title": "第五步：向量缓存，按「画像内容」判断是否过期",
            "text": "`resume_embedding` 的唯一键是 `(resume_id, model)`，另存一个 `source_hash`。"
                    "取向量时先比哈希：画像没变就直接用，变了才重新调接口。用内容哈希而不是时间戳，"
                    "因为简历可能半年不变，也可能一天重解析两次。",
            "code": r"""
String hash = ResumeService.sha256(profile.toString().getBytes(UTF_8));
ResumeEmbedding existing = embeddingMapper.selectOne(...resumeId, model);
if (existing != null && hash.equals(existing.getSourceHash())) {
    return parseVector(existing.getVector());          // 画像没变，直接用
}
... 调 /embed，save(resumeId, model, vector, hash) ...
""",
        },
        {
            "title": "第六步：闭环——录用结果回写成下一次的锚点",
            "text": "HR 在详情页点「录用」或「淘汰」，`DecisionController` 写 `hiring_decision`。"
                    "下一次给同岗位的候选人打分时，这些记录就成了参照。"
                    "所以系统会越用越准——前提是 HR 真的去点。",
        },
    ],
    "why": [
        {
            "title": "为什么用「历史录用者」当参照，而不是写死一个基准分",
            "text": "写死基准分（比如「80 分算合格」）对每个岗位都一样，但岗位之间的门槛差异巨大："
                    "招 Java 架构师和招 Java 实习生，同样一份简历的分数应该差 30 分。"
                    "历史录用者是**这个岗位自己的标尺**，天然带着岗位的难度信息。",
        },
        {
            "title": "为什么最多 3 个",
            "text": "三个理由：**成本**（每个参照约 150 token，每次打分都要重新传）、"
                    "**边际收益递减**（第 4 个之后信息量趋零）、**上下文干扰**（参照太多，模型会把"
                    "「这些例子的共同点」当成隐性要求，比如三个都是物流行业，它就给其他行业的人无故压分）。"
                    "1 个又太少——模型会过度对齐那一个分数，所有人挤在 88 附近。3 个刚好画出一个小梯度。",
        },
        {
            "title": "为什么向量化是可选依赖",
            "text": "DeepSeek 不提供 embedding 接口，得单独接一家（百炼/智谱/本地 BGE）。"
                    "如果做成强依赖，没配 key 的环境整个打分链路就跑不起来——这是不合理的。"
                    "设计成「能算就用，算不了返回 empty，调用方降级到本地相似度」，"
                    "功能永远可用，只是精度不同。同理，Python 侧返回 2004 不是「失败」，是「没配」。",
        },
        {
            "title": "为什么用画像哈希判断向量是否过期",
            "text": "`resume_id` 只能回答「这是哪份简历」，回答不了「画像变没变」。"
                    "简历重解析后 id 不变、内容可能变（换了 prompt 版本、补了 OCR）。"
                    "用内容哈希，画像一变哈希就变，自然触发重算；画像没变就命中缓存。"
                    "这和文件去重用 SHA-256 是同一个思路——**内容才是身份**。",
        },
        {
            "title": "为什么摘要限 110 字而不是塞完整画像",
            "text": "完整画像 JSON 有 800–1500 字，三个参照就是 4000 字。"
                    "参照的作用是「定标尺」，不是「让模型读简历」——当前候选人的完整画像已经在 prompt 里了，"
                    "参照只需要提供「同岗位的人大概什么水平」。信息密度优先于完整度。",
        },
    ],
    "issues": [
        {
            "title": "冷启动：新岗位没有参照，分数会偏低且挤在一起",
            "text": "现象：新发布的岗位没有任何录用记录，`pickExamples` 返回空，prompt 里没有锚点段落，"
                    "模型只能凭通用直觉打分——实测分数集中在 60–75，区分度很差。"
                    "原因：校准完全依赖历史数据。解法：给新岗位一个「由 JD 生成的虚拟基准」"
                    "（比如让模型先读 JD 自评「这个岗位要求属于什么水平」），或者允许 HR 手填一个期望分数线。",
        },
        {
            "title": "只有成功样本，存在幸存者偏差",
            "text": "现象：参照只取 `HIRED`，被淘汰的人不参与。模型看到的永远是「录上的人长这样」，"
                    "不知道「这个岗位刷掉过什么样的人」。原因：`hiring_decision` 里有 `REJECTED`，"
                    "但校准没用。代价：模型可能给一个「像录用者但实际被拒过」的人高分。"
                    "解法：加 1–2 个淘汰样本做负例，prompt 里标明「以下是被淘汰的」。",
        },
        {
            "title": "向量相似 ≠ 岗位匹配",
            "text": "现象：`rankByVector` 挑的是「跟当前候选人最像的历史录用者」，不是「最能代表这个岗位的人」。"
                    "如果当前候选人是个测试转开发的，最像他的录用者可能也是个转行的，参照就偏了。"
                    "原因：用「像不像我」代替了「岗位要什么」。解法：改成「岗位画像 vs 候选人」的相似度，"
                    "或者直接用分数最高的 3 个录用者（简单，且更稳定）。",
        },
        {
            "title": "110 字摘要会丢掉关键差异",
            "text": "现象：两个录用者可能都是「本科 8 年 Java」，摘要里看不出一个做过高并发、一个只做 CRUD。"
                    "原因：压缩比太高。代价：参照的「区分能力」下降。解法：摘要里加入 1 个最有辨识度的项目关键词，"
                    "或者把 110 字提到 150 字（成本增加可接受）。",
        },
        {
            "title": "录用反馈没有结构化，无法评估模型准确率",
            "text": "现象：`hiring_decision` 只有 `HIRED/REJECTED` 和一个自由文本 `note`。"
                    "没法算「模型给 85 分以上的人，实际录用率多少」。原因：没设计面试评价、offer 结果等字段。"
                    "解法：至少加 `interview_passed`、`offer_accepted` 两个布尔，才能画 ROC 或算 Precision@K。",
        },
    ],
})


# ============================================================ 05 投递与看板
DOCS.append({
    "title": "投递与看板模块",
    "subtitle": "把简历绑到岗位上，产出一张「先按方向分组、组内按分数」的榜单",
    "what": [
        "投递是「一份简历对一个岗位」的关系记录。它有两个来源：HR 在后台指派，或者求职者在官网自己投。"
        "两条路的规则完全不同，所以分成两个 Service。",

        "看板是投递的展示层：按岗位筛、按最低分筛、按学历筛，分页返回。排序不是纯按分数——"
        "先按语义分档（方向对不对），档内再按综合分。",

        "边界：不负责算分（第 3 章），不负责录用决策（第 4 章）。它只负责「把已有的分数组织成一张能看的表」。",
    ],
    "parts": [
        ("ApplicationService", "HR 指派、投递详情、看板查询、TOP N", "ApplicationController、JobController"),
        ("PublicApplyService", "官网投递：匿名、按 IP 限流、现场填联系方式", "PublicController"),
        ("JobApplicationMapper.selectBoard", "看板的核心 SQL：筛选 + 三层排序 + 分页", "ApplicationService"),
        ("BoardCache", "岗位排行榜 ZSet，`top` 的快路径", "ApplicationService、MatchConsumer"),
        ("JobApplication 表", "一条投递：分数、状态、命中/缺失技能、理由", "—"),
    ],
    "how": [
        {
            "title": "两条入口，七处不同",
            "text": "同样是「建一条投递」，两边的规则几乎相反。这也是为什么它们必须分成两个类。",
            "table": (
                ("维度", "HR 指派（ApplicationService）", "官网投递（PublicApplyService）"),
                [
                    ("身份", "已登录，按用户名限流", "匿名，按 IP 限流"),
                    ("简历来源", "库里已有的简历 id", "现场上传文件，先走 storeAndEnqueue"),
                    ("岗位状态", "允许关闭后指派（补录场景）", "必须开放，关闭直接拒绝"),
                    ("联系方式", "靠解析结果", "现场填，校验格式并清洗"),
                    ("重复投递", "重置旧分数，重新打分", "拦截并提示「已投过」"),
                    ("返回值", "applicationId + 状态", "accepted + duplicated + message，不含 id"),
                    ("简历未就绪", "直接报错", "落 WAITING，等解析完自动接力"),
                ],
                (2.6, 7.4, 7.0),
            ),
        },
        {
            "title": "HR 指派：一次「插入或重置」",
            "text": "先查 (jobId, resumeId) 有没有记录。有就 `resetForScoring`（状态回 SCORING、清空分数），"
                    "没有就插入。两条路最后都要发一条打分消息。并发时靠 `uk_job_resume` 兜底。",
            "code": r"""
JobApplication existing = applicationMapper.selectOne(...jobId, resumeId);
if (existing != null) {
    applicationMapper.resetForScoring(existing.getId());   // 覆盖原分数，不新增记录
    boardCache.remove(jobId, resumeId);                     // 先从榜上摘掉
    id = existing.getId();
} else {
    try { applicationMapper.insert(app); id = app.getId(); }
    catch (DuplicateKeyException e) { ...回查 + reset... }
}
producer.sendAfterCommit(matchTopic, String.valueOf(id), new MatchMessage(...));
""",
        },
        {
            "title": "官网投递：七步，每一步都有对应的拒绝理由",
            "text": "匿名接口，所以每一步都要假设「对方可能不怀好意」。",
            "table": (
                ("步骤", "做什么", "失败时的提示"),
                [
                    ("1", "按 IP 限流（匿名场景没有用户名）", "操作太频繁，请稍后再试"),
                    ("2", "查岗位，必须存在且开放", "该岗位已关闭投递"),
                    ("3", "清洗姓名/手机/邮箱（trim、空串转 null、截断）", "请填写姓名 / 手机号格式不对"),
                    ("4", "`storeAndEnqueue` 存文件（复用第 1 章）", "只接受 PDF 文件 / 文件超过 10MB"),
                    ("5", "把联系方式补进简历记录", "—"),
                    ("6", "判重：(jobId, resumeId) 是否已存在", "你已投递过该岗位"),
                    ("7", "建投递记录；简历已解析完就立刻发打分消息，否则落 WAITING", "—"),
                ],
                (1.6, 10.0, 5.4),
            ),
        },
        {
            "title": "看板的排序，写在 SQL 里",
            "text": "三层：未打分的排最后 → 语义分档（HIGH / PARTIAL / NONE / 未打分）→ 综合分倒序。"
                    "阈值从 `AppProperties` 传进来，和 Java 侧的 `levelOf` 共用同一份配置。",
            "code": r"""
ORDER BY (ja.score IS NULL),
         CASE WHEN ja.semantic_score >= #{high}    THEN 0
              WHEN ja.semantic_score >= #{partial} THEN 1
              WHEN ja.semantic_score IS NULL       THEN 3
              ELSE 2 END,
         ja.score DESC, ja.id DESC
""",
        },
        {
            "title": "TOP N：先看红榜，再去档案室",
            "text": "`top` 不跑那条带 `CASE` 的复杂 SQL，而是先问 Redis ZSet 要前 N 个 id，"
                    "再拿 id 回 MySQL 查姓名、学历、年限。Redis 里只有 `简历id → 综合分`，"
                    "因为 ZSet 只需要排序依据。",
            "code": r"""
int fetch = Math.min(limit * 3, 150);       // 多取 3 倍，给后面的分组重排留余量
List<Long> ids = boardCache.top(jobId, fetch);
if (ids.isEmpty()) { rebuildBoard(jobId); ids = boardCache.top(jobId, fetch); }
Map<Long, BoardRow> rows = applicationMapper.selectTopRows(jobId, ids)...;
all.sort(先比 levelRank 再比 score);  return 截前 limit 个;
""",
        },
        {
            "title": "筛选：最低分与学历，都在 SQL 里做",
            "text": "`minScore` 和 `degree` 作为可选条件拼进 `WHERE`，不在 Java 里过滤——"
                    "否则分页会算错（先取 10 条再过滤，可能只剩 3 条）。",
        },
    ],
    "why": [
        {
            "title": "为什么排序要先按语义档，不直接按综合分",
            "text": "综合分把「方向」和「资历」加权平均了，平均之后两者会互相抵消。"
                    "一个做销售的、硕士 8 年，规则分 90、语义分 40，综合 70；一个一直做 Java 的、"
                    "本科 3 年，规则 65、语义 80，综合 71——只差 1 分，但性质完全不同。"
                    "招聘里「方向对不对」是一票否决级因素，所以先分堆，堆内再比强弱。",
        },
        {
            "title": "为什么 TOP N 要多取 3 倍",
            "text": "Redis 的 ZSet 只按综合分排，不认语义档。一个方向不符但资历漂亮的人，"
                    "在 ZSet 里可能排第 2，重排后掉到第 15。只要 3 个就取 3 个，重排后可能只剩 1 个合格。"
                    "取 9 个重排后截 3 个，命中率才够。",
        },
        {
            "title": "为什么投递的唯一键是 (job_id, resume_id)",
            "text": "业务语义是「一个人对一个岗位只有一条投递记录」。重复投递不是错误，是「更新」——"
                    "旧分数基于旧简历/旧要求，应该覆盖。用唯一键而不是「先删后插」，"
                    "是因为删了会丢历史（创建时间、原来的理由），而且并发下会插出两条。",
        },
        {
            "title": "为什么官网投递不返回简历 id",
            "text": "匿名接口。返回 id 等于告诉外部「系统里第 12 条简历是你」，可以被用来探测、遍历、"
                    "甚至配合其他接口拼出数据。只返回 `accepted / duplicated / message` 三个字段，"
                    "够用户知道结果，不够做别的事。",
        },
        {
            "title": "为什么简历没解析完也能投递",
            "text": "如果要求「必须解析完才能投」，求职者上传完要等 20 秒才能点提交，体验很差，"
                    "而且解析失败他就永远投不了。落 WAITING 再接力，是把「等待」从用户身上移到系统内部——"
                    "用户立刻得到「已受理」，后续自动推进。",
        },
    ],
    "issues": [
        {
            "title": "深分页会越来越慢",
            "text": "现象：`selectBoard` 用 `LIMIT offset, size`，翻到第 100 页时 MySQL 要扫过前 1000 行再丢弃。"
                    "原因：偏移分页的固有代价。代价：候选人上千后看板翻页明显变慢。"
                    "解法：改成游标分页（按 `score, id` 传上一页最后一条），或者限制最大页数"
                    "（HR 实际上很少翻过前 10 页）。",
        },
        {
            "title": "`top` 接口前端没真正用起来",
            "text": "现象：`CandidateBoard.vue` 只调 `top(jobId, 1)` 取一条，把 `source`（redis/mysql）"
                    "显示成一个小标签，没有渲染榜单。原因：做的时候是为了验证缓存通路。"
                    "代价：`BoardCache`、`rebuildBoard`、`selectTopRows` 这一套目前只有演示价值。"
                    "解法：看板顶部加 TOP 3 卡片，或者删掉这条链路减少维护面。",
        },
        {
            "title": "重复指派会让候选人短暂「消失」",
            "text": "现象：HR 对已打分的人再点一次「指派」，`resetForScoring` 把分数清空、状态回 SCORING，"
                    "看板上他的分数变成「—」，要等几秒才恢复。原因：重置和重算之间有窗口。"
                    "代价：观感上的抖动。解法：重置时保留旧分数但标记 `stale`，新分算完再覆盖。",
        },
        {
            "title": "官网投递按 IP 限流会误伤",
            "text": "现象：同一家公司/学校共用出口 IP，第 6 个人投递就被拦。原因：匿名场景拿不到更细的标识。"
                    "代价：校招场景下会挡住一批正常用户。解法：IP + 浏览器指纹组合，或者把额度调高到"
                    "「每分钟 20 次/IP」，只挡脚本不挡人。",
        },
        {
            "title": "投递不可撤回、不可转移",
            "text": "现象：求职者投错岗位只能重新投，旧记录还在；HR 也不能把一条投递从 A 岗转到 B 岗。"
                    "原因：没做撤销/转移接口。代价：数据里会有「投错的」噪声，影响统计。"
                    "解法：加 `withdrawn` 状态（软删），统计时排除；转移则是「删旧建新」的封装。",
        },
        {
            "title": "简历被删后投递会悬空",
            "text": "现象：`job_application.resume_id` 指向已删除的简历时，看板查询靠 `JOIN` 会漏掉这条，"
                    "详情页则报「简历不存在」。原因：没有外键约束，也没有软删约定。"
                    "解法：简历改软删（`deleted_at`），查询统一加过滤；或者加外键 `ON DELETE CASCADE`。",
        },
    ],
})


# ============================================================ 06 岗位与简历管理
DOCS.append({
    "title": "岗位与简历管理模块",
    "subtitle": "CRUD 看着简单，但技能归一、状态机、统计聚合都藏在这里",
    "what": [
        "这一章是「除了打分之外的所有管理功能」：岗位的增删改查与开关、简历的列表/详情/状态/重试。"
        "它们看起来只是 CRUD，实际上有三处不简单——技能录入的清洗、简历状态机的合法性、列表页的统计聚合。",

        "岗位是打分的「分母」：必备技能、加分技能、学历要求、年限要求，全部来自这张表。"
        "岗位改一个字段，所有候选人的规则分都会变（虽然库里不重算，详情页会重算）。",
    ],
    "parts": [
        ("JobService", "岗位 CRUD、开关、列表带统计、技能清洗", "JobController、ApplicationService"),
        ("ResumeService（管理部分）", "列表、详情、状态查询、重试解析", "ResumeController"),
        ("ResumeStatusCache", "状态查询的快路径，承接前端轮询", "ResumeService"),
        ("JobMapper.selectWithStats", "岗位列表的聚合：投递数、平均分", "JobService"),
    ],
    "how": [
        {
            "title": "岗位的字段，决定了规则分怎么算",
            "text": "`job` 表里和打分相关的有五个字段：`education_req`、`exp_years_req`、"
                    "`must_skills`、`plus_skills`、`status`。前四个进 `ScoreCalculator`，"
                    "第五个决定还能不能投。",
            "table": (
                ("字段", "形态", "用在哪"),
                [
                    ("education_req", "字符串枚举：不限/大专/本科/硕士/博士", "学历分（差一档 15，差两档 0）"),
                    ("exp_years_req", "整数", "年限分（差 <2 年 15，≥2 年 0）"),
                    ("must_skills", "JSON 数组字符串", "技能分的分母；也传给 LLM 做语义参考"),
                    ("plus_skills", "JSON 数组字符串", "只传给 LLM，不参与规则分"),
                    ("status", "0 关闭 / 1 开放", "投递入口的准入判断"),
                ],
                (3.6, 7.0, 6.4),
            ),
        },
        {
            "title": "技能录入：先清洗，再校验，顺序不能反",
            "text": "`normalizeSkills` 去重（trim + 小写），然后才判断「是否为空」「是否超过 20 项」。"
                    "顺序反了的话，用户粘了一串重复项会莫名其妙撞上「最多 20 项」。",
            "code": r"""
List<String> must = normalizeSkills(req.mustSkills());     // 先清洗
if (must.isEmpty()) throw new BizException(ErrorCode.MUST_SKILL_EMPTY);
if (must.size() > 20) throw new BizException(ErrorCode.BAD_REQUEST, "必备技能最多 20 项");
""",
        },
        {
            "title": "岗位列表：一次聚合查询，不是 N+1",
            "text": "列表要显示「投递数」和「平均分」。做法是先分页查岗位，再用一次 `GROUP BY job_id` "
                    "把统计捞回来，在内存里拼——两个查询，不是每行一次。",
            "code": r"""
IPage<Job> p = jobMapper.selectPage(...);
List<JobStat> stats = jobMapper.selectStats(ids);       // WHERE job_id IN (...) GROUP BY
Map<Long, JobStat> statMap = stats.stream().collect(toMap(JobStat::getJobId, identity()));
""",
        },
        {
            "title": "简历列表与详情：三个不同的读路径",
            "text": "状态查询走缓存（高频轮询），列表查摘要字段（不含 raw_text / parsed_json），"
                    "详情才返回完整画像。三条路径的字段集不一样，是有意为之。",
            "table": (
                ("接口", "读什么", "为什么"),
                [
                    ("GET /resumes/{id}/status", "Redis 缓存优先，未命中查库", "前端每秒轮询，不能每次打库"),
                    ("GET /resumes", "摘要列（姓名、状态、时间），不返回画像", "列表一次 20 条，带画像会很重"),
                    ("GET /resumes/{id}", "完整画像 + 原始文本 + 技能", "详情页要渲染全部信息"),
                ],
                (5.4, 7.2, 5.4),
            ),
        },
        {
            "title": "重试解析：只允许「还没成功」的简历",
            "text": "`retry` 会拒绝已 `EXTRACTED` 的简历——重跑一次既要花钱，又可能得到不同的画像，"
                    "让已经算好的分数失去依据。它只服务 `FAILED` 和卡在 `PENDING` 的记录。",
            "code": r"""
Resume r = require(id);
if (ResumeStatus.EXTRACTED.name().equals(r.getStatus())) {
    throw new BizException(ErrorCode.BAD_REQUEST, "该简历已解析完成，无需重新解析");
}
resumeMapper.updateStatus(id, ResumeStatus.PENDING.name(), null);
producer.send(extractTopic, String.valueOf(id), new ExtractMessage(...));
""",
        },
        {
            "title": "岗位开关：关闭不等于删除",
            "text": "`status=0` 之后，官网投递被拒（「该岗位已关闭投递」），但看板、详情、已有投递全部保留。"
                    "HR 需要用历史数据做对比，删了就没了。",
        },
    ],
    "why": [
        {
            "title": "为什么技能要在录入时去重，而不是打分时去重",
            "text": "两个地方都需要，但目的不同。录入去重是为了**保住分母**：如果必备技能里有两行 "
            "`Kubernetes` 和 `kubernetes`，候选人不会 K8s，未命中侧会计两次，技能分被拉低一半。"
            "打分时的 `hitKeys` 去重只保护了命中侧，未命中侧没有。所以录入时先清一遍最省事。",
            "code": r"""
Map<String, String> unique = new LinkedHashMap<>();
for (String s : input) {
    String v = s.trim();
    unique.putIfAbsent(v.toLowerCase(Locale.ROOT), v);   // 键小写去重，值保留首次写法
}
""",
            "caption": "保留首次出现的写法，是为了前端显示时不被改成全小写。",
        },
        {
            "title": "为什么用 LinkedHashMap 而不是 HashSet",
            "text": "`HashSet` 也能去重，但前端展示顺序会随机跳。用户录了「Java、Redis、MySQL」，"
                    "回来变成「Redis、MySQL、Java」，会以为系统乱改。`LinkedHashMap` 保插入顺序。"
                    "另外 `toLowerCase` 必须传 `Locale.ROOT`——土耳其语环境下 `\"I\".toLowerCase()` 得到的是 `ı`，"
                    "不是 `i`，同一份技能会在不同机器上判成两个。",
        },
        {
            "title": "为什么岗位关闭后仍能指派简历",
            "text": "招聘的真实节奏是：岗位关了，但 HR 手上还有几份纸质简历要补录进去对比。"
                    "如果关闭就禁止一切写入，这批数据永远进不来。所以「关闭」只挡官网投递这条对外入口，"
                    "不挡后台操作。",
        },
        {
            "title": "为什么简历详情要同时返回画像和原文",
            "text": "画像是 LLM 压缩过的，有损——某个项目的具体 QPS、拿过什么奖可能被摘要掉。"
                    "HR 觉得「这个人漏了个亮点」时，需要看原文核对。两个都给，让用户自己判断，"
                    "比只给画像然后解释说「模型可能漏了」要好。",
        },
    ],
    "issues": [
        {
            "title": "岗位删除没有级联处理",
            "text": "现象：如果真要删岗位，`job_application` 里的记录会变成孤儿（岗位 id 指向不存在的行）。"
                    "现在没有删除接口，只有开关，所以还没暴露。解法：要么永不删（只软删），"
                    "要么删除时把投递一并归档。",
        },
        {
            "title": "岗位列表的统计口径（已修复）",
            "text": "现象：`avgScore` 用 `AVG(score)`，MySQL 会忽略 NULL，所以平均分只算已打分的；"
                    "但「投递数」是全部。两个数字口径不同，HR 可能误读成「20 个人平均 85 分」，"
                    "实际只有 5 个人打了分。"
                    "修复：`selectJobStats` 增加 `COUNT(score) AS scoredCount`（`COUNT(列)` 正好忽略 NULL），"
                    "接口多返回一个数，前端显示成「20/5 已打分 · 均分 85.2」。三种情况一眼可分："
                    "部分打分、`0`（还没开始算）、`12/12`（全部算完）。",
        },
        {
            "title": "技能上限 20 项是硬编码",
            "text": "现象：`mustSkills` 最多 20 项写死在 Service 里，`plus_skills` 没有上限。"
                    "原因：当时只想挡「粘一整段 JD 进来」。代价：真实岗位的技能要求偶尔超过 20 项。"
                    "解法：挪到配置里，或者改成「按字符总长度限制」而不是条数。",
        },
        {
            "title": "简历重试没有次数限制",
            "text": "现象：`retry` 可以被无限调用，每次失败都重新烧一次 LLM。原因：只挡了 EXTRACTED，"
                    "没挡调用频率。代价：一个坏文件可以被点十次，十次账单。解法：加一个 `retry_count` 字段，"
                    "超过 3 次拒绝；或者复用上传限流器按用户计数。",
        },
        {
            "title": "岗位更新不触发重算，也没有提示",
            "text": "现象：HR 改完备必技能，看板上的分数纹丝不动（语义分缓存还命中旧 key，规则分只在详情页重算）。"
                    "原因：没有「岗位变更 → 批量重打分」的机制。代价：HR 以为改完就生效，实际没有。"
                    "解法：更新岗位时异步触发受影响投递的重打分，或者在页面上明确提示「需手动重新打分」。",
        },
    ],
})


# ============================================================ 07 Agent
DOCS.append({
    "title": "Agent 查询模块",
    "subtitle": "把「查高分候选人 → 逐个看差距 → 对比总结」压成一句话",
    "what": [
        "看板上的筛选器只能做结构化单表查询：「Java 岗、80 分以上」。但 HR 的真实问题是"
        "「Java 岗分数最高的三个人差在哪」——这需要查列表、再逐个拉详情、再横向对比，"
        "人肉点开十几个页面很累，筛选器又做不了「对比」和「总结」。",

        "Agent 就是这条链路的自然语言入口：模型自己决定调哪个工具、调几次，把多跳查询的结果"
        "组织成一段话。它是**只读**的——不能改分、不能录用、不能删记录。",

        "边界：它是辅助工具，不是核心链路。去掉它，上传、解析、打分、看板全部照常。"
        "这也是它被单独限流、单独放一个包的原因。",
    ],
    "parts": [
        ("AgentController", "限流（分钟 + 日）、问题长度校验（≤300 字）", "前端"),
        ("AgentLoop", "主循环：最多 5 步，调模型 → 执行工具 → 回填结果", "AgentController"),
        ("ToolRegistry", "收集所有 `AgentTool` Bean，按名字分发；异常转成错误 JSON", "AgentLoop"),
        ("AgentTool（接口）", "四个方法：name / description / parameters / execute", "四个实现类"),
        ("tools/ 四个工具", "岗位概览、候选人筛选、投递详情、技能归一", "ToolRegistry"),
        ("ConversationStore", "对话历史，Redis List，30 分钟 TTL", "AgentLoop"),
        ("ai-service /chat", "只跑一轮：返回「回答问题」或「要调哪些工具」", "AiClient.chat"),
    ],
    "how": [
        {
            "title": "入口：先限流，再校验长度",
            "text": "这是全项目最贵的接口——一次问句 3–5 轮 LLM。所以有两道闸："
                    "每分钟 10 次防连点，每天 200 次防通宵刷脚本。问题超过 300 字直接拒绝，"
                    "因为长问题往往意味着用户在贴一整段 JD，那不是这个功能的用法。",
        },
        {
            "title": "循环：五步，第一步强制调工具",
            "text": "`MAX_STEPS = 5`。首轮 `forceTool=true`（`tool_choice=\"required\"`），"
                    "后面放开。终止条件是「模型这一轮没有发起工具调用」——那就是最终答案。",
            "code": r"""
for (int step = 1; step <= MAX_STEPS; step++) {
    ChatResult result = aiClient.chat(messages, toolSpecs, step == 1);   // 首轮强制
    if (result.toolCalls().isEmpty()) {
        conversationStore.append(convId, question, answer);
        return new AgentAnswer(answer, trace, step, false, convId);
    }
    messages.add(assistantMessage(result));            // 把「我要调这些工具」回填
    for (ChatToolCall call : result.toolCalls()) {
        String toolResult = registry.execute(call.name(), call.arguments());
        messages.add(toolMessage(call.id(), toolResult));
        trace.add(new AgentStep(step, call.name(), 截断(args), 截断(result), costMs));
    }
}
""",
        },
        {
            "title": "消息拼装：规则、历史、问题合成一条 user 消息",
            "text": "不用 system 放规则，也不把历史还原成多轮。全部拼成一条 user 消息，"
                    "历史以「供你理解上下文，数据要重新查」的形式出现。这是在 DeepSeek 上试出来的做法。",
            "code": r"""
messages.add(Map.of("role", "user", "content",
        RULES + historyBlock(history) + "\n【当前问题】\n" + question));
""",
        },
        {
            "title": "四个工具，能力互补但都只读",
            "text": "工具的描述（`description`）是给模型看的，写得好不好直接决定它会不会选错。",
            "table": (
                ("工具", "回答什么", "底层查询"),
                [
                    ("get_job_stats", "有哪些岗位、各收多少简历、平均分、录用数", "job + job_application 聚合"),
                    ("search_applications", "按岗位/分数区间/年限/技能筛候选人", "selectBoard 的变体"),
                    ("get_application_detail", "某条投递的分数拆解、命中/缺失技能、AI 理由", "单条 JOIN"),
                    ("search_skills", "把口语词归一到标准写法（k8s → Kubernetes）", "skill_alias 词表"),
                ],
                (4.4, 9.0, 5.2),
            ),
        },
        {
            "title": "工具执行：失败不抛异常，返回错误 JSON",
            "text": "`ToolRegistry.execute` 捕获所有异常，返回 `{\"error\": \"...\"}`。"
                    "因为模型看到错误信息会自己调整（比如换个参数重试），而抛异常会让整个循环中断。",
            "code": r"""
try { return tool.execute(args); }
catch (Exception e) { return json.write(Map.of("error", e.getMessage())); }
""",
        },
        {
            "title": "返回：答案 + 完整轨迹",
            "text": "`AgentAnswer(answer, trace, steps, truncated, conversationId)`。"
                    "trace 里每一步都记了工具名、参数（截断 300 字）、结果（截断 300 字）、耗时——"
                    "前端可以展开看「它到底查了什么」，这也是排查幻觉的唯一依据。",
        },
    ],
    "why": [
        {
            "title": "为什么循环在 Java，不在 Python",
            "text": "工具要查数据库，而 AI 服务刻意不碰库（它的定位是「只做模型调用」）。"
                    "如果把循环放 Python，就得让 Python 反向回调 Java 的接口，链路绕、超时难控、"
                    "日志分散在两个服务里。放 Java 侧之后，每一轮工具调用都能落日志、能进 trace、能被单测覆盖。",
        },
        {
            "title": "为什么规则塞进 user 消息，不放在 system",
            "text": "实测结论：同样四个工具，用 system 传规则时 DeepSeek 只回一句「我先查一下」，"
                    "从不真正发起 tool_call；把规则并进 user 消息后就正常了。这是模型特性，"
                    "不是通用规律——换模型要重新验证。代码注释里也写明了这一点。",
        },
        {
            "title": "为什么首轮强制调工具、后面不强制",
            "text": "模型很容易「先表态再动手」——上来回一段「好的，我来帮你分析」，然后什么都不查。"
                    "强制首轮调工具能把它推回正轨。但一直强制的话，它会无休止地查下去，永远不给答案。"
                    "所以只在第一步用 `required`。",
        },
        {
            "title": "为什么历史压成文本，不还原成多轮 messages",
            "text": "历史里的答案是我们自己生成的。当成 assistant 消息回灌，模型容易「模仿上一条的风格」"
                    "而不是重新查数据——它会觉得「上次这么答，这次也这么答」。当成参考资料读，反而更稳，"
                    "而且明确告诉它「数据要重新查」。",
        },
        {
            "title": "为什么只读",
            "text": "写操作需要明确的确认和审计，而 LLM 会犯错、会被 prompt 注入。"
                    "让它只能看，最坏结果是「答得不准」，不会「把这个人录用了」。"
                    "如果以后要放开写，正确做法是「Agent 生成操作建议 → 人来点确认」，而不是直接执行。",
        },
        {
            "title": "为什么上限是 5 步",
            "text": "正常问题 1–3 步就够（查列表 → 查详情 → 回答）。到第 4 步还在调工具，"
                    "基本说明它在原地打转或理解错了。继续跑只是烧钱，不如直接告诉用户「说具体点」。"
                    "5 步的上限同时也是成本上限：一次问句最多 5 次 LLM 调用。",
        },
    ],
    "issues": [
        {
            "title": "四个工具全是「查明细」，没有「做分析」的",
            "text": "现象：问「这个岗位要多少分才录得上」「这批人普遍缺什么技能」，Agent 答不了，"
                    "只能靠现查数据 + 自己总结。原因：工具是「取数」导向，不是「分析」导向。"
                    "解法：加两个聚合工具——`get_hiring_benchmark`（历史录用者的分数区间）和"
                    "`get_skill_gap`（聚合 miss_skills，统计缺口 Top N）。数据都现成，各 100 行。",
        },
        {
            "title": "工具越多，模型选错的概率越高",
            "text": "现象：现在 4 个工具，描述已经有一处容易混（`search_skills` 是「归一化技能名」，"
                    "不是「按技能找人」，后者是 `search_applications` 的参数）。原因：工具描述越像，"
                    "越容易拿错。代价：多跑一轮、多花钱。解法：工具控制在 3–7 个，"
                    "名字和描述要能一眼区分；再多就该考虑「先路由到子 Agent」。",
        },
        {
            "title": "历史只存问答文本，追问体验差",
            "text": "现象：用户问「那第二个人呢」，模型看不到上一轮查了哪个岗位、调了什么工具，"
                    "只能从答案文本里猜。原因：`ConversationStore` 只存 user/assistant 两条文本。"
                    "代价：多轮追问经常需要重复说明上下文。解法：把上一轮的工具参数和结果也存进去"
                    "（截断后），或者在会话里存「当前聚焦的岗位 id」。",
        },
        {
            "title": "结果截断 300 字，长列表会丢信息",
            "text": "现象：`ARG_MAX=300` 对参数和结果都截断。查 20 个候选人时，第 10 个之后的信息"
                    "在 trace 里看不到（虽然模型拿到的是完整的）。原因：防止一轮塞几千 token。"
                    "代价：排查时看不到全貌。解法：trace 里存完整结果（落库或存 Redis），"
                    "只对「回填给模型的内容」做截断。",
        },
        {
            "title": "没有权限隔离",
            "text": "现象：任何登录用户都能通过 Agent 查任何岗位的候选人、分数、联系方式——"
                    "和看板一样没有数据范围。原因：系统只有一个 HR 角色。"
                    "代价：多 HR 协作时越权。解法：工具执行前注入「当前用户可见的岗位 id 集合」，"
                    "在 SQL 里加 `WHERE job_id IN (...)`。",
        },
        {
            "title": "轨迹不落库，无法审计和回放",
            "text": "现象：`trace` 只随响应返回给前端，刷新页面就没了。原因：没设计存储。"
                    "代价：出了问题（答错了、幻觉了）无法复现，也无法统计「哪些问题最常被问」。"
                    "解法：把 question + answer + trace 落一张 `agent_query_log`，顺便能做成「常见问题」推荐。",
        },
    ],
})


# ============================================================ 08 安全
DOCS.append({
    "title": "安全模块",
    "subtitle": "JWT 无状态鉴权，加一层 token_version 让它「能撤销」",
    "what": [
        "这个模块回答三个问题：**谁在请求**、**他能不能访问这个接口**、**他的凭证什么时候失效**。",

        "方案是 JWT：登录时签发一个签名 token，之后每个请求带在 `Authorization: Bearer` 里，"
        "服务端验签即可，不需要存会话。但纯 JWT 有个致命问题——签发出去就收不回来。"
        "所以这里加了一个 `token_version`，把「无状态」变回「可撤销」。",

        "边界：只管「有没有登录」，不管「能看哪些数据」。后者是权限，现在系统只有一个角色，还没做。",
    ],
    "parts": [
        ("SecurityConfig", "过滤链：放行名单、其余一律要认证、无状态会话、401 出口", "Spring Security"),
        ("JwtAuthFilter", "每个请求：取 token → 验签 → 查库比版本 → 放 SecurityContext", "Filter 链"),
        ("JwtService", "签发与解析：HS256，载荷含 username 与 ver", "AuthService、JwtAuthFilter"),
        ("CurrentUser", "从 SecurityContext 取当前用户名，工具类", "所有 Service"),
        ("AuthService", "登录校验、改密码（旧密码验证 + 版本 +1）", "AuthController"),
        ("sys_user 表", "用户名、BCrypt 哈希、token_version", "—"),
    ],
    "how": [
        {
            "title": "放行名单只有三类",
            "text": "登录接口、官网公开接口（`/api/public/**`）、错误页。其余 `/api/**` 全部要认证。"
                    "这个名单越短越好——每加一条就是多一个不需要身份就能消耗资源的入口。",
            "code": r"""
http.csrf(disable).sessionManagement(STATELESS)
    .authorizeHttpRequests(a -> a
        .requestMatchers("/api/auth/login", "/api/public/**", "/error").permitAll()
        .anyRequest().authenticated())
    .addFilterBefore(jwtAuthFilter, UsernamePasswordAuthenticationFilter.class);
""",
        },
        {
            "title": "登录：BCrypt 校验 + 签发带版本号的 token",
            "text": "密码用 BCrypt 存（每次加盐、慢哈希）。校验通过后签发 JWT，载荷里带 "
                    "`username` 和 `ver`（当前 `token_version`）。",
            "code": r"""
// 载荷示例
{ "sub": "hr", "ver": 3, "iat": 1765000000, "exp": 1765028800 }
""",
        },
        {
            "title": "每个请求：验签之外还要查一次库",
            "text": "这是「能撤销」的关键。验签只能证明 token 是自己签的，证明不了「它还没被作废」。"
                    "所以还要查 `sys_user.token_version`，和载荷里的 `ver` 比对——不一致就 401。",
            "code": r"""
Claims claims = jwtService.parse(token);          // 验签 + 过期检查
String username = claims.getSubject();
int ver = claims.get("ver", Integer.class);
SysUser user = userMapper.selectByUsername(username);
if (user == null || user.getTokenVersion() != ver) {
    // 用户被删，或改过密码：这个 token 作废
    chain.doFilter(req, res);   // 不带认证信息，后续由 SecurityConfig 拦成 401
    return;
}
SecurityContextHolder.getContext().setAuthentication(auth);
""",
        },
        {
            "title": "改密码：一次操作作废所有旧 token",
            "text": "校验旧密码 → 写新 BCrypt → `token_version = token_version + 1`。"
                    "所有已签发的 token（包括当前这个）立刻失效，前端收到 401 就跳登录。",
            "flow": r"""
  改密码请求
      │ 旧密码 BCrypt 校验
      ▼
  UPDATE sys_user SET password_hash=?, token_version=token_version+1
      │
      ▼
  下一个请求带着旧 token（ver=3）
      │ 库里已是 ver=4
      ▼
  401 → 前端清本地状态 → 跳 /login
""",
        },
        {
            "title": "防账号枚举：用户不存在也空跑一次 BCrypt",
            "text": "如果「用户不存在」立刻返回，攻击者可以通过响应时间差判断哪些用户名真实存在。"
                    "所以用户不存在时也对一个假哈希跑一次 `matches`，让两条路径耗时接近。",
        },
        {
            "title": "401 的响应体，和业务错误保持同一形状",
            "text": "前端统一在拦截器里处理：`code != 0` 弹提示，HTTP 401 清登录态跳转。"
                    "如果 401 返回一个 HTML 错误页，前端解析会崩。",
        },
    ],
    "why": [
        {
            "title": "为什么不用 Session",
            "text": "Session 要在服务端存状态（内存或 Redis），多实例还要做共享。"
                    "JWT 把状态放在客户端，服务端验签即可，天然适配「无状态 + 可水平扩展」。"
                    "代价是「收不回来」——所以才需要 `token_version` 这一层补丁。",
        },
        {
            "title": "为什么 JWT 还要查库，这不就变成有状态了吗",
            "text": "是，但只查一个整数字段，代价极小（一次主键/唯一索引查询）。"
                    "换来的是「改密码能立刻踢掉所有设备」这个能力。纯无状态方案做不到这一点，"
                    "除非引入黑名单——黑名单要存所有未过期 token，比查一个版本号重得多。",
        },
        {
            "title": "为什么用 token_version 而不是黑名单",
            "text": "黑名单要记录「哪些 token 被作废」，随签发量线性增长，还得处理过期清理。"
                    "版本号只是一个计数器：改密码 +1，所有旧 token 自动全部失效，O(1) 存储。"
                    "代价是「不能只踢掉某一台设备」——要做单设备登出，还是得存设备级标识。",
        },
        {
            "title": "为什么身份只从 SecurityContext 取，不读请求头",
            "text": "早期代码读 `X-User-Id`，等于谁都能自称 HR：改个头就能绕过限流、冒用别人的操作记录。"
                    "现在身份只认服务端签发的 token——请求头里的任何东西都是客户端可控的，不可信。"
                    "这是这个模块最重要的一条教训。",
        },
        {
            "title": "为什么用 BCrypt 而不是 MD5/SHA",
            "text": "MD5 和 SHA 是「快哈希」，一秒能算几十亿次，适合校验文件完整性，不适合存密码。"
                    "BCrypt 自带盐、可调代价因子，算一次要几十毫秒——正常登录无感，暴力破解则慢到不可行。",
        },
    ],
    "issues": [
        {
            "title": "没有登录失败次数限制",
            "text": "现象：`/api/auth/login` 可以无限次尝试，只有全局的网络层限流（如果有）。"
                    "原因：限流器只加在上传和 Agent 上。代价：弱密码可以被在线暴力破解。"
                    "解法：按用户名 + IP 计数，5 次失败锁 5 分钟；或者加指数退避。",
        },
        {
            "title": "JWT secret 有默认值",
            "text": "现象：`app.auth.jwt-secret` 的默认值是写死在 `AppProperties` 里的一串字符，"
                    "只适合本地开发。原因：为了「克隆下来就能跑」。代价：如果生产忘了注入环境变量，"
                    "任何人都能用这个公开的 secret 伪造 token。解法：启动时检测「是否等于默认值」，"
                    "是就拒绝启动（fail-fast），而不是打条日志了事。",
        },
        {
            "title": "没有 refresh token，8 小时到点就掉",
            "text": "现象：`jwt-ttl-hours: 8`，HR 上午登录、下午被踢回登录页，正在填的表单丢了。"
                    "原因：只做了 access token。代价：体验差。解法：加 refresh token（长 TTL、"
                    "只用于换新 access token），或者做成「临过期自动续签」。",
        },
        {
            "title": "token 存在 localStorage，有 XSS 风险",
            "text": "现象：前端把 token 存 localStorage，任何注入的脚本都能读走。"
                    "原因：前后端分离 + 跨域场景下 cookie 方案配置麻烦。"
                    "代价：一旦有 XSS，token 直接泄露。解法：改用 `HttpOnly + Secure + SameSite` 的 cookie，"
                    "配合 CSRF token；或者至少给 token 加短 TTL + 绑定 UA 指纹。",
        },
        {
            "title": "没有角色与数据权限",
            "text": "现象：所有登录用户权限相同，能看全部岗位、全部候选人、全部联系方式。"
                    "原因：`sys_user` 没有 role 字段。代价：多 HR 协作时无法隔离。"
                    "解法：加 role（admin/hr/interviewer），在 Service 层按岗位归属过滤——"
                    "注意是「按数据过滤」，不是「按接口拦截」，因为同一个接口不同人能看到不同的行。",
        },
        {
            "title": "没有 HTTPS，token 在网络上明文传输",
            "text": "现象：本地 compose 是 http，生产如果直接暴露 8080 也是 http。"
                    "原因：部署层没配 TLS。代价：token 可被中间人截获。"
                    "解法：nginx 终止 TLS（证书 + 强制跳转），后端只监听内网。",
        },
    ],
})


# ============================================================ 09 限流
DOCS.append({
    "title": "限流模块",
    "subtitle": "用 Redis 的原子计数，挡住连点和脚本刷",
    "what": [
        "两个限流器，分别保护两个最贵的入口：上传（每份要落盘 + 解析 + LLM）和 Agent 查询"
        "（一次问句 3–5 轮 LLM）。",

        "实现只有十几行：`INCR` 一个带 TTL 的键，看返回值有没有超阈值。超了抛业务异常，"
        "前端收到 429 + 错误码 1006。",

        "边界：它不防 DDoS（那是网关/防火墙的事），只防「单个已登录用户的滥用」。",
    ],
    "parts": [
        ("UploadRateLimiter", "`ratelimit:upload:{username}`，每分钟 20 次", "ResumeService.upload"),
        ("AgentRateLimiter", "分钟级 10 次 + 日级 200 次，两个键", "AgentController"),
        ("RedisKeys", "key 的统一命名与 TTL 约定", "两个限流器"),
    ],
    "how": [
        {
            "title": "核心就三步：自增、设过期、看结果",
            "text": "`INCR` 是原子操作，多实例并发也不会算错。第一次自增时设过期——"
                    "注意不能在每次自增后都 `expire`，否则窗口会被不断延长，永远不过期。",
            "code": r"""
Long n = redis.opsForValue().increment(key);
if (n != null && n == 1L) {
    redis.expire(key, window);            // 只在第一次设，窗口固定
}
if (n != null && n > limit) {
    throw new BizException(ErrorCode.RATE_LIMITED, "操作太频繁，请稍后再试");
}
""",
        },
        {
            "title": "Agent 两层：分钟防连点，日防通宵",
            "text": "分钟级只能挡住「一秒点十次」，挡不住「每分钟点 9 次、点一整天」。"
                    "日上限是真正的成本闸门——`200 次 × 5 轮 × 每次几千 token` 是每日成本的天花板。",
            "table": (
                ("键", "窗口", "阈值", "挡什么"),
                [
                    ("ratelimit:agent:min:{user}", "1 分钟", "10", "连点、脚本循环"),
                    ("ratelimit:agent:day:{user}", "1 天", "200", "慢速刷一整天"),
                    ("ratelimit:upload:{user}", "1 分钟", "20", "批量误操作、恶意灌文件"),
                ],
                (7.0, 3.0, 2.6, 5.6),
            ),
        },
        {
            "title": "超限的返回：429 + 业务码",
            "text": "HTTP 429 是语义正确的状态码，但前端拦截器主要看 `code`。"
                    "两个都给：网关和监控认 429，业务代码认 1006。",
        },
    ],
    "why": [
        {
            "title": "为什么按用户名，不按 IP",
            "text": "IP 可以换（代理、热点），账号换不了；而且办公室/学校共用出口 IP，"
            "按 IP 会把同事一起限掉。唯一的例外是官网投递——那是匿名接口，没有用户名，只能用 IP。",
        },
        {
            "title": "为什么用固定窗口，不用令牌桶",
            "text": "固定窗口有「临界突刺」问题：第 59 秒打满 20 次，第 61 秒又能打满 20 次，"
            "两秒内 40 次。但对这个场景够用——它要防的是「人点得太快」和「脚本无脑循环」，"
            "不是精确的流量整形。令牌桶要多存一个「上次填充时间」，复杂度不划算。",
        },
        {
            "title": "为什么 Redis 挂了要放行（fail-open）",
            "text": "判断标准是「这个检查挂了，是更不安全，还是更不可用」。限流挂了，最坏是被刷几次、"
            "多花点钱；但如果 fail-closed，Redis 一抖动所有人都不能上传简历，整个系统停摆。"
            "对比 `JwtAuthFilter`——它挂了必须拒绝（fail-closed），因为那是安全问题。",
        },
        {
            "title": "为什么阈值放在配置里",
            "text": "`upload-per-minute`、`agent-per-minute`、`agent-per-day` 都在 `AppProperties`。"
            "演示时调大、上线时调小，不用改代码重新打包。",
        },
    ],
    "issues": [
        {
            "title": "固定窗口的临界突刺",
            "text": "现象：窗口边界前后可以打满两倍额度。原因：计数按自然分钟重置，不滑动。"
                    "代价：短时压力是阈值的 2 倍。解法：换成滑动窗口（Redis ZSet 存时间戳）"
                    "或令牌桶；不过对当前规模没必要。",
        },
        {
            "title": "Redis 不可用时完全没有限流",
            "text": "现象：`try/catch` 里失败就放行。原因：fail-open 的选择。代价：Redis 挂的那段时间，"
                    "限流形同虚设。解法：加一个本地兜底计数器（`AtomicInteger` + 时间戳），"
                    "Redis 不可用时按实例本地限流——精度差但比没有强。",
        },
        {
            "title": "没有按接口分级",
            "text": "现象：上传和 Agent 各自一个阈值，但「批量上传 50 个文件」算 1 次还是 50 次？"
                    "现在算 1 次请求，于是一次批量能塞 50 份简历，绕过了限流意图。"
                    "原因：限流打在请求层，不是「处理条数」层。解法：批量接口按文件数加权计数。",
        },
        {
            "title": "没告诉客户端什么时候能重试",
            "text": "现象：429 只返回一句话，没有 `Retry-After`。原因：固定窗口的剩余时间没算。"
                    "代价：前端只能让用户「过会儿再试」。解法：返回 `Retry-After: 剩余秒数`，"
                    "前端做倒计时按钮。",
        },
    ],
})


# ============================================================ 10 缓存
DOCS.append({
    "title": "缓存模块",
    "subtitle": "八个小类，六种用法，一个原则：Redis 里没有唯一数据",
    "what": [
        "Redis 在这个项目里不是「数据库的缓存层」这么简单。它承担四类职责：**读缓存**（状态、画像、语义分）、"
        "**排序结构**（排行榜 ZSet）、**原子运算**（限流计数、分布式锁）、**临时会话**（Agent 对话）。",

        "八个小类各管一件事，加起来不到 500 行。它们共同的约束只有一条：**任何一份数据丢了，系统都必须还能跑**。"
        "所以每个写操作都包着 try/catch，失败只记 warn。",
    ],
    "parts": [
        ("RedisKeys", "所有 key 的命名与 TTL 约定，集中在一个文件", "其余七个类"),
        ("RedisLock", "SETNX + 过期 + Lua 安全解锁", "两个 Consumer"),
        ("BoardCache", "岗位排行榜：ZSet 存 `简历id → 综合分`", "MatchConsumer、ApplicationService"),
        ("ResumeStatusCache", "解析状态 Hash，24h；画像 JSON，1h", "ResumeService、两个 Consumer"),
        ("SemanticScoreCache", "语义分缓存，key 带 prompt 版本，7d", "MatchConsumer"),
        ("ConversationStore", "Agent 对话历史 List，30min", "AgentLoop"),
        ("UploadRateLimiter", "上传计数，1min", "ResumeService"),
        ("AgentRateLimiter", "Agent 分钟 + 日双计数", "AgentController"),
    ],
    "how": [
        {
            "title": "全部 key 都在一张表里，且全部有 TTL",
            "text": "命名规范是 `业务:对象:标识`。没有永不过期的键——这是硬约定，因为「忘了设过期」是 Redis 最常见的内存泄漏原因。",
            "table": (
                ("Key", "结构", "TTL", "存什么"),
                [
                    ("resume:status:{id}", "Hash", "24h", "status / errorMsg / candidateName"),
                    ("resume:profile:{id}", "String", "1h", "parsed_json 原文"),
                    ("resume:lock:{id}", "String", "120s", "解析幂等锁，value 是随机 token"),
                    ("match:lock:{id}", "String", "120s", "打分幂等锁"),
                    ("match:semantic:{rid}:{jid}", "String", "7d", "语义分 + 理由 + promptVersion"),
                    ("board:{jobId}", "ZSet", "10min", "member=简历id，score=综合分"),
                    ("ratelimit:upload:{user}", "String", "1min", "计数"),
                    ("ratelimit:agent:min/day:{user}", "String", "1min / 1d", "计数"),
                    ("agent:conv:{convId}", "List", "30min", "问答文本对"),
                ],
                (6.6, 2.4, 2.6, 6.6),
            ),
        },
        {
            "title": "锁：SETNX 抢，Lua 放",
            "text": "加锁是 `SET key token NX EX 120`（Spring 的 `setIfAbsent(key, token, ttl)`），"
                    "解锁必须校验 token——否则「A 的锁过期了、B 拿到锁，A 处理完把 B 的锁删了」。"
                    "校验和删除要在 Lua 里原子完成。",
            "code": r"""
-- unlock.lua：只有 value 还是我的 token 才删
if redis.call('get', KEYS[1]) == ARGV[1] then
  return redis.call('del', KEYS[1])
else
  return 0
end
""",
        },
        {
            "title": "排行榜：ZSet 的三种操作",
            "text": "`ZADD` 写入或改分（同一个 member 会覆盖并自动重排）、`ZREVRANGE` 取前 N、"
                    "`ZREM` 摘除。改一个人的分数不需要「先删再插」。",
            "code": r"""
redis.opsForZSet().add("board:" + jobId, String.valueOf(resumeId), score);   // 写
redis.opsForZSet().reverseRange("board:" + jobId, 0, n - 1);                 // 取前 n
redis.opsForZSet().remove("board:" + jobId, String.valueOf(resumeId));       // 摘掉
""",
        },
        {
            "title": "状态缓存：用 Hash 而不是 String",
            "text": "状态、错误信息、姓名是三个字段，Hash 能只取其中一个（`HMGET`），"
                    "也能整体取（`HGETALL`）。如果存成一个 JSON 字符串，每次都要反序列化整个对象。",
        },
        {
            "title": "读路径：先缓存，未命中查库并回填",
            "text": "`status()` 的典型写法。注意回填时也要设 TTL，否则一次未命中就会写进一个永不过期的键。",
            "code": r"""
var cached = statusCache.get(id);
if (cached.isPresent()) return toView(cached.get());
Resume r = require(id);            // 查库
refreshCache(r);                   // 回填（内部带 TTL）
return toView(r);
""",
        },
        {
            "title": "写路径：更新数据库后「删缓存」而不是「改缓存」",
            "text": "`match` 完成后先写库、再 `boardCache.update`；`resetForScoring` 时先 `remove`。"
                    "删除比更新安全——更新可能写进一个「并发读出来的旧值」，删除最多让下一次读回源。",
        },
    ],
    "why": [
        {
            "title": "为什么不用本地 Map",
            "text": "三个理由，缺一不可：**多实例**（本地 Map 各存各的，A 实例写的 B 实例看不到）、"
                    "**TTL**（本地要自己写清理，忘了就是内存泄漏）、**原子性**（`INCR` 和 `SETNX` 是 Redis 单线程"
                    "保证的，本地要靠 `synchronized`，多实例还是没用）。",
        },
        {
            "title": "为什么 ZSet 而不是 Hash 或 List",
            "text": "Hash 无序，取前 10 名要把所有人读出来在内存里排；List 有序但改中间某个人的分数要"
                    "先找到他（O(N)）、删掉、再插到正确位置（O(N)）。ZSet 内部是「跳表 + 哈希表」，"
                    "改分和取前 N 都是 O(log N)，两个需求都满足。",
        },
        {
            "title": "为什么每个 key 都要 TTL",
            "text": "Redis 是内存数据库，没有 TTL 的键会一直涨到 maxmemory，然后开始淘汰——"
                    "淘汰是随机的，可能把正在用的热数据踢掉。给每个键设过期，等于给它一个「最坏情况下的"
                    "自动清理」。即使业务上忘了删，也不会永久占着。",
        },
        {
            "title": "为什么排行榜只存 id 和分数",
            "text": "ZSet 的 member 只能是字符串，存不了姓名、学历、技能。而且**不该存**——"
                    "这些字段会变（简历重解析、改名），一旦存进 ZSet 就要维护两份数据的一致性。"
                    "只存「谁排第几」，其余回 MySQL 查，职责清晰。",
        },
    ],
    "issues": [
        {
            "title": "排行榜与 MySQL 会短暂不一致",
            "text": "现象：`match` 先写库、再 ZADD。两步之间如果有人读 `top`，会看到旧分数；"
                    "如果 ZADD 失败，排行榜会一直缺这个人（直到 10 分钟过期后重建）。"
                    "原因：双写没有事务。代价：TOP N 偶尔少人或多算旧分。"
                    "解法：接受它（看板主路径走 MySQL），或者把 ZADD 失败记一条待修复队列。",
        },
        {
            "title": "缓存击穿：热点岗位过期瞬间全打到 MySQL",
            "text": "现象：`board:{jobId}` 10 分钟过期，过期那一刻如果多个请求同时来，会并发重建。"
                    "原因：没有互斥重建。代价：数据库瞬时压力。解法：重建时加一把短锁，"
                    "或者用「逻辑过期」（value 里带过期时间，过期后异步刷新，读仍返回旧值）。",
        },
        {
            "title": "没有统一的序列化约定",
            "text": "现象：有的地方存 JSON 字符串（画像、语义分），有的存 Hash 字段（状态），"
                    "有的存纯数字（计数）。原因：各自实现。代价：排查时要记住每种 key 的形态。"
                    "解法：在 `RedisKeys` 的注释里写清每个 key 的结构与序列化方式（现在已经部分写了）。",
        },
        {
            "title": "缓存的「旧值」没有版本标记",
            "text": "现象：简历重解析后，`resume:profile` 会被覆盖，但如果覆盖失败，1 小时内读到的是旧画像。"
                    "原因：没有用画像哈希做缓存键的一部分。代价：打分用到旧画像。"
                    "解法：key 里带上 `parsed_json` 的短哈希，或者干脆不缓存画像（它只在解析完成时读一次）。",
        },
    ],
})


# ============================================================ 11 数据模型
DOCS.append({
    "title": "数据模型",
    "subtitle": "七张表、五个唯一键，以及为什么 JSON 字段没建索引",
    "what": [
        "七张表覆盖全部业务：`job` 岗位、`resume` 简历、`job_application` 投递、"
        "`hiring_decision` 决策、`resume_embedding` 向量、`ai_call_log` 调用流水、`sys_user` 用户。",

        "设计上有三个明确选择：**状态用字符串不用枚举数字**（可读性优先）、**技能用 JSON 数组不用关联表**"
        "（查询简单优先）、**唯一约束放在数据库而不是只靠代码**（并发正确性优先）。",
    ],
    "parts": [
        ("job", "岗位：标题、JD、学历/年限要求、必备与加分技能、状态", "JobService"),
        ("resume", "简历：文件信息、哈希、状态、画像、原文、联系方式", "ResumeService"),
        ("job_application", "投递：分数三项、状态、命中/缺失技能、理由", "ApplicationService"),
        ("hiring_decision", "决策：一条投递一条记录，HIRED / REJECTED", "DecisionController"),
        ("resume_embedding", "向量缓存：(resume_id, model) 唯一，带 source_hash", "EmbeddingService"),
        ("ai_call_log", "每次 LLM 调用一行：task、token、耗时、是否缓存、成功与否", "两个 Consumer"),
        ("sys_user", "用户：用户名、BCrypt 哈希、token_version", "AuthService"),
    ],
    "how": [
        {
            "title": "五个唯一键，各挡一种重复",
            "text": "这四个（加用户名）是系统里所有「不会重复」的保证。应用层的预查只是优化，"
                    "真正兜底的是它们。",
            "table": (
                ("唯一键", "表", "挡什么重复"),
                [
                    ("uk_file_hash (file_hash)", "resume", "同一份文件被上传两次"),
                    ("uk_job_resume (job_id, resume_id)", "job_application", "同一个人投同一个岗位两次"),
                    ("uk_application (application_id)", "hiring_decision", "一条投递被标两次决策"),
                    ("uk_resume_model (resume_id, model)", "resume_embedding", "同一份简历同一模型算两次向量"),
                    ("uk_username (username)", "sys_user", "用户名重复"),
                ],
                (7.2, 4.4, 6.6),
            ),
        },
        {
            "title": "JSON 字段：技能、画像、命中技能",
            "text": "`must_skills` / `plus_skills` / `hit_skills` / `miss_skills` 都是 JSON 数组，"
                    "`parsed_json` 是完整画像。Java 侧统一用 `Json.toStringList` 读写。",
            "code": r"""
-- 直接在 JSON 里取学历做筛选（不需要额外列）
JSON_UNQUOTE(JSON_EXTRACT(r.parsed_json, '$.education.degree'))
-- 排序年限时要做类型转换，否则按字符串比
CAST(JSON_EXTRACT(r.parsed_json, '$.total_years') AS DECIMAL(5,1))
""",
        },
        {
            "title": "状态用字符串，不用 0/1/2",
            "text": "`resume.status` 存 `PENDING / PARSING / EXTRACTED / FAILED`，"
                    "`job_application.status` 存 `WAITING / SCORING / SCORED / FAILED`。"
                    "Java 侧用 `ResumeStatus` / `ApplicationStatus` 常量对齐。",
            "code": r"""
-- 排查时直接可读，不用对着数字猜
SELECT id, status, error_msg FROM resume WHERE status = 'FAILED';
""",
        },
        {
            "title": "为什么没有外键",
            "text": "`job_application.job_id` 和 `resume_id` 都没有 `FOREIGN KEY`。"
                    "原因：插入性能、分库分表的灵活性、以及「不想因为删一条简历而级联删掉历史投递」。"
                    "代价：可能出现悬空引用（见第 5 章问题 6）。",
        },
        {
            "title": "字符集与长文本",
            "text": "全库 `utf8mb4`（支持 emoji 和生僻字）。`raw_text` 用 `LONGTEXT`，"
                    "`parsed_json` 用 `JSON` 类型（MySQL 8 原生，支持 JSON 函数和部分校验）。",
        },
    ],
    "why": [
        {
            "title": "为什么技能用 JSON，不用 job_skill 关联表",
            "text": "关联表是「标准答案」——能索引、能统计「哪些技能最常被要求」、能约束。"
                    "但这个项目的技能只用于两处：算分时求交集、传给 LLM。**从不按技能查岗位**。"
                    "为两个内存操作建一张表 + 一次 JOIN，不划算。代价是「按技能搜岗位」这种需求做不了，"
                    "真要做的时候再拆表。",
        },
        {
            "title": "为什么画像用 JSON 而不是拆成列",
            "text": "画像字段会随 prompt 版本变——这一版有 `total_years`，下一版可能加 `projects`。"
                    "拆成列意味着每改一次 prompt 就要写一次 DDL 迁移。存 JSON 让「结构演进」变成"
                    "「应用层的事」。代价是不能直接对任意字段建索引，只能靠生成列或函数索引。",
        },
        {
            "title": "为什么状态用字符串而非 tinyint",
            "text": "存储上 tinyint 更省（1 字节 vs 十几个字节），但省这点空间毫无意义——"
                    "几万行数据。字符串的可读性收益是实打实的：排查时 `WHERE status='FAILED'` 一眼就懂，"
                    "不用翻注释；新人也看得明白。",
        },
        {
            "title": "为什么 ai_call_log 把失败和缓存命中都记一行",
            "text": "如果只记成功，成功率的分母就是错的（失败的根本不在表里），缓存命中率也永远算成 100%。"
                    "所以：成功记 `success=1`，失败记 `success=0 + error_code`，缓存命中记 `cache_hit=1 + tokens=0`。"
                    "这三种行加起来，才能算出真实的成本与命中率。",
        },
    ],
    "issues": [
        {
            "title": "JSON 字段无法直接索引，筛选会全表扫",
            "text": "现象：按学历筛选看板时，SQL 里用 `JSON_EXTRACT` 取 `education.degree`，无法走索引。"
                    "原因：函数索引在 MySQL 8 可以用，但没建。代价：候选人上千后筛选变慢。"
                    "解法：给 `degree` 和 `total_years` 建生成列（`GENERATED ALWAYS AS (...) STORED`）"
                    "并加索引，或者干脆把这两个高频字段冗余成普通列。",
        },
        {
            "title": "没有软删，删了就真没了",
            "text": "现象：所有表都没有 `deleted_at`。原因：当前没有删除接口（岗位只能关闭）。"
                    "代价：真要删只能物理删，历史投递会悬空。解法：统一加 `deleted_at`，"
                    "查询层用 MyBatis-Plus 的逻辑删除插件自动过滤。",
        },
        {
            "title": "raw_text 和 parsed_json 让单行变得很宽",
            "text": "现象：一份简历的 `raw_text` 5–15KB，`parsed_json` 2–5KB，单行可能 20KB。"
                    "原因：都塞在主表。代价：`SELECT *` 很重（现在列表查询已显式列名规避）。"
                    "解法：拆到 `resume_content` 扩展表，主表只留摘要字段。",
        },
        {
            "title": "时间字段没有统一时区约定",
            "text": "现象：`created_at` 用 `DATETIME` + 应用层 `LocalDateTime.now()`，"
                    "容器时区如果没配就是 UTC，展示会差 8 小时。原因：没在 schema 里统一。"
                    "代价：部署到不同时区的机器会出现「时间对不上」。解法：统一存 UTC，"
                    "展示层转本地；或者 compose 里固定 `TZ=Asia/Shanghai`。",
        },
    ],
})


# ============================================================ 12 观测与运维
DOCS.append({
    "title": "观测与运维支撑",
    "subtitle": "流水表、版本校验、健康检查——出问题时靠什么定位",
    "what": [
        "这个模块不产生业务价值，但决定「出问题时能不能查出来」。三样东西："
        "**调用流水**（`ai_call_log`，每次 LLM 一行）、**聚合接口**（`/api/stats/ai`）、"
        "**启动自检**（`AiVersionCheck` 比对 prompt 版本）。",

        "再加上对账任务（第 2 章）和 `/health`，构成了这个项目全部的运维手段。没有指标、没有链路追踪、"
        "没有告警——这是它作为一个作品集的边界，也是真实项目里第一个该补的地方。",
    ],
    "parts": [
        ("ai_call_log 表", "每次 LLM 调用一行：task、model、promptVersion、tokens、costMs、cacheHit、success", "两个 Consumer 写入"),
        ("AiStatsService", "按天聚合：总次数、抽取/匹配次数、缓存命中率、token、平均耗时、费用", "StatsController"),
        ("StatsController", "`GET /api/stats/ai?days=30`", "直接访问（前端暂无入口）"),
        ("AiVersionCheck", "启动时调 `/health`，比对 Java 与 Python 的 prompt 版本", "ApplicationRunner"),
        ("/health", "AI 服务自报：模型、两个 prompt 版本、embedding 是否可用", "Java 启动、EmbeddingService"),
    ],
    "how": [
        {
            "title": "流水：三种行，覆盖全部调用",
            "text": "成功、失败、缓存命中各记一行。字段设计让「成本」和「命中率」都能直接算出来。",
            "table": (
                ("场景", "success", "cache_hit", "tokens", "error_code"),
                [
                    ("抽取成功", "1", "0", "实际值", "null"),
                    ("抽取失败", "0", "0", "0", "2001/2002/2003"),
                    ("匹配成功（真实调用）", "1", "0", "实际值", "null"),
                    ("匹配命中缓存", "1", "1", "0", "null"),
                    ("匹配失败", "0", "0", "0", "错误码"),
                ],
                (6.2, 2.6, 2.8, 3.0, 3.6),
            ),
        },
        {
            "title": "写流水绝不影响业务",
            "text": "`saveQuietly` 包一层 try/catch，写失败只 warn。因为流水是观测数据，不是业务数据——"
                    "不能因为「记日志的表写不进去」导致简历解析失败。",
            "code": r"""
private void saveQuietly(AiCallLog row) {
    try { aiCallLogMapper.insert(row); }
    catch (Exception e) { log.warn("写 AI 调用流水失败 task={} err={}", row.getTask(), e.getMessage()); }
}
""",
        },
        {
            "title": "聚合：一条 SQL 出十几个数",
            "text": "`selectTaskStats(days)` 用 `COUNT / SUM / AVG` 一次算完，按 task 分组。"
                    "费用在 Java 里按单价折算，单价来自配置（元/百万 token）。",
            "code": r"""
SELECT task,
       COUNT(*)                                          AS calls,
       SUM(CASE WHEN cache_hit = 1 THEN 1 ELSE 0 END)     AS cache_hits,
       SUM(prompt_tokens)                                AS prompt_tokens,
       SUM(completion_tokens)                            AS completion_tokens,
       AVG(cost_ms)                                      AS avg_cost_ms
FROM ai_call_log
WHERE created_at >= DATE_SUB(NOW(), INTERVAL #{days} DAY)
GROUP BY task
""",
        },
        {
            "title": "启动自检：版本不一致只告警，不阻止启动",
            "text": "`AiVersionCheck` 是 `ApplicationRunner`，启动时调一次 `/health`。"
                    "AI 服务通常比后端起得慢，所以连不上只记 info；版本不一致记 warn——"
                    "因为后果只是「缓存永远不命中」，不影响正确性。",
            "code": r"""
if (!Objects.equals(local, info.matchPromptVersion())) {
    log.warn("prompt 版本不一致：本地={}，AI 服务={}。语义分缓存将持续未命中 ...");
}
""",
        },
        {
            "title": "`/health` 是给机器看的，不是给负载均衡看的",
            "text": "返回里有 `embeddingAvailable` 和两个 prompt 版本——这些不是「健康」信息，"
                    "是「能力信息」。Java 侧靠它决定「要不要走向量」和「缓存 key 用哪个版本」。",
            "code": r"""
{ "code": 0, "data": {
    "status": "UP", "model": "deepseek-chat",
    "extractPromptVersion": "v1", "matchPromptVersion": "v1",
    "embeddingAvailable": false, "embeddingModel": "none" } }
""",
        },
        {
            "title": "一条简历卡住时，按这个顺序查",
            "text": "运维手册级别的排查路径，比任何文档都实用。",
            "bullets": [
                "`SELECT status, error_msg FROM resume WHERE id=?` —— 看停在哪一步、有没有错误信息",
                "日志 grep `resumeId=?` —— 看有没有 `幂等锁拦截`、`抽取失败（终止）`",
                "`SELECT * FROM ai_call_log WHERE resume_id=? ORDER BY id DESC` —— 看 LLM 到底调没调、报了什么码",
                "`GET /health` —— AI 服务活着吗、版本对得上吗",
                "`redis-cli GET resume:lock:{id}` —— 锁还在吗（还在说明有线程占着，或者进程崩了没释放）",
                "`docker logs rs-mq-broker | grep <resumeId>` —— 消息到底发出来没有",
            ],
        },
    ],
    "why": [
        {
            "title": "为什么要自己记流水，不靠日志",
            "text": "日志是「事件流」，查询要靠 grep，且不好聚合；流水表是「结构化数据」，"
                    "能 `SUM`、能 `GROUP BY`、能算命中率。README 里那些「抽取耗时 P50」「单份成本」"
                    "必须能从系统里查出来，而不是从日志里手抄——这是记流水的初衷。",
        },
        {
            "title": "为什么费用在 Java 算，不在 Python 算",
            "text": "Python 只返回 token 数，不关心单价——换模型、换供应商、调价，都不该改 Python。"
                    "单价放在 `AppProperties` 里，改价只改两个数字。这也让「历史流水的成本」可以用新单价重算。",
        },
        {
            "title": "为什么版本校验值得单开一个类",
            "text": "版本不一致不会报错，只会让语义分缓存永远未命中——表现为「缓存明明写了却不生效」，"
                    "极难排查。用一次启动告警换掉一个静默故障，是典型的「小成本防大坑」。",
        },
        {
            "title": "为什么流水表不记录「谁触发的」",
            "text": "现在的 `ai_call_log` 有 task、resume_id、job_id、application_id，但没有触发来源"
                    "（是用户上传、对账补投、还是重试）。这是设计缺口——排查「为什么同一份简历解析了三次」时，"
                    "分不清是用户点了三次还是系统重投了三次。",
        },
    ],
    "issues": [
        {
            "title": "没有指标暴露，监控无从接",
            "text": "现象：所有数字都存在 MySQL 里，Prometheus 抓不到。原因：没接 Micrometer。"
                    "代价：无法做「耗时 P99 突增告警」「失败率告警」。解法：接 `micrometer-registry-prometheus`，"
                    "把解析耗时、打分耗时、失败计数做成 Counter/Timer。",
        },
        {
            "title": "没有 traceId，跨服务串不起来",
            "text": "现象：Java 的日志里有 `msgId`（MQ 的），Python 的日志里只有自己的请求；"
                    "两边的日志无法按一个 id 关联。原因：没有传递 trace id。"
                    "代价：查「这次抽取为什么慢」要分别翻两个服务的日志。"
                    "解法：Java 生成 traceId 放进 HTTP header，Python 打进日志；消息体里的 `messageId` 正好可以复用。",
        },
        {
            "title": "统计接口前端没有入口",
            "text": "现象：`/api/stats/ai` 只能用 curl 查。原因：做的时候只为了「README 的数字有出处」。"
                    "代价：这个能力对 HR 不可见。解法：后台加一个「AI 用量」页，或者至少在看板角落显示今日成本。",
        },
        {
            "title": "单价硬编码在配置里，历史成本会漂移",
            "text": "现象：`price-prompt-per-million: 2.0`，改价后重算历史流水，成本会变。"
                    "原因：单价没有随流水快照。代价：财务报表口径不稳。解法：流水里加一列 `cost_yuan`，"
                    "写入时按当时单价算好存下，聚合时直接 `SUM`。",
        },
    ],
})


# ============================================================ 13 AI 服务
DOCS.append({
    "title": "AI 服务",
    "subtitle": "四个端点、一个原则：只碰模型，不碰数据库",
    "what": [
        "FastAPI 服务，900 行，四个端点：`/extract`（PDF → 画像）、`/match`（画像 + 岗位 → 语义分）、"
        "`/embed`（文本 → 向量）、`/chat`（跑一轮带工具的对话）。",

        "它的定位极窄：**不做业务判断、不碰数据库、不管状态流转**。所有「这个简历该不该判失败」"
        "「这个分怎么合并」都在 Java 侧。它只负责「把模型的能力包成一个稳定的 HTTP 接口」。",

        "这样做的好处是：换模型供应商只改这一层；Java 侧的错误处理、重试、状态机完全不用动。",
    ],
    "parts": [
        ("main.py", "四个端点 + 统一响应 + 错误码映射 + 入参校验", "Java 的 AiClient"),
        ("llm.py", "LLM 工厂：temperature=0、超时、schema 校验重试", "三个 chain"),
        ("extract_chain.py", "抽取 prompt + structured output", "/extract"),
        ("match_chain.py", "语义分 prompt（五档口径 + 锚点）", "/match"),
        ("chat_chain.py", "单轮对话 + 工具绑定", "/chat"),
        ("embedding.py", "向量化客户端，未配置时抛「不可用」而非「失败」", "/embed"),
        ("pdf_reader.py", "pdfplumber 抽文本 + 乱码判定 + 最小长度", "/extract"),
        ("skill_alias.py", "技能名归一化词表", "match / 抽取后处理"),
        ("schemas.py", "Pydantic 模型：ResumeProfile、MatchResult、ChatRequest…", "全部端点"),
    ],
    "how": [
        {
            "title": "统一的响应形状，和 Java 侧一套约定",
            "text": "所有端点都返回 `{code, message, data}`。`code=0` 是成功，非 0 是业务失败——"
                    "注意这里用 HTTP 200 返回业务失败，让 Java 侧的 `AiClient` 统一解析，"
                    "而不是去分辨 4xx/5xx。",
            "table": (
                ("错误码", "含义", "Java 侧怎么处理"),
                [
                    ("2001", "PDF 无文本层（扫描件/乱码）", "不重试，直接判 FAILED"),
                    ("2002", "LLM 调用失败（超时、限流、额度）", "可重试，按次数退避"),
                    ("2003", "结构化输出不合规（重试 2 次仍失败）", "不重试，判 FAILED"),
                    ("2004", "向量化服务未配置", "不是失败：降级到本地相似度"),
                    ("1001", "入参不合法（空文件、超 10MB、非 PDF）", "不重试，判 FAILED"),
                ],
                (2.4, 9.2, 6.8),
            ),
        },
        {
            "title": "`/extract`：五步，两道截断",
            "text": "校验（空/大小/文件头）→ pdfplumber 抽全文 → 乱码判定 → **截断到 8000 字** → "
                    "LLM 抽画像。注意截断只作用于「送模型的文本」，落库的 `rawText` 是全文。",
            "code": r"""
content = await file.read()
if not content.startswith(b"%PDF"): return fail(1001, "文件不是有效的 PDF")
raw_text, page_count = extract_text(content)          # 无文本层抛 NoTextLayerError → 2001
model_text = raw_text[: settings.MAX_TEXT_CHARS]      # 8000 字，只截模型输入
profile, tokens, llm_ms = extract_profile(model_text)
return ok({"rawText": raw_text, "profile": profile.model_dump(), ...})
""",
        },
        {
            "title": "`/match`：把「岗位 + 候选人 + 参照」拼成一段 prompt",
            "text": "输入是 `jd_text`、`must_skills`、`plus_skills`、`profile`、`examples`。"
                    "输出只有两个字段：`semanticScore`（0–100）和 `reason`（一句话理由）。",
            "code": r"""
if not (req.jd_text or "").strip() and not req.must_skills:
    return fail(1001, "岗位缺少 JD 文本与必备技能，无法评估")
result, tokens, llm_ms = match_profile(req)     # 五档口径 + 锚点段落
return ok({"semanticScore": result.semantic_score, "reason": result.reason, ...})
""",
        },
        {
            "title": "`/embed`：批量，但有上限",
            "text": "一次最多 64 条，每条截断 2000 字，空串替换成「空」（空串会被接口直接拒绝）。"
                    "返回顺序按 `index` 排序，保证和入参一致。",
        },
        {
            "title": "`/chat`：只跑一轮，循环不在这里",
            "text": "`bind_tools(tools, tool_choice=\"required\")` 用于首轮强制。"
                    "返回 `finishReason=tool_calls|stop`，Java 侧据此决定「继续执行工具」还是「这是最终答案」。",
            "code": r"""
if req.tools:
    llm = llm.bind_tools(lc_tools, tool_choice="required") if req.force_tool else llm.bind_tools(lc_tools)
msg = llm.invoke(_to_lc_messages(req.messages))
tool_calls = [{"id":..., "name":..., "arguments":...} for tc in msg.tool_calls]
finish = "tool_calls" if tool_calls else "stop"
""",
        },
        {
            "title": "`llm.py`：三个关键参数",
            "text": "`temperature=0`（尽量确定）、`max_retries=0`（不在这里重试）、"
                    "`with_structured_output(schema, method=\"json_mode\")` + 自己实现 2 次 schema 重试。",
            "code": r"""
llm = ChatOpenAI(model=..., temperature=0, timeout=60, max_retries=0)
structured = llm.with_structured_output(schema, method="json_mode")
for attempt in range(2):
    try:
        return structured.invoke(messages)
    except Exception:
        messages.append(HumanMessage("上次输出不符合 schema，请只输出 JSON ..."))
raise SchemaViolation(...)
""",
        },
        {
            "title": "`pdf_reader.py`：乱码判定 + 最小长度",
            "text": "除了「有没有文本」，还要判「文本是不是乱码」——可读字符（字母数字 + 中文）"
                    "占比低于 25%，说明抽出来的是乱码，不硬喂给模型。长度少于 60 字也算无文本层。",
            "code": r"""
readable = sum(1 for ch in text if ch.isalnum() or "\u4e00" <= ch <= "\u9fff")
if readable / max(len(text), 1) < 0.25:
    raise NoTextLayerError("PDF 文本层无法识别（疑似乱码或扫描件）")
if len(text) < settings.MIN_TEXT_CHARS:      # 60
    raise NoTextLayerError("未检测到文本层")
""",
        },
        {
            "title": "`skill_alias.py`：查表 + 去括号，不猜",
            "text": "归一化先查别名表（小写 key），再比对标准写法（大小写不敏感），最后去掉括号补充说明重试。"
                    "表里没有的词**保留原文**，不乱猜——「K8s」不在表里就还是「K8s」，不会被错误地映射成别的。",
        },
    ],
    "why": [
        {
            "title": "为什么 `max_retries=0`",
            "text": "OpenAI SDK 自带重试，LLM 层又实现了 schema 重试，两层叠加会把最坏延迟放大到 "
                    "60s × 3 × 2 = 360 秒。而 Java 侧的 `read-timeout` 只有 90 秒——重试还没跑完，"
                    "调用方已经超时了，等于白重试还占着连接。所以只在「schema 不合规」这一种情况重试，"
                    "网络错误交给上层。",
        },
        {
            "title": "为什么用 `json_mode` 而不是 `json_schema`",
            "text": "`json_schema` 是更严格的结构化输出（模型保证符合给定 JSON Schema），但 DeepSeek "
                    "当时只支持 `json_mode`（保证是合法 JSON，不保证字段）。所以这里是「json_mode + "
                    "Pydantic 校验 + 失败重试」的组合拳，用应用层补上模型能力的缺口。",
        },
        {
            "title": "为什么 AI 服务绝不碰数据库",
            "text": "三个好处：**职责单一**（它只对「文本进、结构出」负责，不关心数据从哪来）、"
                    "**可替换**（换模型/换供应商只改这一层）、**安全**（它拿不到数据库密码，"
                    "即使被 prompt 注入也偷不走数据）。代价是 Java 侧要传完整上下文（画像、JD、技能、锚点），"
                    "请求体偏大——但这是值得的。",
        },
        {
            "title": "为什么返回 `rawText` 全文",
            "text": "Java 要落库给 HR 看原文（画像有损，细节会丢）。如果 Python 只返回画像，"
                    "Java 就得自己再解析一遍 PDF——重复劳动，且两边解析结果可能不一致。"
                    "「谁读的谁负责返回」更合理。",
        },
        {
            "title": "为什么 2004 不算失败",
            "text": "「没配向量化」和「向量化调用失败」是两件事。前者是环境选择（大部分开发环境不会配），"
                    "应该降级；后者是故障，应该重试或告警。用一个专门的码区分，Java 侧才能做出正确反应："
                    "2004 → 走本地相似度，2002 → 重试。",
        },
    ],
    "issues": [
        {
            "title": "8000 字截断会切掉长简历的后半段",
            "text": "现象：`MAX_TEXT_CHARS=8000`，一份 6 页的详细简历可能 12000 字，后面两页（往往是最新的经历）"
                    "被切掉。原因：控制 token 成本。代价：模型看不到完整经历，语义分偏低。"
                    "解法：按「教育 + 最近两段经历 + 技能」做结构化截取，而不是从头截；"
                    "或者分段摘要后再合并。",
        },
        {
            "title": "`async def` 里做同步阻塞调用",
            "text": "现象：`/extract` 和 `/match` 声明为 `async def`，但内部 `pdfplumber` 解析和 "
                    "`llm.invoke` 都是同步阻塞的，会卡住整个事件循环——并发两个请求时，第二个要等第一个跑完。"
                    "原因：写法不一致（`/embed`、`/chat` 用的是普通 `def`，FastAPI 会丢线程池）。"
                    "代价：并发能力接近 1。解法：改成普通 `def`，或者用 `run_in_threadpool` 包住阻塞调用。",
        },
        {
            "title": "没有流式输出，Agent 只能等完整回答",
            "text": "现象：`/chat` 一次性返回，前端要等 10–20 秒才看到第一个字。原因：没用 SSE/stream。"
                    "代价：交互体感差，用户不知道是不是卡了。解法：加 `stream=true`，"
                    "Java 侧用 `SseEmitter` 转发——但工具调用的流式处理会复杂不少。",
        },
        {
            "title": "简历原文直接发给第三方 LLM",
            "text": "现象：`raw_text` 里可能有身份证号、住址、家庭成员等隐私信息，全部进了 prompt。"
                    "原因：没做脱敏。代价：合规风险（个人信息保护法）。"
                    "解法：抽取前用正则打码（身份证、手机号、银行卡），或者用本地模型。",
        },
        {
            "title": "prompt 版本靠常量，没有变更记录",
            "text": "现象：`PROMPT_VERSION = \"v1\"` 是个手改的字符串，改了 prompt 忘了改版本，"
                    "缓存就不会失效。原因：没做成「prompt 文件 + 内容哈希」。"
                    "代价：悄悄用旧缓存。解法：用 prompt 模板内容的哈希前 8 位做版本号，改一个字自动变。",
        },
        {
            "title": "单进程 uvicorn，没有并发与限流",
            "text": "现象：`Dockerfile` 里是一个 uvicorn 进程，没有 worker；也没有任何请求级限流。"
                    "原因：默认配置。代价：Java 侧 2 个消费线程并发调用时，Python 侧串行处理，"
                    "实际吞吐被压到 1。解法：`--workers 2`（注意每个 worker 独立加载模型客户端），"
                    "或者按上面的线程池方案实现真正的并发。",
        },
    ],
})


# ============================================================ 14 前端对接
DOCS.append({
    "title": "前端对接",
    "subtitle": "页面怎么实现不在这章，这里只讲「前端和后端/ AI 之间怎么说话」",
    "what": [
        "前端是 Vue 3 + Element Plus，七个页面：登录、岗位管理、简历库、候选人看板、投递详情、"
        "Agent 对话、官网投递。这章不讲这些页面怎么排版、用什么组件，只讲三件事："
        "**请求怎么发**、**数据长什么样**、**状态怎么处理**。",

        "契约的核心是一层 axios 封装：统一 baseURL、统一带 token、统一解包 `{code,message,data}`、"
        "统一处理 401。页面代码只调 `jobApi.list()` 这类方法，不直接碰 axios。",
    ],
    "parts": [
        ("api/index.js", "唯一的请求出口：拦截器 + 六组接口方法", "全部页面"),
        ("utils/auth.js", "token 与用户名的本地存取", "拦截器、登录页"),
        ("router/index.js", "路由守卫：非 public 页面无 token 直接跳登录", "App"),
        ("七个 .vue 页面", "只负责渲染与交互，不含业务规则", "用户"),
    ],
    "how": [
        {
            "title": "请求层：三个拦截动作",
            "text": "请求拦截带 token；响应拦截解包（`code != 0` 直接 reject 并弹提示）；"
                    "错误拦截里专门处理 401——清本地登录态，整页跳转。",
            "code": r"""
http.interceptors.request.use((config) => {
  const token = getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

http.interceptors.response.use(
  (resp) => {
    const body = resp.data
    if (body.code !== 0) { ElMessage.error(body.message); return Promise.reject(...) }
    return body.data            // 页面拿到的直接是 data，不用每次 .data.data
  },
  (error) => {
    if (error.response?.status === 401) { clearAuth(); location.href = '/login?redirect=...' }
    ...
  })
""",
        },
        {
            "title": "接口清单：六组，按页面族划分",
            "text": "前端的接口方法和后端的 Controller 一一对应，没有「前端拼 URL」的情况。",
            "table": (
                ("组", "方法", "对应后端"),
                [
                    ("authApi", "login / me / changePassword", "AuthController"),
                    ("jobApi", "list / detail / create / update / updateStatus / board / top", "JobController"),
                    ("resumeApi", "list / detail / status / retry / upload / batchUpload", "ResumeController"),
                    ("applicationApi", "apply / detail", "ApplicationController"),
                    ("agentApi", "query", "AgentController"),
                    ("publicApi", "job / apply（匿名）", "PublicController"),
                ],
                (3.6, 9.4, 4.6),
            ),
        },
        {
            "title": "文件上传：multipart 的两个字段名",
            "text": "单文件字段名是 `file`，批量是 `files`——和后端 `@RequestPart(\"file\")` / "
                    "`@RequestPart(\"files\")` 必须一致，错一个字就是 400。",
            "code": r"""
const form = new FormData()
form.append('file', file)                       // 单文件
// 批量：files.forEach(f => form.append('files', f))
http.post('/resumes', form, { headers: { 'Content-Type': 'multipart/form-data' } })
""",
        },
        {
            "title": "解析进度：轮询 status 接口",
            "text": "上传成功后拿到 `resumeId`，前端按固定间隔查 `/resumes/{id}/status`，"
                    "直到状态变成 `EXTRACTED` 或 `FAILED` 才停。这个接口后端走 Redis 缓存，"
                    "所以轮询不会打爆数据库。",
            "table": (
                ("状态", "前端表现", "是否继续轮询"),
                [
                    ("PENDING", "「排队中」转圈", "是"),
                    ("PARSING", "「解析中」转圈", "是"),
                    ("EXTRACTED", "显示姓名、技能标签，可指派岗位", "否"),
                    ("FAILED", "红色提示 + 错误原因 + 「重新解析」按钮", "否"),
                ],
                (3.4, 9.6, 4.6),
            ),
        },
        {
            "title": "长请求：Agent 的超时是 120 秒",
            "text": "全局 `timeout: 120000`。普通接口几十毫秒就回，这个值是为 Agent 设的——"
                    "一次问句 3–5 轮 LLM，20–60 秒是常态。设短了会在第 2 轮就断开，用户看到「网络异常」。",
        },
        {
            "title": "错误码：前端只需要认四个",
            "text": "后端的错误码有十几个，前端真正需要分支处理的只有四个，其余统一弹 `message`。",
            "table": (
                ("code", "含义", "前端动作"),
                [
                    ("1001", "参数不合法", "弹 message（后端已给中文提示）"),
                    ("1004", "岗位已关闭", "公开页显示「该岗位已停止投递」"),
                    ("1006", "限流", "弹「操作太频繁」+ 禁用按钮几秒"),
                    ("HTTP 401", "token 失效/过期", "清登录态，整页跳 /login"),
                    ("其它", "业务错误", "弹 message 即可"),
                ],
                (3.0, 7.6, 6.8),
            ),
        },
        {
            "title": "公开页：不带 token 也能访问",
            "text": "`/apply/:jobId` 的路由 `meta.public = true`，守卫直接放行。"
                    "后端对应的 `/api/public/**` 也在放行名单里。注意这条路径**不返回**简历 id、"
                    "投递人数、平均分——公开接口的字段是单独一套视图。",
        },
        {
            "title": "分页契约：一个形状通吃所有列表",
            "text": "所有分页接口都返回 `{total, page, size, records}`（`PageView<T>`），"
                    "前端写一套分页组件就能用在岗位、简历、看板三个地方。",
            "code": r"""
{ "total": 42, "page": 1, "size": 10, "records": [ ... ] }
""",
        },
    ],
    "why": [
        {
            "title": "为什么用整页跳转处理 401，不用 router.push",
            "text": "`location.href` 会重新加载整个应用，把所有组件状态、内存里的缓存、未完成的请求一起清干净。"
                    "`router.push` 只换组件，残留的定时器、轮询、旧 token 可能还在跑，"
                    "出现过「跳回登录页还在后台轮询」的怪现象。",
        },
        {
            "title": "为什么页面不直接拼 URL",
            "text": "接口路径集中在一个文件，改路径只改一处；而且拦截器能统一加 token、统一解包。"
                    "如果每个页面自己 `axios.get('/api/jobs')`，半年后没人说得清有多少个接口、"
                    "哪些带了 token。",
        },
        {
            "title": "为什么前端不做排序和筛选",
            "text": "排序规则（先按语义档、再按分数）和筛选（最低分、学历）都在 SQL 里。"
                    "如果前端拉全量再排，一是数据量大时卡，二是和后端 `top` 的口径可能不一致——"
                    "看板显示第 3、TOP 卡片显示第 5，用户会怀疑系统。",
        },
        {
            "title": "为什么上传要显示进度",
            "text": "10MB 的 PDF 在慢网络下要传十几秒。没有进度条，用户会以为卡死、重复点击，"
                    "触发限流。`onUploadProgress` 是 axios 原生能力，加一行就有。",
        },
    ],
    "issues": [
        {
            "title": "轮询没有退避，也没有取消",
            "text": "现象：固定间隔轮询，页面切走/组件卸载后定时器可能还在跑；解析卡住时会一直轮询。"
                    "原因：没在 `onUnmounted` 里 clear，也没设最大次数。代价：无用请求、内存泄漏。"
                    "解法：`onUnmounted` 清理 + 指数退避（1s → 2s → 4s）+ 最多 60 次后放弃并提示。",
        },
        {
            "title": "公开页也走同一个拦截器，401 会跳登录",
            "text": "现象：`publicApi` 用的是同一个 `http` 实例。如果公开接口返回 401（理论上不会，"
                    "但如果网关配置错了），求职者会被弹到 HR 的登录页——完全不合逻辑。"
                    "原因：复用一个实例。解法：公开接口用独立实例，或者拦截器里判断当前路由是否 public。",
        },
        {
            "title": "错误提示只有一种形态",
            "text": "现象：所有错误都是 `ElMessage.error` 顶部飘一条。原因：拦截器统一处理。"
                    "代价：表单校验错误（应该标在字段旁）和系统错误（应该弹窗）长得一样。"
                    "解法：错误对象里带 `field`，表单页自己接住做行内提示。",
        },
        {
            "title": "token 存 localStorage",
            "text": "现象：见第 8 章问题 4。前端层面能做的是：不把 token 打进日志、不在 URL 里带、"
                    "退出登录时清干净。根本解法还是换 HttpOnly cookie。",
        },
        {
            "title": "没有统一的 loading 与空态",
            "text": "现象：各页面自己写 `v-loading`、自己写「暂无数据」。原因：没抽公共组件。"
                    "代价：体验不一致，新增页面要重复写。解法：抽一个 `AsyncTable` 组件，"
                    "把 loading / empty / error 三种状态内置。",
        },
    ],
})


# ============================================================ 15 部署
DOCS.append({
    "title": "部署与运行",
    "subtitle": "七个容器、一条启动链、两个踩过的坑",
    "what": [
        "整套系统用 `docker compose` 一键拉起。七个容器分三层：基础设施（MySQL、Redis、"
        "NameServer、Broker）、应用（AI 服务、后端）、入口（nginx）。",

        "唯一对外需要记的地址是 `http://localhost:8088`——前端静态资源和 `/api` 反代都走它。"
        "其余端口只在排障时用。",
    ],
    "parts": [
        ("mysql:8.0", "七张表，`utf8mb4`，初始化脚本挂进 `docker-entrypoint-initdb.d`", "backend"),
        ("redis:7-alpine", "AOF 持久化，密码可选", "backend"),
        ("apache/rocketmq:5.3.3 (namesrv)", "注册中心，9876", "broker、backend"),
        ("apache/rocketmq:5.3.3 (broker)", "存消息，10911；需要写 `broker.conf` 和存储卷权限", "backend"),
        ("rocketmq-init（一次性）", "建两个 topic：`resume-extract`、`match-score`", "—"),
        ("resume-screening/ai-service", "FastAPI，8000，`/health` 做健康检查", "backend"),
        ("resume-screening/backend", "Spring Boot，8080", "frontend"),
        ("resume-screening/frontend", "nginx，80 → 宿主机 8088", "浏览器"),
    ],
    "how": [
        {
            "title": "启动顺序：靠 healthcheck 卡住依赖",
            "text": "compose 的 `depends_on` 只保证「容器起来了」，不保证「服务能用了」。"
                    "所以每个基础服务都配了 `healthcheck`，应用服务用 `condition: service_healthy` 等。",
            "flow": r"""
  mysql(healthy) ─┐
  redis(healthy) ─┼─► backend ─► frontend
  namesrv ─► broker ─► rocketmq-init(建 topic) ─┘
  ai-service(healthy) ─┘
""",
        },
        {
            "title": "两个必须记住的坑：broker 卷权限与中文编码",
            "text": "这两个是部署时真正卡住过的，不是理论问题。",
            "bullets": [
                "**broker 存储卷权限**：RocketMQ 镜像里的进程不是 root，挂载宿主机目录后没有写权限，"
                "启动直接失败。解法是 init 容器先 `chown`，或者用命名卷而不是绑定挂载。",
                "**中文双重编码**：MySQL 连接串少了 `characterEncoding=utf8`、或 broker 消息体没按 UTF-8 解，"
                "中文姓名会变成 `???` 或乱码。三处都要对齐：JDBC URL、`--default-character-set=utf8mb4`、"
                "Java 侧 `new String(body, UTF_8)`。",
            ],
        },
        {
            "title": "端口：只有 8088 是给用户的",
            "text": "其余端口映射出来只为排障。生产部署时应该只暴露 8088（或 443），"
                    "数据库、MQ、AI 服务都不该直接对外。",
            "table": (
                ("服务", "容器端口", "宿主机", "对外"),
                [
                    ("frontend", "80", "8088（可用 WEB_PORT 改）", "是"),
                    ("backend", "8080", "8080", "否（经 nginx）"),
                    ("ai-service", "8000", "8000", "否"),
                    ("mysql", "3306", "3306（可用 MYSQL_PORT 改）", "否"),
                    ("redis", "6379", "6379（可用 REDIS_PORT 改）", "否"),
                    ("namesrv / broker", "9876 / 10911", "同左", "否"),
                ],
                (4.6, 4.4, 6.0, 4.0),
            ),
        },
        {
            "title": "nginx 做两件事：托管静态文件、反代 /api",
            "text": "反代的意义不只是省一个端口——它让前端和后端同源，彻底绕开 CORS，"
                    "也让 cookie/token 的处理简单很多。",
            "code": r"""
location / { try_files $uri $uri/ /index.html; }     # history 路由回退
location /api/ { proxy_pass http://backend:8080/api/; }
""",
        },
        {
            "title": "构建：多阶段 + 国内镜像源",
            "text": "后端用 Maven 多阶段构建（builder 编译 → JRE 运行），前端用 node 构建 → nginx 托管。"
                    "`deploy/maven-settings.xml` 配了阿里云镜像，否则在国内拉依赖会非常慢。",
        },
        {
            "title": "数据持久化：三个命名卷",
            "text": "`mysql-data`、`rocketmq-store`、`upload-data`。`docker compose down` 只删容器，"
                    "`down -v` 才删卷——后者会连简历文件一起删掉。",
        },
    ],
    "why": [
        {
            "title": "为什么用 compose 而不是 k8s",
            "text": "七个容器、单机、没有多租户——k8s 的调度、服务发现、滚动更新在这里全是负担。"
                    "compose 一个文件说清所有依赖关系，`docker compose up -d` 就能跑，"
                    "对「别人 clone 下来能验证」这个目标更合适。",
        },
        {
            "title": "为什么 healthcheck 比 sleep 可靠",
            "text": "`depends_on` 默认只等容器启动，MySQL 容器「启动」到「能接受连接」之间有几秒到几十秒。"
                    "靠 `sleep 30` 是赌博：机器慢就失败，机器快就白等。healthcheck 是「真的探通了才放行」。",
        },
        {
            "title": "为什么 AI 服务和后端要分开构建",
            "text": "两套运行时（JVM / Python）、两套依赖、两种变更频率。合在一个镜像里，"
                    "改一句 prompt 就要重新构建 800MB 的 Java 镜像。分开之后各自缓存、各自重启。",
        },
        {
            "title": "为什么只暴露一个入口",
            "text": "暴露的端口越多，攻击面越大。AI 服务没有鉴权（它假设只有内网调用），"
                    "MySQL 更是不能对外。全部收在 nginx 后面，只留 8088，是成本最低的安全措施。",
        },
    ],
    "issues": [
        {
            "title": "单机部署，没有水平扩展能力",
            "text": "现象：所有服务都在一台机器上；后端扩副本会因为「文件在本地磁盘」而读不到。"
                    "原因：`StorageService` 写本地。代价：扛不住并发，也没有高可用。"
                    "解法：文件上对象存储 + 后端无状态化 + 前面加负载均衡。",
        },
        {
            "title": "没有 TLS",
            "text": "现象：默认 http。原因：本地开发不需要。代价：token 明文传输。"
                    "解法：nginx 配证书 + 80 跳 443；compose 里加 certbot 或挂载证书卷。",
        },
        {
            "title": "镜像没有版本标签，靠 latest",
            "text": "现象：`image: resume-screening/backend:latest`。原因：图省事。"
                    "代价：回滚困难——不知道上一个 latest 是哪个 commit。"
                    "解法：用 git sha 打标签，compose 里引用具体版本。",
        },
        {
            "title": "没有 CI，构建靠手动",
            "text": "现象：`docker compose build` 手动跑，没有测试门禁。原因：项目还没接流水线。"
                    "代价：改坏了也能直接上线。解法：GitHub Actions 跑 `mvn test` + 前端 build + 镜像推送，"
                    "至少保证「测试不过不合镜像」。",
        },
        {
            "title": "没有备份脚本",
            "text": "现象：MySQL 数据只在卷里。原因：没做。代价：误删/磁盘故障即丢全部数据。"
                    "解法：cron 跑 `mysqldump` 到另一个卷或对象存储，保留 7 天。",
        },
    ],
})


# ============================================================ 16 问题总表
DOCS.append({
    "title": "问题总表与改进路线",
    "subtitle": "把前十五章的缺口汇总，按「影响正确性 → 影响成本 → 影响体验 → 工程债」排序",
    "what": [
        "前十五章每章末尾都列了问题。这一章把它们收拢成一张表，按优先级排，"
        "并给出「如果只有一周，先做哪几件」。",

        "判断标准很简单：**影响正确性的排最前**（算错分、丢数据、越权），"
        "其次是**影响成本的**（重复调 LLM、缓存失效），再是体验，最后是工程债。",
    ],
    "parts_head": ("优先级", "范围", "数量"),
    "parts_widths": (2.6, 10.4, 3.4),
    "parts": [
        ("P0", "会导致错误结果或数据问题，上线前必须解决", "4 项"),
        ("P1", "会显著增加成本或让人误判，尽快解决", "6 项"),
        ("P2", "体验与可维护性，有余力再做", "8 项"),
    ],
    "how": [
        {
            "title": "P0：影响正确性",
            "text": "这四条不改，系统在真实使用中会出错，而且出错时很难发现。",
            "table": (
                ("问题", "模块", "后果", "建议"),
                [
                    ("语义分缓存 key 不含岗位内容", "打分", "改完 JD 仍命中旧分，看板分数是错的",
                     "key 拼入 JD+技能的哈希，或改岗位时删缓存"),
                    ("规则分读时重算、看板用快照", "打分/看板", "同一个人两处排名不一致",
                     "改岗位后异步批量重打分"),
                    ("岗位更新不触发重算也无提示", "岗位", "HR 以为改完生效，实际没有",
                     "同上，或在页面明确提示"),
                    ("官网投递按 IP 限流会误伤", "投递", "校招/公司出口 IP 的正常用户被拦",
                     "IP + 指纹组合，或调高阈值"),
                ],
                (6.0, 3.0, 6.4, 6.4),
            ),
        },
        {
            "title": "P1：影响成本与可判断性",
            "text": "这些不会算错分，但会让账单变大，或者让人无法判断系统好不好。",
            "table": (
                ("问题", "模块", "后果", "建议"),
                [
                    ("AI 服务 async def 里同步阻塞", "AI", "并发实际为 1，解析排队",
                     "改普通 def 或用线程池"),
                    ("两个消费线程吞吐低", "MQ", "200 份要半小时以上",
                     "调到 8–16，或拆两级队列"),
                    ("AI 服务挂时整批判 FAILED", "MQ", "恢复后要人工点重试",
                     "区分服务级故障，暂停消费"),
                    ("简历重试无次数限制", "简历", "坏文件可被点十次，十次账单",
                     "加 retry_count，超过 3 次拒绝"),
                    ("校准只有成功样本", "校准", "模型不知道「什么样会被拒」",
                     "加 1–2 个淘汰负例"),
                    ("权重视拍、评估集没接进流程", "打分", "无法判断调参变好还是变坏",
                     "离线脚本算 NDCG / Top-3 命中"),
                ],
                (6.0, 3.0, 6.4, 6.4),
            ),
        },
        {
            "title": "P2：体验与工程债",
            "text": "这些不影响正确性，但决定「这个系统像不像能长期维护的产品」。",
            "table": (
                ("问题", "模块", "后果", "建议"),
                [
                    ("文件存本地，无法多实例", "存储", "扩副本就读不到文件", "抽 Storage 接口 + 对象存储"),
                    ("轮询无退避、无取消", "前端", "无用请求、内存泄漏", "指数退避 + 卸载清理"),
                    ("top 接口前端没用起来", "看板", "一套缓存链路只有演示价值", "加 TOP 3 卡片或删掉"),
                    ("统计接口无前端入口", "观测", "能力对 HR 不可见", "加「AI 用量」页"),
                    ("无指标 / 无 traceId", "观测", "跨服务问题无法定位", "Micrometer + trace header"),
                    ("无角色与数据权限", "安全", "多 HR 无法隔离", "role + 岗位归属过滤"),
                    ("token 在 localStorage", "安全", "XSS 即泄露", "HttpOnly cookie"),
                    ("无备份、无 CI、无 TLS", "部署", "数据与发布都不安全", "dump 定时 + Actions + 证书"),
                ],
                (6.0, 3.0, 6.4, 6.4),
            ),
        },
        {
            "title": "如果只有一周",
            "text": "按投入产出比排，这五件的收益最高。前三件各一天，后两件各两天。",
            "bullets": [
                "**修语义分缓存 key**（半天）：一行拼接，直接解决「改 JD 不生效」。",
                "**AI 服务去掉 async 阻塞**（半天）：改 `def` 或加线程池，吞吐从 1 提到 N。",
                "**消费线程调到 8**（十分钟）：改一个配置，批量导入从半小时降到几分钟。",
                "**加 retry_count + 服务级故障区分**（一天）：挡住「坏文件被点十次」的账单。",
                "**写离线评估脚本**（两天）：20 条标注样本跑 NDCG，让「权重 0.6/0.4」有数据支撑——"
                "这也是面试时最能讲的一件事。",
            ],
        },
        {
            "title": "面试时怎么用这张表",
            "text": "不要试图把问题都修完——修完了反而没有「我知道边界在哪」的故事。"
                    "正确用法是：讲完一个模块的设计，主动说「它有一个已知缺口，原因是 X，代价是 Y，"
                    "如果要做我会这样改」。**知道缺口在哪、知道怎么修、也知道为什么现在不修**，"
                    "比「我的系统没有 bug」可信得多。",
        },
    ],
    "why": [
        {
            "title": "为什么按「正确性 → 成本 → 体验 → 债」排，而不是按工作量",
            "text": "工作量小的问题不一定重要（改个文案十分钟，但不改也没事）；"
                    "工作量大的问题不一定不重要（对象存储要两天，但它决定能不能扩容）。"
                    "按后果排，才能保证「时间不够时先做对的事」。",
        },
        {
            "title": "为什么把「已知问题」写进文档，而不是藏起来",
            "text": "这份文档的读者是未来的自己和面试官。藏起来的问题不会消失，只会在某天以"
                    "「线上事故」的形式出现。写下来至少有三个好处：知道边界、能排优先级、"
                    "能证明「你不是碰巧写对的」。",
        },
    ],
    "issues": [
        {
            "title": "这份清单本身会过期",
            "text": "修掉一条就该删一条，否则半年后它会变成「一份没人维护的抱怨列表」。"
                    "建议每次发版前过一遍 P0，改完的在表里标日期。",
        },
    ],
})
