# 部署文档 6：Docker 环境与 Docker Hub 部署过程

学号：249970221　姓名：刘伟俊　环境负责人：赵启明

## 1. 环境核验

| 项 | 实测值 |
|---|---|
| Docker Desktop | v4.33.0，GUI / Engine 均运行中 |
| Docker Engine | 29.10.2，linux/amd64（WSL2 等价 Linux 运行环境） |
| 资源配额 | CPU 16 核（16 GB 可用）、内存 7.45 GB 上限、磁盘 1006.85 GB 上限 |
| 当前编排栈 | `deploy-ruoyi`（11 容器）、`deploy-real`（4 容器）、`lab`（5 容器），共 20 容器 |
| CLI 路径 | `C:\Users\30128\AppData\Local\Programs\DockerDesktop\resources\bin\docker.exe` |

核验命令：

```bash
docker version --format 'Server={{.Server.Version}} Client={{.Client.Version}} OS={{.Server.Os}}/{{.Server.Arch}}'
docker ps -a --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
```

## 2. Docker Hub 连通性与镜像加速

| 端点 | 结果 | 说明 |
|---|---|---|
| `https://hub.docker.com` | HTTP 000 | 直连不可达 |
| `https://registry-1.docker.io/v2/` | HTTP 000 | 官方 Registry 直连不可达 |
| `https://docker.m.daocloud.io/v2/` | HTTP 401 | 加速端点可用（401 为 Registry 未认证标准响应） |

处理：在 `C:\Users\30128\.docker\daemon.json` 增加加速镜像源，所有基础镜像统一使用 Docker Hub 规范仓库名，经加速端点拉取：

```json
{
  "builder": { "gc": { "defaultKeepStorage": "20GB", "enabled": true } },
  "experimental": false,
  "registry-mirrors": ["https://docker.m.daocloud.io"]
}
```

> 修改 `daemon.json` 后需重启 Docker Desktop 使规范名拉取生效；当前已运行的镜像拉取统一使用 `docker.m.daocloud.io/...` 全路径，不影响现有栈。

**已拉取的 Docker Hub 官方/认证镜像**：

| 仓库 | Tag | 用途 |
|---|---|---|
| `library/mysql` | 8.0 | RuoYi 业务库与 Nacos 配置库 |
| `library/redis` | 7-alpine | 缓存、验证码、Token |
| `library/nginx` | alpine | 前端静态托管与反代 |
| `library/eclipse-temurin` | 8-jre-jammy | 微服务基础运行时 |
| `nacos/nacos-server` | v2.4.2 | 注册中心与配置中心 |
| `grafana/grafana` | 11.2.0 | 监控大盘 |
| `prom/prometheus` | v2.54.1 | 指标采集 |
| `prom/node-exporter` | v1.8.2 | 主机指标 |

**推送到个人 Docker Hub 仓库**（当前 `~/.docker/config.json` 的 `auths` 为空，未提供 Hub 账号凭据，故未执行推送；凭据就绪后按下列命令执行）：

```bash
docker login
docker tag ruoyi-gateway:1.0.0 <hub-username>/ruoyi-gateway:1.0.0
docker push <hub-username>/ruoyi-gateway:1.0.0
```

## 3. 实机截图证据

> 截图口径：采集前最小化其余所有窗口，仅截取目标窗口内容（含标题栏/标签栏，不含桌面背景与其他窗口）。

**证据 6-1：Docker Desktop 容器列表（造口业务栈与可观测栈、Engine running、资源配额）**

![Docker Desktop 容器总览](证据截图/08-docker-desktop-containers.png)

**证据 6-2：VMware openKylin 虚拟机实机登录画面（Linux 编译环境）**

![openKylin 实机画面](证据截图/10-vmware-openkylin.png)

**证据 6-3：本机浏览器 Nacos 配置管理页（基于 Docker Hub 镜像部署的中间件已加载 9 条配置）**

![Nacos 配置管理](证据截图/01-nacos-console.png)
