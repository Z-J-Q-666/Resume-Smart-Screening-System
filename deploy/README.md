# Docker 部署

一套 compose 拉起 7 个容器：MySQL / Redis / RocketMQ（namesrv + broker）/ AI 服务 / 后端 / 前端。

## 1. 准备

```bash
# 从模板生成 .env，填入自己的 LLM key
cp .env.docker.example .env
# 编辑 .env，至少把 LLM_API_KEY 换成真的
```

`.env` 已被 `.gitignore` 忽略，不会提交。**不填 key 会直接启动失败**——compose 里用了
`${LLM_API_KEY:?...}` 强制校验，避免带着空 key 跑起来再在运行时莫名其妙报 2002。

## 2. 启动

```bash
docker compose up -d --build
```

首次构建要下载 Maven 依赖、npm 包、pip 包，**大约 8–15 分钟**（取决于网络）。
之后再启动是秒级。

看进度：

```bash
docker compose ps
docker compose logs -f backend
```

## 3. 访问

| 地址 | 说明 |
|---|---|
| http://localhost:8088 | 前端（唯一必须暴露的端口） |
| http://localhost:8088/login | 登录页（初始账号 `hr / hr123456`、`admin / admin123`） |
| http://localhost:8088/board | HR 候选人看板（需登录） |
| http://localhost:8088/apply/1 | 求职者投递页（匿名可访问，需先在后台建岗位） |
| http://localhost:8080/api/stats/ai | AI 调用统计（直连后端，需带 Bearer token） |

MySQL / Redis 6379 / RocketMQ 9876、10911 也映射到了宿主机，方便本地用客户端排查。

MySQL 的宿主机端口由 `MYSQL_PORT` 决定（默认 3306）。**如果本机已经装了 MySQL，
3306 会被占用导致容器起不来**——把 `.env` 里的 `MYSQL_PORT` 改成 3307 即可。
容器内部仍走 `mysql:3306`，后端连接完全不受影响，改的只是宿主机这一侧的映射。

**服务器部署时应该把这些 ports 删掉**，只留 `WEB_PORT`。

## 4. 和本地开发的三处差异

这几处不改会直接连不上，是容器部署最容易踩的坑：

| 项 | 本地 | 容器 |
|---|---|---|
| 数据库地址 | `127.0.0.1:3306` | `mysql:3306`（服务名） |
| AI 服务地址 | `127.0.0.1:8000` | `http://ai-service:8000` |
| 上传目录 | `backend/uploads` | 挂卷到 `/data/uploads` |

配置全部通过 `application.yml` 里的 `${DB_URL:...}` 这类占位符注入，
**没有依赖 Spring 的 relaxed binding**——`app.ai.base-url` 这种带连字符的键在环境变量里
映射规则很隐晦，写死 `${AI_BASE_URL:...}` 更不容易出错。

另外 `ai-service/run.py` 里 `host` 写死 `127.0.0.1`，容器里外部访问不到，
所以 AI 镜像的 `CMD` 直接走 `uvicorn --host 0.0.0.0`，不用 `run.py`。

### JWT 密钥

`docker-compose.yml` 给 `JWT_SECRET` 留了默认值，不配也能启动——但那个默认值写在仓库里，
**生产必须在 `.env` 里覆盖**：

```bash
# 生成一个 48 字节的随机串
openssl rand -base64 48
```

```dotenv
JWT_SECRET=上一步生成的串
JWT_TTL_HOURS=8
```

换密钥等于让所有已签发的 token 立即失效——这是出事故时最快的一键踢人手段，
代价是所有人都要重新登录。

## 5. 数据

| 卷 | 内容 | 备份 |
|---|---|---|
| `mysql-data` | 全部业务数据 | `docker exec rs-mysql mysqldump -uroot -p*** resume_screening > backup.sql` |
| `rocketmq-store` | MQ 消息持久化，重启不丢任务 | 一般不用备 |
| `upload-data` | 简历 PDF 原件 | `docker cp rs-backend:/data/uploads ./uploads-backup` |

**建表脚本只跑一次**：`sql/schema.sql` 挂在 `/docker-entrypoint-initdb.d/`，
只有数据目录为空时才执行。已经跑过之后再改表结构，需要手工执行迁移脚本，例如
`sql/migration_2026-11-15-ai-observability.sql`、`sql/migration_2026-11-20-auth.sql`（用户表）、
`sql/migration_2026-11-20-auth-password.sql`（token 版本，改密码后旧 token 失效）。

### 从本地 MySQL 迁移数据

容器里的库是空的，只有表结构和种子账号。要把本机开发数据搬过来：

```bash
# 1. 只导数据不导结构；排除 sys_user，避免覆盖容器里的种子账号
mysqldump -uroot -p*** --no-create-info --complete-insert \
  --ignore-table=resume_screening.sys_user resume_screening > data.sql

# 2. 灌进容器（--default-character-set 不能省，否则中文会乱码）
docker exec -i rs-mysql mysql -uroot -p*** --default-character-set=utf8mb4 \
  resume_screening < data.sql

# 3. 简历原件：DB 里存的是相对路径，uploads/ 和 backend/uploads/ 两个目录都要拷
#    （历史上两批文件落在不同目录，漏一个详情页就打不开原件）
docker cp uploads/. rs-backend:/data/uploads/
docker cp backend/uploads/. rs-backend:/data/uploads/
docker exec -u root rs-backend chown -R app:app /data/uploads
```

彻底重来：

```bash
docker compose down -v     # -v 会删掉所有卷，数据一起没
```

## 6. 常见问题

**镜像拉不动**

`maven` / `eclipse-temurin` / `node` / `nginx` 都来自 Docker Hub。国内建议配加速器
（Docker Desktop → Settings → Docker Engine 里加 `registry-mirrors`）。

加速器也会失效——域名解析不了，或者免费额度用尽（报"高并发保障，立即开通"）。
应急办法是直接从某个能通的镜像站拉，再打回标准 tag，compose 一个字都不用改：

```bash
M=docker.1ms.run
docker pull $M/library/mysql:8.0 && docker tag $M/library/mysql:8.0 mysql:8.0
```

需要凑齐这 8 个：`mysql:8.0`、`redis:7-alpine`、`apache/rocketmq:5.3.3`、
`maven:3.9-eclipse-temurin-17`、`eclipse-temurin:17-jre-jammy`、`python:3.10-slim`、
`node:22-alpine`、`nginx:1.27-alpine`。注意带命名空间的要保留前缀
（`apache/rocketmq` 不是 `library/apache/rocketmq`）。

**broker 反复重启（RestartCount 一直涨）**

日志里会有 `Permission denied` 或 `FileNotFoundException`。命名卷首次创建时属主是
`root:root`，而镜像以 `uid 3000(rocketmq)` 运行，写不进 `/home/rocketmq/store`，于是无限重启。
compose 里的 `rocketmq-init` 就是干这个的——跑一次 `chown` 就退出。

手工建过卷或换过卷名的话，单独修一次：

```bash
docker run --rm -u root -v resume-screening_rocketmq-store:/data \
  python:3.10-slim chown -R 3000:3000 /data
```

修完看日志出现 `boot success` 才算好。

**后台用户名显示成 `HR ä¸­å‘˜`**

`sys_user` 的种子数据在 `schema.sql` 里。Docker 官方 MySQL 镜像执行 initdb 脚本时
不指定客户端字符集，中文会被按 latin1 解释成双重编码（HEX 里能看到 `C3A4C2B8` 这种）。
`schema.sql` 开头的 `SET NAMES utf8mb4;` 就是防这个的。

已经乱了的话直接改库：

```bash
docker exec rs-mysql mysql -uroot -p*** --default-character-set=utf8mb4 \
  -e "USE resume_screening; UPDATE sys_user SET display_name='HR 专员' WHERE username='hr';"
```

**broker 起来了但投递一直卡在 SCORING**

先看 broker 是否注册成功：

```bash
docker compose logs rocketmq-broker | grep -i "boot success"
```

`deploy/rocketmq/broker.conf` 里的 `brokerIP1 = rocketmq-broker` 必须是 compose 网络内可解析的名字。
如果改成了 IP，容器重建后会失效。

**后端启动报连不上 MySQL**

后端依赖 `mysql` 的 healthcheck，正常不会抢跑。如果反复失败，
先 `docker compose logs mysql` 看是不是首次初始化太慢（`start_period` 20 秒可能不够慢机器）。

**端口冲突**

`.env` 里改 `WEB_PORT` / `MYSQL_PORT` / `REDIS_PORT` 即可，不用动 compose 文件。

## 7. 只想起一部分

```bash
# 只起基础设施，后端仍在 IDEA 里调试
docker compose up -d mysql redis rocketmq-namesrv rocketmq-broker ai-service
```

这时后端用本地 `application.yml` 的默认值（127.0.0.1）就能连上，
因为基础设施的端口都映射到了宿主机。

---

> 状态说明：已在 Windows 11 + Docker Desktop 29.7.2 上实际跑通。
> 7 个容器全部 Up，登录、看板、以及完整打分链路（投递 → RocketMQ → AI 服务 → 落库）
> 均验证通过，单条投递 21 秒出分。遇到问题优先看 `docker compose logs <service>`。
