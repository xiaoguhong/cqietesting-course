# AlertManager 告警通知对接（钉钉 / 邮件）

> 截图口径：先最小化其余窗口，仅截取目标窗口内容（含标题栏，无桌面背景与其他窗口）。

## 1. AlertManager 部署与告警规则

| 问题 | 解决方案 |
|---|---|
| Prometheus 仅产生告警事件，缺分级路由与抑制 | 部署 `ruo-alertmanager:9093`，`group_wait=10s`、`group_interval=30s`、`repeat_interval=4h`，critical 走 `critical` 接收者（1h 重复），同实例 critical 抑制 warning |
| 需覆盖主机、JVM 与业务强依赖 | `alert.rules.yml` 定义 7 条规则：`TargetDown`、`HighCpuUsage`、`HighMemoryUsage`、`HighDiskUsage`、`JvmHeapHigh`、`JvmGcPauseHigh`、`BusinessServiceDown` |

![AlertManager 告警列表](证据截图/21-alertmanager-alerts.png)

## 2. 钉钉通知对接

| 问题 | 解决方案 |
|---|---|
| 钉钉自定义机器人要求 `msgtype=markdown` 消息体，AlertManager webhook 原生 JSON 直接推送会静默失败 | 增加 `observability/notify-sink.py` 监听 `8060/dingtalk`，将 AlertManager 事件转为钉钉 markdown 消息；告警接收台同端口展示已送达消息，不新增容器 |
| 实训环境无真实机器人 token，需保留可切换的正式对接方式 | 设置环境变量 `DINGTALK_WEBHOOK=https://oapi.dingtalk.com/robot/send?access_token=<token>` 即自动转发真实机器人；`alertmanager.yml` 中 `webhook_configs` 指向 `http://host.docker.internal:8060/dingtalk` |

## 3. 邮件通知对接

| 问题 | 解决方案 |
|---|---|
| 无企业 SMTP 凭据时无法验证邮件通道 | `notify-sink.py` 内置 SMTP 调试接收端（1025），AlertManager 原生 `email_configs` 将告警邮件投递至此并落盘留证 |
| 上线需切换正式邮箱 | 替换 `alertmanager.yml` 的 `smtp_smarthost`、`smtp_from`、`smtp_auth_username`、`smtp_auth_password`、`smtp_require_tls: true` 与 `to`，重启 `ruo-alertmanager` 生效 |

![钉钉与邮件通知接收台](证据截图/22-notify-dingtalk-email.png)

## 4. 调试过程（问题 + 解决方案）

| 问题 | 解决方案 |
|---|---|
| Nacos 未暴露 actuator 指标触发 `TargetDown` 与 `BusinessServiceDown` 两条临界告警 | 启用 `MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE` 后指标恢复，AlertManager 自动发送 `RESOLVED` 恢复通知并抑制关联告警 |
| 通知接收端重启后页面历史丢失 | 启动时从 `notifications.log` 回填最近 50 条记录，钉钉与邮件分区展示 |
| 宿主机内存使用率 85.8% 触发 `HighMemoryUsage` | 规则按真实阈值触发，告警在 AlertManager 与钉钉/邮件同步可见，用于验证通道有效 |

## 5. 验证结果

- 告警页可见真实 firing 告警 `HighMemoryUsage`（`severity=warning`、`instance=ruo-node-exporter:9100`）。
- 钉钉通道与邮件通道均实际收到 `FIRING` 与 `RESOLVED` 通知，含 `TargetDown`、`BusinessServiceDown`、`HighMemoryUsage` 等事件。
- 访问入口：AlertManager `http://127.0.0.1:9093/#/alerts`；通知接收台 `http://127.0.0.1:8060/`。
