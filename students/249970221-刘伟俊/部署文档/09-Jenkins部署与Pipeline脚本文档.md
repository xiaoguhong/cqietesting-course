# Jenkins 部署与 Pipeline 脚本文档

> 截图口径：先最小化其余窗口，仅截取目标窗口内容（含标题栏，无桌面背景与其他窗口）。

## 1. Jenkins 部署

| 问题 | 解决方案 |
|---|---|
| 8081 已被造口业务应用 `ostomy-app` 占用 | Jenkins 对外改用 `8082:8080`，从节点端口 `50000:50000`；编排见 `deploy-ruoyi/docker-compose.jenkins.yml`，并挂入 `deploy-ruoyi_ruo-net` 与 Docker Socket |
| 官方 `jenkins/jenkins:lts-jdk17` 无 docker CLI 与 compose 插件，无法驱动宿主机构建 | 新增 `deploy-ruoyi/jenkins/Dockerfile.jenkins`，多阶段从 `docker:27-cli` 注入 `docker 27.5.1` 与 Compose `v2.33.0`，生成 `ruoyi-jenkins:1.0.0` |
| 首次启动无 Pipeline 插件、需解锁与手工建任务 | 用 `jenkins-plugin-cli` 安装 `workflow-aggregator`、`git`、`docker-workflow`；`init.groovy.d/01-bootstrap.groovy` 关闭内网鉴权并自动注册 `ruoyi-cicd` Pipeline 任务，每次重启同步最新 Jenkinsfile |

![Jenkins 构建成功页](证据截图/12-jenkins-build-success.png)

## 2. Pipeline 脚本编写

实机主线脚本为 `deploy-ruoyi/Jenkinsfile`（架构基线 `deliverables/config/Jenkinsfile` 保留供对照）。版本化镜像覆盖层为 `deploy-ruoyi/docker-compose.tag.yml`。

| 阶段 | 内容 |
|---|---|
| Checkout | 校验编排、覆盖层与 `Dockerfile.service` 就位，输出 `IMAGE_TAG=1.0.${BUILD_NUMBER}` |
| Build Images | 按 7 个微服务逐个构建 `ruoyi-{gateway,auth,system,gen,job,file,monitor}:${IMAGE_TAG}` |
| Deploy | `IMAGE_TAG=${IMAGE_TAG} docker compose -f docker-compose.yml -f docker-compose.tag.yml up -d --force-recreate` 切换版本 |
| Verify | 等待网关监听 8080 → 校验 Nacos 注册数 7 → 校验前端 `/` 与 `/prod-api/code` |
| post success | 把本次 tag 写入 `deploy-ruoyi/.env` 的 `LAST_SUCCESS_TAG` |
| post failure | 读取 `LAST_SUCCESS_TAG` 回退镜像版本并重建，**禁止 `docker compose down`** 放大故障 |

![Pipeline 阶段执行记录](证据截图/15-jenkins-pipeline-steps.png)

![任务构建历史](证据截图/13-jenkins-job-history.png)

## 3. 调试过程（问题 + 解决方案）

| 问题 | 解决方案 |
|---|---|
| `timestamps()` 报 `Invalid option type` | 未安装 timestamper 插件，移除该 option |
| 容器内执行 `docker compose` 报未知命令（exit 125） | Dockerfile 注入 `/usr/local/lib/docker/cli-plugins/docker-compose` |
| 7 次构建重复发送 625 MB 上下文，单次流水线近 7 分钟 | 按服务精简上下文到约 80 MB（`prebuilt/<module>` + Dockerfile + entrypoint），全流程降到约 2 分钟 |
| Jenkins 容器内 compose 重建 nginx 报 `mount src=/workspace/deploy-ruoyi/nginx.conf ... not a directory` | 新增 `Dockerfile.nginx` 将 `nginx.conf` 与 `frontend/` 打包进 `ruoyi-nginx:1.0.0`，消除宿主机文件挂载 |
| 网关重建后 Nginx 缓存旧容器 IP 返回 502 | `nginx.conf` 改用 `resolver 127.0.0.11 valid=5s` 与变量 `proxy_pass http://$backend/`，动态解析网关 IP |
| Verify 阶段 `curl http://127.0.0.1:8848` 失败 | Jenkins 容器在 `ruo-net` 内，127.0.0.1 指向自身；改用 `ruo-nacos:8848`、`ruo-nginx` |
| 网关 Spring Boot 启动约 25 秒，Verify 立即探活返回 502 | 先轮询 `ruo-gateway:8080/code` 就绪，再验 Nacos 与前端 |

![构建 #6 控制台 Finished: SUCCESS](证据截图/14-jenkins-console-success.png)

## 4. 验证结果

- 构建 `#6` **SUCCESS**，耗时 2 分 7 秒，生成 7 个 `1.0.6` 版本镜像。
- Nacos 注册服务数 `7`，前端首页与验证码接口均 `200`，`LAST_SUCCESS_TAG=1.0.6` 已写入。
- 构建 `#4`、`#5` 失败时 `post failure` 分支实际执行了按上一 tag 回滚，回滚链路有效。
- 访问入口：`http://127.0.0.1:8082/job/ruoyi-cicd/`（内网免登录，保留单窗口展示）。
