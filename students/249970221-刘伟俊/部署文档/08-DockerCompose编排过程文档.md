# 部署文档 8：Docker Compose 编排过程

学号：249970221　姓名：刘伟俊　环境负责人：侯鑫磊

## 1. 编排层次

采用「基线编排 + 覆盖层」的分层结构，四层配置文件位于 `deliverables/config/`：

| 文件 | 作用 | 服务数 |
|---|---|---|
| `docker-compose.yml` | RuoYi 核心基线（MySQL/Redis/Nacos/Gateway/Auth/5 微服务/Nginx） | 11 |
| `docker-compose.observability.yml` | Prometheus/Grafana/AlertManager/Loki/Promtail/Node Exporter | 8 |
| `docker-compose.jenkins.yml` | Jenkins 持续集成 | 1 |
| `docker-compose.ai.yml` | Ollama / vLLM 本地大模型（预留） | 1 |

实机侧 `deploy-ruoyi/` 为独立运行编排，与造口业务栈 `deploy-real/`（4 容器）、实验栈 `lab/`（5 容器）并存，端口全面避让：

| 组件 | 宿主端口 | 组件 | 宿主端口 |
|---|---|---|---|
| Nginx（前端） | 8090 | Gateway | 8080 |
| MySQL | 3308 | Auth | 9200 |
| Redis | 6380 | System / Gen / Job | 9201 / 9202 / 9203 |
| Nacos | 8848 / 9848 / 9849 | File / Monitor | 9300 / 9100 |

## 2. 覆盖层编排

`deploy-ruoyi/docker-compose.images.yml` 将 7 个微服务指向独立镜像，叠加启动命令：

```bash
cd deploy-ruoyi
docker compose -f docker-compose.yml -f docker-compose.images.yml config --services   # 校验 11 服务
docker compose -f docker-compose.yml -f docker-compose.images.yml up -d --force-recreate \
  ruoyi-gateway ruoyi-auth ruoyi-system ruoyi-gen ruoyi-job ruoyi-file ruoyi-monitor ruoyi-nginx
```

依赖控制：`ruoyi-nacos` 依赖 `ruoyi-mysql` 的 `service_healthy`；7 个微服务依赖 `ruoyi-nacos` 与 `ruoyi-redis` 的 `service_healthy`；`ruoyi-nginx` 依赖 `ruoyi-gateway`。统一网络 `ruo-net`（bridge），持久化卷 `mysql-data`、`redis-data`、`nacos-logs`、`upload-data`。

**编排过程出现的问题与处理**：

1. **开机自启抢跑**：Docker Desktop 自启时微服务早于 Nacos ready 启动，注册列表 `count=0`、验证码接口 502。等待 `ruo-nacos` healthy 后按依赖重建微服务恢复 `count=7`。
2. **Nacos 鉴权与 bootstrap 不一致**：开启鉴权后微服务读配置/注册 403，实训环境设 `NACOS_AUTH_ENABLE='false'`；生产环境应在 `bootstrap.yml` 补齐账号密码。
3. **Nginx DNS 缓存**：镜像切换重建 Gateway 后 Nginx 仍指向旧容器 IP，重建 `ruo-nginx` 刷新解析后恢复。

## 3. 编排验证结果

| 验证项 | 结果 |
|---|---|
| `compose config --services` | 11 个服务，叠加覆盖层解析出 7 个独立镜像 |
| 容器状态 | `deploy-ruoyi` 11 个全 Up；MySQL/Redis/Nacos `healthy` |
| Nacos 注册 | `count=7`，7 个服务健康实例 1/1 |
| 前端与代理 | `GET /` 200；`GET /prod-api/code` 200 |
| 登录与业务 | `admin/admin123` 登录 code 200、`access_token` 218 字符；用户列表返回 admin、ry |

## 4. 实机截图证据

> 截图口径：采集前最小化其余所有窗口，仅截取目标窗口内容（含标题栏/标签栏，不含桌面背景与其他窗口）。

**证据 8-1：Docker Desktop 展开 deploy-ruoyi 编排栈（实机容器与镜像运行状态）**

![Docker Compose 编排栈实机画面](证据截图/09-docker-compose-containers.png)

**证据 8-2：本机浏览器 Nacos 服务列表（7 个微服务全部注册且健康）**

![Nacos 服务列表](证据截图/02-nacos-services.png)

**证据 8-3：本机浏览器用户管理页（编排链路端到端可用）**

![用户管理](证据截图/05-ruoyi-user.png)
