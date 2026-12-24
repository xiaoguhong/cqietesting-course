# 部署文档 2：Nacos 服务构建与部署

学号：249970221　姓名：刘伟俊　环境负责人：侯鑫磊

## 1. 目标

部署 Nacos 2.4.2 作为注册中心与配置中心，从 MySQL `ry-config` 库加载 RuoYi-Cloud 的 9 条配置，并为 7 个微服务提供注册发现能力。

## 2. 镜像与配置

- 镜像：`docker.m.daocloud.io/nacos/nacos-server:v2.4.2`，无自建镜像，官方镜像直接部署。
- 容器名：`ruo-nacos`，端口 `8848:8848`、`9848:9848`、`9849:9849`。
- 关键环境变量（见 `deploy-ruoyi/docker-compose.yml`）：

```yaml
MODE: standalone
SPRING_DATASOURCE_PLATFORM: mysql
MYSQL_SERVICE_HOST: ruoyi-mysql
MYSQL_SERVICE_DB_NAME: ry-config
MYSQL_SERVICE_USER: root
NACOS_AUTH_ENABLE: 'false'
TZ: Asia/Shanghai
```

健康检查：`curl -fsS http://127.0.0.1:8848/nacos/v1/console/health/readiness`，`interval=10s`、`retries=30`、`start_period=60s`。

## 3. 部署步骤

```bash
cd deploy-ruoyi
docker compose up -d --force-recreate ruoyi-nacos
for i in $(seq 1 25); do
  S=$(docker inspect -f '{{.State.Health.Status}}' ruo-nacos)
  [ "$S" = "healthy" ] && break
  sleep 4
done
curl -s "http://127.0.0.1:8848/nacos/v1/cs/configs?dataId=ruoyi-file-dev.yml&group=DEFAULT_GROUP"
```

配置来源：`sql/03-ry-config.sql`（即 `deliverables/config/nacos/ry_config_docker.sql`），已把数据库地址由 `localhost` 替换为容器服务名 `ruoyi-mysql`、`ruoyi-redis`，确保容器网络内可达。

## 4. 关键问题与处理

| 问题 | 根因 | 处理 |
|---|---|---|
| Nacos 首次启动失败 | v2.4.2 要求 `NACOS_AUTH_TOKEN` 为 base64 且解码后 ≥32 字节，原默认串仅 248 bit | 用 `openssl rand -base64 32` 生成合规密钥写入 `deploy-ruoyi/.env` |
| 微服务读配置/注册返回 403 `user not found` | 开启鉴权后微服务 `bootstrap.yml` 未配置 Nacos 账号密码 | 实训环境设 `NACOS_AUTH_ENABLE='false'`；生产环境应补齐账号密码并开启鉴权 |
| 开机自启后注册列表为空 | 微服务早于 Nacos ready 启动 | 按依赖顺序重建微服务容器 |

## 5. 验证与本机浏览器证据

- 配置读取：`GET /nacos/v1/cs/configs?dataId=ruoyi-file-dev.yml` 返回完整 YAML；
- 服务注册：`GET /nacos/v1/ns/service/list` 返回 `count=7`，7 个服务均 `healthyInstances=1`；
- 控制台：`http://127.0.0.1:8848/nacos/`，standalone 模式，提示「当前集群没有开启鉴权」。

**证据 2-1：Nacos 配置管理页，共 9 条配置**

![Nacos 配置列表](证据截图/01-nacos-console.png)

**证据 2-2：Nacos 服务列表，7 个微服务健康实例均为 1**

![Nacos 服务列表](证据截图/02-nacos-services.png)
