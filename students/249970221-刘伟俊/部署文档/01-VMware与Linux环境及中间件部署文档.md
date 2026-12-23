# 部署文档 1：VMware 与 Linux 环境及中间件部署

学号：249970221　姓名：刘伟俊　环境负责人：赵启明

## 1. 目标

建立「Windows 宿主 + VMware/openKylin 编译环境 + Docker Desktop 容器运行环境」的双层部署底座，完成 MySQL、Redis 等中间件初始化，为 Nacos 与微服务提供运行依赖。

## 2. 虚拟化与 Linux 环境

| 项 | 实测值 |
|---|---|
| 虚拟化软件 | VMware Workstation（NAT 网段 `192.168.227.0/24`，宿主 VMnet8 `192.168.227.1`） |
| 虚拟机 | `D:\VM\openKylin-base.vmx`，8 vCPU / 4096 MB，NAT |
| 系统 | openKylin 3.0，主机名 `openkylin`，IP `192.168.227.100` |
| SSH | 用户 `cqie`，`~/.ssh/id_rsa` 公钥免密登录，已验证 `BatchMode=yes` 可重复直连 |
| 编译工具 | OpenJDK 17.0.11（含 javac）、Maven 3.9.16（`/opt/apache-maven-3.9.16`，软链 `/usr/local/bin/mvn`） |
| 镜像源 | `~/.m2/settings.xml` 配置阿里云 `maven.aliyun.com/repository/public` |

启动与登录命令：

```bash
"/d/vmrun.exe" start "D:\VM\openKylin-base.vmx" nogui
ssh -i ~/.ssh/id_rsa -o BatchMode=yes cqie@192.168.227.100 'java -version; mvn -v'
```

说明：openKylin 虚拟机承担源码编译与 Linux 环境验证；容器编排在 Windows Docker Desktop（WSL2 内核，等价 Linux 运行环境）执行，二者通过 SCP 传递编译产物。虚拟机未安装 Docker，sudo 需密码，故不将其作为容器宿主机。

## 3. 源码编译（Linux 侧）

```bash
# Windows 侧打包并传输
cd /d/task/MIX_LAB/cqie-ruoyi
tar -czf /tmp/ruoyi-cloud-src.tar.gz --exclude='.git' --exclude='.idea' --exclude='target' RuoYi-Cloud-springboot2
scp /tmp/ruoyi-cloud-src.tar.gz cqie@192.168.227.100:~/

# openKylin 侧编译
cd ~/work/RuoYi-Cloud-springboot2
MAVEN_OPTS=-Xmx1024m mvn -B -ntp clean package -DskipTests
```

结果：`BUILD SUCCESS`，23 个模块全部成功，耗时 1m56s。产出 7 个 assembly 分发包共 528.4 MB（`ruoyi-gateway` 78M、`ruoyi-auth` 74M、`ruoyi-system` 86M、`ruoyi-gen` 82M、`ruoyi-job` 82M、`ruoyi-file` 76M、`ruoyi-visual-monitor` 53M），汇集至 `~/work/dist/`，生成 `MANIFEST.txt` 的 sha256 校验清单。回传工作区 `build-ruoyi-cloud/` 后 `sha256sum -c MANIFEST.txt` 为 7/7 OK。

## 4. 中间件部署

编排目录：`deploy-ruoyi/docker-compose.yml`。为与造口业务栈（80/3306/6379）并存，宿主端口统一避让：

| 中间件 | 镜像 | 容器名 | 宿主端口 | 关键配置 |
|---|---|---|---|---|
| MySQL | `mysql:8.0` | `ruo-mysql` | 3308 | `utf8mb4`、`lower_case_table_names=1`、`mysql_native_password`、`max_connections=300`、`innodb_buffer_pool_size=256M` |
| Redis | `redis:7-alpine` | `ruo-redis` | 6380 | `--appendonly yes`，持久化卷 `redis-data` |
| Nacos | `nacos-server:v2.4.2` | `ruo-nacos` | 8848/9848/9849 | standalone + MySQL 配置库 `ry-config` |

MySQL 初始化脚本 `sql/00-init-databases.sh` 按库分流，分别导入 `ry-cloud`（业务库，含 `ry_20260417.sql` + `quartz.sql`）、`ry-config`（Nacos 配置库，含 `ry_config_docker.sql` 的 9 条配置）。镜像统一经 `docker.m.daocloud.io` 加速拉取。

```bash
cd deploy-ruoyi
docker compose up -d ruoyi-mysql
# 等待 healthy 后执行初始化
docker compose up -d
docker inspect -f '{{.State.Health.Status}}' ruo-mysql ruo-redis ruo-nacos
```

## 5. 验证与本机浏览器证据

- `ruo-mysql`、`ruo-redis`、`ruo-nacos` 健康检查均为 `healthy`；
- MySQL 两库初始化完成，Nacos 配置库可读到 9 条 `*-dev.yml` 配置；
- 通过 SSH 免密与 `mvn -v` 核验 Linux 编译环境可用。

**证据 1-1：Nacos 控制台配置管理页（证明 MySQL + Nacos 中间件已运行并加载 9 条配置）**

![Nacos 配置管理](证据截图/01-nacos-console.png)

**证据 1-2：运维监控大盘（证明 Prometheus/Node Exporter/Grafana 中间件链路运行，10s 刷新）**

![运维监控大盘](证据截图/06-grafana-dashboard.png)

## 6. 注意事项

1. 开机自启时 Docker Compose 按 `depends_on` 的 health 条件拉起服务；若 Nacos 尚未 healthy，微服务会抢跑导致注册为空，需执行 `docker compose up -d --force-recreate ruoyi-gateway ...` 重建微服务。
2. 虚拟机实际内存 3.3 Gi，低于容量规划 16 Gi 基准；编译需设 `MAVEN_OPTS=-Xmx1024m`，容器 JVM 堆上限设为 512M。
