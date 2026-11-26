# ============================================================================
# 前端镜像（Vue 3 + Vite 构建产物 + Nginx 托管）
#
# 两阶段构建：
#   阶段一 build   —— Node 环境里跑 npm run build，产出纯静态的 dist/
#   阶段二 runtime —— 把 dist 丢进 Nginx，不需要 Node 运行时
#
# 为什么要两阶段：Node 镜像 180MB+，而产物只是几个 js/css/html 文件。
# 最终镜像基于 nginx:alpine 只有 50MB，也少了 Node 这一层被攻击的面。
#
# 构建上下文是项目根目录，所以 COPY 带 frontend/ 前缀。
# ============================================================================

# ---------------------------------------------------------------------------
# 阶段一：构建
# ---------------------------------------------------------------------------
# Node 22 是当前 LTS，和本地开发版本保持一致，避免构建产物差异
FROM node:22-alpine AS build

WORKDIR /app

# ---------------------------------------------------------------------------
# 依赖层
#
# 先只拷 package.json + package-lock.json。
# 只要依赖没变，这一层就命中缓存，改业务代码时不用重装 node_modules。
# ---------------------------------------------------------------------------
# 两个文件必须一起拷：npm ci 会校验 lock 文件和 package.json 是否一致，
# 缺 lock 会直接报错（这也是用 ci 而不是 install 的原因——可复现）
COPY frontend/package.json frontend/package-lock.json ./

# npm ci 严格按 lock 文件安装，版本完全可复现，比 npm install 快且不会偷偷升级。
# --registry 指向 npmmirror，走官方源在国内会卡在下载阶段
RUN npm ci --registry=https://registry.npmmirror.com

# ---------------------------------------------------------------------------
# 构建层
# ---------------------------------------------------------------------------
# 拷整个 frontend 目录。.dockerignore 已经挡掉了 node_modules 和 dist，
# 所以不会把宿主机的脏东西带进来（也能避免 Linux/Windows 二进制不兼容）
COPY frontend/ ./

# 执行 vite build，产物在 /app/dist。
# 这一步会做压缩、tree-shaking、按路由拆 chunk
RUN npm run build

# ---------------------------------------------------------------------------
# 阶段二：运行
# ---------------------------------------------------------------------------
# 用官方 Nginx alpine 镜像，只负责把静态文件发出去
FROM nginx:1.27-alpine

# 覆盖默认站点配置。放在 conf.d/default.conf 是官方镜像约定的加载位置
# （主配置 nginx.conf 里有 include /etc/nginx/conf.d/*.conf）
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf

# 从 build 阶段把构建产物拷到 Nginx 的网站根目录。
# 注意这里是拷贝 dist 里的内容，不是 dist 目录本身
COPY --from=build /app/dist /usr/share/nginx/html

# 声明监听 80。宿主机映射到哪个端口由 compose 的 WEB_PORT 决定
EXPOSE 80
