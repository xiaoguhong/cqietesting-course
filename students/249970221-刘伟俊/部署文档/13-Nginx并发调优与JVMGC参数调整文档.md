# Nginx 并发调优与 JVM GC 参数调整文档

> 学号：249970221 ｜ 姓名：刘伟俊 ｜ 环境：Docker Desktop 29.10.2 / WSL2 / Nginx 1.31.11 / OpenJDK 8u514

## 一、问题与解决方案

### 问题 1：Nginx 默认配置未针对并发与后端连接复用调优，网关重建后易缓存旧 IP 引发 502

**解决方案**

1. 新增主配置 `deploy-ruoyi/nginx/nginx.conf`，由 `Dockerfile.nginx` 覆盖容器 `/etc/nginx/nginx.conf`：

| 参数 | 取值 | 作用 |
|---|---|---|
| `worker_processes` | 4 | 与 WSL2 内存预算平衡，避免 16 worker 拉高常驻内存 |
| `worker_connections` / `worker_rlimit_nofile` | 4096 / 65535 | 单 worker 并发连接上限与文件描述符上限 |
| `use epoll` / `multi_accept` | on | Linux 事件模型与批量 accept |
| `listen 80 reuseport backlog=2048` | 开启 | 多 worker 负载均衡与瞬时连接队列 |
| `keepalive_timeout` / `keepalive_requests` | 65s / 1000 | 客户端长连接复用 |
| `upstream keepalive` | 64 | Nginx 到网关长连接池，减少三次握手 |
| `open_file_cache` | max=10000 inactive=60s | 静态文件描述符缓存 |
| `gzip` / `gzip_static` | on / on | 动态压缩 + 直接复用前端预生成 `.gz` |
| `limit_conn perip` | 512 | 单 IP 连接保护，防止异常客户端耗尽连接 |

2. `deploy-ruoyi/nginx.conf` 将 `/prod-api/` 代理到 `upstream ruoyi_gateway_pool`，配合 `zone ruoyi_gateway_pool 64k` 与 `server ruoyi-gateway:8080 resolve`，DNS 5s 刷新，网关重建后自动更新后端 IP；静态资源设 `expires 7d` + `Cache-Control: public, immutable`；新增 `/nginx_status` 供实机核验。

3. 关键排障：`upstream` 使用 `resolve` 时必须声明共享内存 `zone`，否则 `nginx -t` 报 `resolving names at run time requires upstream ... to be in shared memory`，补充 `zone` 后语法校验通过。

### 问题 2：Java 8 默认 Parallel GC 无停顿目标，GC 日志缺失，容器 GC 线程数未受限

**解决方案**

在 `deploy-ruoyi/observability/docker-compose.observability.yml` 为 7 个微服务统一注入 G1GC 参数（JMX Agent 端口 9401–9407 保持不变）：

```text
-Xms192m -Xmx384m
-XX:+UseG1GC -XX:ParallelGCThreads=4 -XX:ConcGCThreads=2
-XX:MaxGCPauseMillis=200 -XX:InitiatingHeapOccupancyPercent=70
-XX:G1ReservePercent=15 -XX:+ParallelRefProcEnabled -XX:+DisableExplicitGC
-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=/app/logs
-Xloggc:/app/logs/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps
-XX:+PrintTenuringDistribution -XX:+UseGCLogFileRotation
-XX:NumberOfGCLogFiles=5 -XX:GCLogFileSize=20M
-Dfile.encoding=UTF-8 -Duser.timezone=Asia/Shanghai
-javaagent:/app/jmx/jmx_prometheus_javaagent.jar=94XX:/app/jmx/jmx-exporter.yml
```

- 按服务挂载 `observability/gc-logs/<service>:/app/logs`，GC 日志按 5×20M 轮转持久化；OOM 时自动 dump。
- 修正 Grafana 定制大盘（`ruoyi-ops-custom`）面板 9 的指标为 Java 8 JMX Agent 实际暴露的 `jvm_gc_pause_seconds_sum`，并新增「JVM GC 次数速率」面板，共 15 面板。

## 二、实机验证

| 压测场景 | 并发 / 请求 | QPS | 平均延迟 | P95 | P99 | 错误 |
|---|---|---|---|---|---|---|
| 调优前基线（`/prod-api/code`） | 40 / 400 | 363.35 | 103.88 ms | 165.67 ms | 194.80 ms | 0 |
| 调优后稳定值（`/prod-api/code`） | 40 / 400 | 355.23 | 106.22 ms | 193.41 ms | 260.51 ms | 0 |
| 调优后静态首页（`/`） | 100 / 1000 | 907.48 | 96.25 ms | 145.39 ms | 152.49 ms | 0 |

- 动态验证码接口耗时主要在后端验证码生成与 Redis 写入，Nginx 层优化收益体现在连接复用与静态资源传输，压测 0 错误、吞吐无退化；`gzip_static` 使示例 JS 由 1229 B 降至 823 B（约 33%）。
- `/nginx_status` 实机输出 `accepts / handled / requests` 一致，无连接丢弃；`/static/js/*.js` 返回 `Cache-Control: max-age=604800, public, immutable` 与 `Content-Encoding: gzip`。
- `nginx -t` 语法通过，Prometheus 抓取目标 10/10 UP；7 个服务 GC 日志平均停顿 70.73–97.46 ms，最大停顿 233–448 ms 集中在容器启动初始化阶段。
- 内存预算约束：WSL2 可用约 7.63 GB，故将 JVM 堆定为 192m~384m、Nacos `JVM_XMX=512m`、Nginx 4 worker，避免多服务并行启动撑爆宿主内存；生产环境按每实例 2~4 GB 堆另行规划。

## 三、截图证据

![Nginx stub_status 实机输出](证据截图/23-nginx-status.png)

![Grafana 定制大盘 JVM 与 GC 面板](证据截图/24-grafana-jvm-gc.png)

![Prometheus JVM GC 指标查询](证据截图/25-prometheus-gc.png)
