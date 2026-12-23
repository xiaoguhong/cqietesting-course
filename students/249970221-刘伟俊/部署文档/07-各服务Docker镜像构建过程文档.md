# 部署文档 7：各服务 Docker 镜像构建过程

学号：249970221　姓名：刘伟俊　环境负责人：赵启明

## 1. 构建策略

先由 openKylin 虚拟机 `mvn -B -ntp clean package -DskipTests` 产出 7 个 assembly 分发包，再在 Windows Docker Desktop 用参数化模板 `deliverables/build/ruoyi-services/Dockerfile.service` 为每个微服务构建**独立镜像**。

- 基础镜像：`eclipse-temurin:8-jre-jammy`（341 MB，7 个镜像共享基础层）
- 构建参数：`SERVICE`（对应 `entrypoint.sh` 的启动分支）与 `MODULE_DIR`（分发包目录名，`monitor` 对应 `ruoyi-visual-monitor`）
- JVM 参数：`-Xms128m -Xmx512m -Dfile.encoding=UTF-8 -Duser.timezone=Asia/Shanghai`

## 2. 构建命令

```bash
cd deliverables/build/ruoyi-services
for pair in "gateway:ruoyi-gateway" "auth:ruoyi-auth" "system:ruoyi-system" \
            "gen:ruoyi-gen" "job:ruoyi-job" "file:ruoyi-file" \
            "monitor:ruoyi-visual-monitor"; do
  SVC=${pair%%:*}; DIR=${pair##*:}
  docker build -f Dockerfile.service \
    --build-arg SERVICE="$SVC" --build-arg MODULE_DIR="$DIR" \
    -t "ruoyi-$SVC:1.0.0" .
done
```

7 个镜像全部构建成功，总耗时 56 秒：

| 镜像 | 大小 | 对应分发包 |
|---|---|---|
| `ruoyi-gateway:1.0.0` | 511 MB | `ruoyi-gateway.tar.gz` |
| `ruoyi-auth:1.0.0` | 502 MB | `ruoyi-auth.tar.gz` |
| `ruoyi-system:1.0.0` | 528 MB | `ruoyi-system.tar.gz` |
| `ruoyi-gen:1.0.0` | 518 MB | `ruoyi-gen.tar.gz` |
| `ruoyi-job:1.0.0` | 520 MB | `ruoyi-job.tar.gz` |
| `ruoyi-file:1.0.0` | 506 MB | `ruoyi-file.tar.gz` |
| `ruoyi-monitor:1.0.0` | 455 MB | `ruoyi-visual-monitor.tar.gz` |

另保留共用镜像 `ruoyi-services:1.0.0`（1.52 GB）与造口业务镜像 `ostomy-app:1.0.0`（505 MB）作为回滚基线。`Dockerfile`（容器内 Maven 多阶段构建）与 `Dockerfile.prebuilt`（单阶段共用镜像）均保留，分别对应不同构建路径。

## 3. 镜像切换与验证

通过 `deploy-ruoyi/docker-compose.images.yml` 覆盖层将 7 个微服务容器切换至独立镜像，`docker ps` 核验每个容器的 `Image` 字段均为 `ruoyi-<service>:1.0.0`；Nacos 注册 7 个服务健康实例均为 1/1，验证码接口 HTTP 200，登录返回 `access_token`（218 字符）。

**切换过程出现的问题与处理**：容器重建后 Nginx 缓存了 Gateway 重建前的容器 IP（日志 `connect() failed (111: Connection refused) ... upstream: 172.20.0.4:8080`），而直连 `127.0.0.1:8080/code` 返回 200、Nacos 实例为 `172.20.0.3:8080`。执行 `docker compose -f docker-compose.yml -f docker-compose.images.yml up -d --force-recreate ruoyi-nginx` 刷新 DNS 缓存后恢复。

## 4. 实机截图证据

> 截图口径：采集前最小化其余所有窗口，仅截取目标窗口内容（含标题栏/标签栏，不含桌面背景与其他窗口）。

**证据 7-1：Docker Desktop 展开 deploy-ruoyi 栈（容器列表可见 `ruoyi-file:1`、`ruoyi-job:1`、`ruoyi-syste...` 独立镜像）**

![独立镜像运行实机画面](证据截图/09-docker-compose-containers.png)

**证据 7-2：本机浏览器 Nacos 服务列表（7 个独立镜像服务全部健康）**

![Nacos 服务列表](证据截图/02-nacos-services.png)

**证据 7-3：本机浏览器若依登录页（镜像切换后前端与验证码链路正常）**

![若依登录页](证据截图/03-ruoyi-login.png)
