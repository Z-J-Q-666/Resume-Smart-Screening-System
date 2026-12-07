# Milvus 单机实例

给「简历原文问答」用的向量库，不参与主链路（打分、看板都跑在 MySQL 上）。

## 启动 / 停止

```bash
docker compose up -d          # 在 deploy/milvus 目录下
docker compose down           # 停容器，保留数据
docker compose down -v        # 连数据卷一起删（谨慎）
```

## 地址

| 用途 | 地址 |
|---|---|
| SDK / gRPC | `localhost:19530` |
| 健康检查 | `http://localhost:9091/healthz` |
| 指标 | `http://localhost:9091/metrics` |

## 数据

存在命名卷 `milvus-data` 里，实际路径在 WSL2 虚拟磁盘：

```
/var/lib/docker/volumes/milvus-data/_data
```

宿主机 Windows 侧看不到这个目录，这是有意的——**绝对不要把数据目录挂回
`C:\...` 或网盘同步目录**。etcd 的 WAL 要求严格的文件系统语义，网盘客户端
的扫描/删除会让它直接 fatal（之前就是这样崩的，6 个 collection 全丢）。

## 配置

| 文件 | 作用 |
|---|---|
| `embedEtcd.yaml` | embedded etcd 的启动参数，官方默认值 |
| `user.yaml` | Milvus 配置覆盖，现在全走默认 |

改完 `docker compose restart` 生效。

## 排障

```bash
docker ps --filter name=milvus                 # 看是不是 Up
docker logs milvus-standalone --tail 50        # 看启动日志
docker exec milvus-standalone curl -s localhost:9091/healthz
```

常见错误：

| 报错 | 原因 |
|---|---|
| `failed to purge wal file ... no such file or directory` | 数据目录被外部进程动过（网盘同步、手动删） |
| `collection not loaded` | 查询前没调 `load()` |
| 插入后搜不到 | 还没 flush，或索引没建 |
