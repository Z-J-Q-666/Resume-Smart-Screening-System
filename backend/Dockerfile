# ============================================================================
# 后端镜像（Spring Boot 3.2 / JDK 17）
#
# 采用两阶段构建：
#   阶段一 build   —— 用完整 JDK + Maven 编译打包出 jar
#   阶段二 runtime —— 只把 jar 拷进 JRE 镜像运行，产物小一半
#
# 构建上下文是项目根目录（docker-compose.yml 里 context: .），
# 所以下面所有 COPY 的源路径都带 backend/ 或 deploy/ 前缀。
# ============================================================================

# ---------------------------------------------------------------------------
# 阶段一：编译
# ---------------------------------------------------------------------------
# 用官方 Maven 镜像，自带 JDK 17 和 Maven 3.9，省得自己装。
# AS build 给这个阶段起名，下面 COPY --from=build 会用到
FROM maven:3.9-eclipse-temurin-17 AS build

# 后续所有命令的工作目录。不存在会自动创建
WORKDIR /build

# ---------------------------------------------------------------------------
# 依赖层：先只拷 pom.xml 并下载依赖
#
# 这是 Docker 分层缓存的关键技巧：只要 pom.xml 没变，这一层就命中缓存，
# 改 Java 代码时不会重新下载几百兆依赖（实测能把 6 分钟压到 30 秒）。
# 只有 pom.xml 变了才会重跑这一层。
# ---------------------------------------------------------------------------
# 把阿里云镜像配置塞进 Maven 的全局配置位置，否则容器里下载依赖会走
# repo1.maven.org，国内慢到不可接受
COPY deploy/maven-settings.xml /root/.m2/settings.xml

# 只拷 pom，不拷源码
COPY backend/pom.xml .

# 预下载 pom 里声明的所有依赖到本地仓库。
# -B 批处理模式（不要交互）、-q 只输出错误、-DskipTests 跳过测试编译
RUN mvn -B -q -DskipTests dependency:go-offline

# ---------------------------------------------------------------------------
# 源码层：拷 src 并打包
# ---------------------------------------------------------------------------
# 源码放在依赖层之后，这样改代码只会让下面这一层失效，依赖层仍然命中缓存
COPY backend/src ./src

# 打可执行 jar。同一条 RUN 里做两件事：
#   1. mvn package 生成 target/*.jar 和 target/*.jar.original
#   2. 把真正的 jar 复制成固定名字 app.jar
#
# 为什么要 find 排掉 .original：spring-boot-maven-plugin 的 repackage 会保留
# 原始 jar 并加 .original 后缀。如果不排除，find 可能先拿到 .original，
# 而那个 jar 没有 Main-Class，运行时会报「no main manifest attribute」。
# 后面的 RUN COPY 也是同理——多文件拷到单文件会报错。
RUN mvn -B -q -DskipTests package \
 && cp "$(find target -maxdepth 1 -name '*.jar' ! -name '*.original' | head -1)" app.jar

# ---------------------------------------------------------------------------
# 阶段二：运行
# ---------------------------------------------------------------------------
# 只带 JRE 的镜像（约 250MB），比 JDK 小很多。jammy 是 Ubuntu 22.04 的代号，
# 选它是因为 glibc 版本新、时区和字体包都齐
FROM eclipse-temurin:17-jre-jammy

WORKDIR /app

# ---------------------------------------------------------------------------
# 创建非 root 用户并准备目录
#
# 容器里用 root 跑应用是坏习惯：一旦应用被攻破，攻击者直接拿到容器 root。
# 这里建一个无登录权限的系统用户 app（-r 表示 system user），后面用 USER 切换。
#
# 三个目录：
#   /data/uploads      简历 PDF 存放处，由 compose 挂卷覆盖，这里先建好占位
#   /home/app/logs     RocketMQ 客户端默认往 ~/logs/rocketmqlogs 写日志，
#                      不建这个目录会在启动时抛 FileNotFoundException
#                      （功能不受影响，但日志里全是异常堆栈，排查时非常干扰）
#   /app               工作目录，放 jar
#
# chown -R 把属主改成 app，否则非 root 用户读不了/写不了
# ---------------------------------------------------------------------------
RUN groupadd -r app && useradd -r -g app app \
 && mkdir -p /data/uploads /home/app/logs \
 && chown -R app:app /data/uploads /home/app /app

# 从 build 阶段把 jar 拷过来。这是多阶段构建的核心：
# 只带走产物，不带 Maven、源码、依赖仓库
COPY --from=build /build/app.jar /app/app.jar

# 声明上传目录的默认值。compose 里也会注入同名变量，这里写一份是为了
# 单独 docker run 时也能正常工作
ENV UPLOAD_DIR=/data/uploads

# 切换到非 root 用户。之后所有进程（包括 java）都以 app 身份运行
USER app

# 声明容器监听的端口。注意这只是「文档性声明」，不会真的发布端口，
# 真正的端口映射在 docker-compose.yml 的 ports 里
EXPOSE 8080

# 启动命令。用 ENTRYPOINT 而不是 CMD，好处是 docker run 时传的参数
# 会追加在 java 命令后面，而不是覆盖整个命令。
# 参数说明：
#   -XX:MaxRAMPercentage=70  堆内存取容器内存上限的 70%，跟着容器 limit 走，
#                            不写死 -Xmx（写死的话改容器内存还得改 Dockerfile）
#   -Dfile.encoding=UTF-8    文件编码，保证中文路径和内容不乱码
#   -jar /app/app.jar        要运行的 jar
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=70", "-Dfile.encoding=UTF-8", "-jar", "/app/app.jar"]
