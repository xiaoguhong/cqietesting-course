# 部署文档 3：Gateway 与 Auth 服务构建与部署

学号：249970221　姓名：刘伟俊　环境负责人：赵启明

## 1. 目标

构建并部署 `ruoyi-gateway`（统一网关、路由转发、验证码）与 `ruoyi-auth`（登录认证、JWT 签发），打通前端 `/prod-api/` 到业务服务的鉴权链路。

## 2. 镜像构建

7 个微服务共用一套预编译镜像 `ruoyi-services:1.0.0`，通过 `SERVICE` 环境变量选择启动模块。构建上下文为 `deliverables/build/ruoyi-services/`，`Dockerfile.prebuilt` 采用单阶段 COPY，直接消费 openKylin 上 Maven 编译出的 7 个分发包，不依赖容器内 Maven 与 maven 基础镜像。

```bash
# 解压虚拟机回传的 7 个分发包到 prebuilt/
cd deliverables/build/ruoyi-services/prebuilt
for f in ../../../../build-ruoyi-cloud/*.tar.gz; do tar -xzf "$f"; done

# 构建镜像
cd deliverables/build/ruoyi-services
docker build -f Dockerfile.prebuilt -t ruoyi-services:1.0.0 .
```

基础镜像：`eclipse-temurin:8-jre-jammy`；启动脚本 `entrypoint.sh` 按 `$SERVICE` 执行对应模块的 `bin/start.sh`。实测构建耗时 26 秒。

## 3. 服务部署

```yaml
ruoyi-gateway:
  image: ruoyi-services:1.0.0
  environment:
    SERVICE: gateway
    SPRING_PROFILES_ACTIVE: dev
    SPRING_CLOUD_NACOS_DISCOVERY_SERVER_ADDR: ruoyi-nacos:8848
    SPRING_CLOUD_NACOS_CONFIG_SERVER_ADDR: ruoyi-nacos:8848
    JAVA_OPTS: -Xms128m -Xmx512m -Dfile.encoding=UTF-8 -Duser.timezone=Asia/Shanghai
  ports: ['8080:8080']
  depends_on:
    ruoyi-nacos: { condition: service_healthy }
    ruoyi-redis: { condition: service_healthy }

ruoyi-auth:
  <<: *java-env
  SERVICE: auth
  ports: ['9200:9200']
```

路由规则由 Nacos 配置 `ruoyi-gateway-dev.yml` 下发；验证码接口由 Gateway 生成并写入 Redis `captcha_codes:<uuid>`；登录由 Auth 校验后返回 `data.access_token`。

```bash
cd deploy-ruoyi
docker compose up -d --force-recreate ruoyi-gateway ruoyi-auth
```

## 4. 验证与本机浏览器证据

| 验证项 | 结果 |
|---|---|
| 容器状态 | `ruo-gateway`、`ruo-auth` 均 Up |
| Nacos 注册 | `ruoyi-gateway`、`ruoyi-auth` 健康实例 1/1 |
| 验证码接口 | `GET http://127.0.0.1:8090/prod-api/code` → HTTP 200 |
| 登录接口 | `POST /prod-api/auth/login` 使用 Redis 中答案 → 成功返回 `access_token`（218 字符） |
| 鉴权业务接口 | 带 `Authorization: Bearer <access_token>` 调 `/system/user/list` → code 200 |

**证据 3-1：若依登录页（验证码由 Gateway 生成，提交至 Auth 认证）**

![若依登录页](证据截图/03-ruoyi-login.png)

**证据 3-2：登录后的后台首页（Auth 鉴权通过，路由由 Gateway 下发）**

![若依后台首页](证据截图/04-ruoyi-home.png)
