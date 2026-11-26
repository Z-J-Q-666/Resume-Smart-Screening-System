# ============================================================================
# AI 服务镜像（Python 3.10 + FastAPI + LangChain）
#
# 单阶段构建：Python 没有编译产物，不像 Java 那样需要拆「构建 / 运行」两段。
# 依赖装完就是运行环境。
#
# 构建上下文是项目根目录，所以 COPY 的源路径都带 ai-service/ 前缀。
# ============================================================================

# slim 版基于 Debian，比完整版小一半，又比 alpine 少踩很多坑
# （alpine 用 musl libc，装 pdfplumber 依赖的 Pillow 之类经常要现场编译，慢且容易失败）
FROM python:3.10-slim

# 所有后续命令的工作目录，不存在会自动创建
WORKDIR /app

# ---------------------------------------------------------------------------
# 环境变量，四个都影响运行行为
# ---------------------------------------------------------------------------
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# 逐条说明：
#   PYTHONUNBUFFERED=1            Python 输出不缓冲，日志能实时出现在 docker logs。
#                                不设的话 stdout 被缓冲，出问题时看到的可能是几分钟前的日志
#   PYTHONDONTWRITEBYTECODE=1     不生成 .pyc 缓存文件。容器里没必要，还让镜像变大
#   PIP_INDEX_URL=...             走清华源。默认 pypi.org 在国内基本下不动
#   PIP_DISABLE_PIP_VERSION_CHECK 关掉「pip 有新版本」的提示，日志干净些

# ---------------------------------------------------------------------------
# 依赖层
#
# 分层缓存：只拷 requirements.txt 先装依赖。
# requirements 没变就不重装，只改业务代码时构建是秒级。
# ---------------------------------------------------------------------------
COPY ai-service/requirements.txt .

# 按 requirements 安装依赖。
# --no-cache-dir 不保留 pip 下载缓存，省几十兆（镜像里留着也永远不会用）
RUN pip install --no-cache-dir -r requirements.txt

# ---------------------------------------------------------------------------
# 代码层
# ---------------------------------------------------------------------------
# 业务代码。app/ 里是 main.py、extract_chain.py、match_chain.py、schemas.py 等
COPY ai-service/app ./app

# 技能别名词典。skill_alias.json 是运行时读的静态资源，
# 漏拷的话启动不会报错，但技能归一化会静默退化成空映射
COPY ai-service/resources ./resources

# 声明监听端口（文档性质，真正的端口映射在 docker-compose.yml）
EXPOSE 8000

# ---------------------------------------------------------------------------
# 启动命令
#
# 刻意不用 run.py：那个文件里 uvicorn.run 绑的是 127.0.0.1，是给本地开发用的。
# 容器里绑 127.0.0.1 等于只监听容器自己的 loopback，同一个 compose 网络里的
# backend 都连不上。所以直接走 uvicorn 命令行，显式指定 0.0.0.0。
#
# 参数：模块.实例、监听地址、端口、日志级别
# ---------------------------------------------------------------------------
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--log-level", "info"]
