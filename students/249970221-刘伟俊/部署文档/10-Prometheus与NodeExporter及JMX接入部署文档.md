# Prometheus + Node Exporter 部署、JMX Exporter 接入与 Grafana 仪表盘定制

> 截图口径：先最小化其余窗口，仅截取目标窗口内容（含标题栏，无桌面背景与其他窗口）。

## 1. Prometheus 与 Node Exporter 部署

| 问题 | 解决方案 |
|---|---|
| 业务容器 `ruo-monitor` 已占用 9100，节点指标采集端口冲突 | 新增 `ruo-node-exporter:9101:9100`，只读挂载 `/proc`、`/sys` 采集宿主机 CPU、内存、磁盘、网络；编排见 `deploy-ruoyi/observability/docker-compose.observability.yml` |
| 指标抓取周期、历史保留与告警规则需统一加载 | 部署 `ruo-prometheus:9090`，`scrape_interval=15s`、`evaluation_interval=15s`、`retention.time=15d`，挂载 `prometheus.yml`、`alert.rules.yml` 与 `prometheus-data` 卷 |
| 此前实验栈占用 9090/3000/9101 端口 | 停止 `lab-*` 实验栈释放端口，保留造口业务 `ostomy-*` 与若依主线 `ruo-*` 运行 |
| Grafana 11.3.0 镜像未在加速源缓存、拉取停滞 | 改用本地已缓存 `grafana/grafana:11.2.0`，部署秒级完成 |

![Prometheus 抓取目标状态](证据截图/16-prometheus-targets.png)

## 2. JMX Exporter 接入

| 问题 | 解决方案 |
|---|---|
| 7 个 Spring Boot 微服务无 JVM 指标暴露端点 | 下载 `jmx_prometheus_javaagent-1.0.1.jar`（2.8 MB）到 `observability/jmx/`，通过 Compose 叠加层给 7 个服务注入 `-javaagent:/app/jmx/jmx_prometheus_javaagent.jar=940x:/app/jmx/jmx-exporter.yml`，端口 9401–9407 并映射至宿主 |
| 需要堆内存、线程、GC 指标供告警规则使用 | `jmx-exporter.yml` 白名单 `java.lang:type=Memory/GarbageCollector/Threading/OperatingSystem`，输出 `jvm_memory_bytes_used/max`、`jvm_threads_current`、`jvm_gc_collection_seconds_sum` |
| Nacos v2.4.2 未暴露 `/nacos/actuator/prometheus` 返回 404 | 叠加层注入 `MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE=prometheus,health,info`，Nacos 指标纳入抓取 |
| Jenkins 构建按基础编排重建服务会丢失 javaagent 注入 | `deploy-ruoyi/Jenkinsfile` 的 Deploy 与 post failure 均追加 `-f observability/docker-compose.observability.yml`，版本切换与回滚保持 JMX 常驻 |

![Prometheus JVM 堆使用率曲线](证据截图/17-prometheus-jmx.png)

## 3. Grafana 仪表盘定制

| 问题 | 解决方案 |
|---|---|
| 需在一个入口关联指标与日志数据源 | Grafana Provisioning 自动注册 `Prometheus`（`prometheus-ruoyi`）与 `Loki`（`loki-ruoyi`）两个数据源 |
| 缺少面向 RuoYi-Cloud 的业务总览大盘 | 定制 `ruoyi-ops-custom`（14 面板）：目标在线数、JVM 在线数、CPU/内存仪表、主机趋势、7 服务 JVM 堆使用率、线程数、GC 耗时、抓取健康表、日志量、异常日志量与实时检索面板 |
| 主机细粒度指标面板不足 | 同步导入官方 1860 大盘 `node-exporter-full`（UID `rYdddlPWk`，28 面板），覆盖 CPU/内存/网络/磁盘/文件系统 |
| 展示验收需要免登录只读访问 | 开启 `GF_AUTH_ANONYMOUS_ENABLED=true`、`GF_AUTH_ANONYMOUS_ORG_ROLE=Viewer`，管理登录仍为 `admin/admin123` |

![Grafana 定制运维总览大盘](证据截图/18-grafana-custom.png)

![Grafana 官方 1860 主机大盘](证据截图/19-grafana-node-exporter.png)

## 4. 验证结果

- Prometheus Targets **10/10 UP**：`nacos`、`node-exporter`、`prometheus`、`ruoyi-jvm` 7 实例。
- JMX 9401–9407 宿主端点返回 200，7 条 JVM 堆使用率曲线均有真实数据。
- Grafana 两张大盘均加载真实指标，主机内存 85.8%、CPU 2.8%、JVM 堆 20%–50% 区间。
- 访问入口：Prometheus `http://127.0.0.1:9090/targets`；Grafana `http://127.0.0.1:3000/d/ruoyi-ops-custom/ruoyi-cloud?orgId=1`。
