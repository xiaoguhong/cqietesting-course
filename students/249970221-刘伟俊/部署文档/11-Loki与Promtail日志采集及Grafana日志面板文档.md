# Loki + Promtail 部署、日志采集配置与 Grafana 日志面板集成

> 截图口径：先最小化其余窗口，仅截取目标窗口内容（含标题栏，无桌面背景与其他窗口）。

## 1. Loki 与 Promtail 部署

| 问题 | 解决方案 |
|---|---|
| 容器日志分散在 Docker 日志驱动中，检索与关联困难 | 部署 `ruo-loki:3100`（TSDB 文件系统存储，保留 168h，摄入 10 MB/s），复用 `deploy-ruoyi_ruo-net` 网络；编排见 `deploy-ruoyi/observability/docker-compose.observability.yml` |
| 需要按容器自动发现并推送日志 | 部署 `ruo-promtail`，只读挂载 `/var/run/docker.sock`，映射 `9081:9080` 便于查看 targets；`positions` 独立卷避免重启重复采集 |

## 2. 日志采集配置

| 问题 | 解决方案 |
|---|---|
| 日志需带容器、环境与服务维度便于过滤 | `promtail-config.yml` 使用 `docker_sd_configs`（refresh 5s），`keep` 正则 `/(ruo-.*)` 仅采集若依栈，重写 `container`、`stream`、`job=ruoyi-cloud`、`env=ruoyi-cloud-lab` 标签 |
| JSON 格式业务日志的级别字段未结构化 | Pipeline 增加 `json` 提取 `level` 并写入标签，支持按级别检索；非 JSON 文本按原样入库 |
| 容器重建瞬间 Promtail 推送空标签批次被 Loki 返回 400 | 重启 `ruo-promtail` 重新获取容器元数据，错误消失，17+ 条容器日志流全部建立 |

## 3. Grafana 日志面板集成

| 问题 | 解决方案 |
|---|---|
| 指标大盘与日志检索割裂 | Provisioning 注册 `Loki` 数据源（UID `loki-ruoyi`），在 `ruoyi-ops-custom` 中增加 4 个日志面板：容器日志量、ERROR/WARN 量、实时日志检索、异常日志检索 |
| 观测组件自身查询日志淹没业务日志 | LogQL 增加 `container!~"ruo-loki|ruo-grafana|ruo-promtail"` 排除自观测噪音，保留 `ruo-gateway`、`ruo-nginx` 等业务日志 |
| Grafana 11.2 匿名只读下 Explore 复杂 URL 被重定向 | 改用单面板视图 `viewPanel=13` 直达 Loki 日志面板，保留容器与流标签、时间戳与日志正文 |

![Grafana Loki 实时日志检索面板](证据截图/20-grafana-loki-logs.png)

## 4. 验证结果

- Loki `/ready` 返回 `ready`，自动发现 17+ 条 `ruo-*` 容器日志流。
- 触发前端与验证码请求后，实时日志面板可见 `ruo-gateway` 的 `ERROR GatewayExceptionHandler` 与 `ruo-nginx` 的 access 日志，标签与时间正确。
- 访问入口：Grafana 日志面板 `http://127.0.0.1:3000/d/ruoyi-ops-custom/ruoyi-cloud?orgId=1&viewPanel=13`；Loki `http://127.0.0.1:3100/ready`。
