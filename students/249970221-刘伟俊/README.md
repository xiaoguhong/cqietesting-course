# 刘伟俊 · 249970221（软件运维方向）

## 基本信息

| 项目     | 内容                                                           |
| ------ | ------------------------------------------------------------ |
| 学号     | 249970221                                                    |
| 姓名     | 刘伟俊                                                          |
| GitHub | <https://github.com/xiaoguhong>                              |
| 实训方向   | 软件运维方向（课程代码 20251074）                                        |
| 指导老师   | 侯鑫磊                                                          |
| 技术底座   | RuoYi-Cloud-springboot2 + RuoYi-Cloud-Vue3-master            |
| 目标环境   | 单机 OpenKylin 虚拟机 / Docker Desktop（引擎 29.10.2、Compose v5.8.1） |

## 交付物

以 `diagrams/部署架构图.svg` 为架构基准，四层 compose 叠加后共 **19 个容器**。

| 序号 | 任务         | 交付物                                                |
| -- | ---------- | -------------------------------------------------- |
| 1  | 系统需求分析     | `00-系统需求分析.md`                                     |
| 2  | 容量规划       | `01-容量规划方案.md`                                     |
| 3  | 部署网络架构     | `02-部署架构设计.md`、`diagrams/部署架构图.svg`                |
| 4  | 运维方案       | `03-运维方案与计划表.md`（含 SLA/SLO、监控告警、备份容灾、故障判断树）        |
| 5  | 部署运维计划表    | `04-部署运维计划表.md`                                    |
| 6  | 项目部署手册     | `05-项目部署手册.md`                                     |
| 7  | 性能优化       | `docs/06-性能优化方案.md`                                |
| 8  | 可观测体系      | `docs/07-可观测体系说明.md`                               |
| 9  | 新旧栈差异      | `docs/08-新旧栈差异说明.md`                               |
| 10 | 大模型与 AI 运维 | `docs/10-大模型本地化与AI运维方案.md`                         |
| 11 | 答辩汇报       | `09-答辩汇报大纲.md`、`答辩三问自问自答.md`                       |
| 12 | 实机部署与调优过程  | `部署文档/01~16-*.md`（含 `证据截图/` 30 张本机浏览器实机截图与压测 JSON） |
| 13 | 过程记录与进度表   | `过程记录/`、`对话记录/`（14 个工作日）、`项目进度计划表-249970221-刘伟俊.xlsx` |

**配置与脚本**

- `config/`：`docker-compose.yml` 基础层、`docker-compose.observability.yml` 可观测层、`docker-compose.ai.yml` AI 层、`docker-compose.jenkins.yml` CI/CD 层，以及 Prometheus / 告警规则 / AlertManager / Loki / Promtail / Grafana / JMX / Nacos 初始化 SQL 等。
- `build/`：Java 服务与 Vue3 前端的 Dockerfile、entrypoint、nginx.conf（源码副本不入库，由 `scripts/01-prepare-source.sh` 从工程目录复制）。
- `scripts/`：源码准备、部署、可观测、备份、数据恢复、JMX Agent、验证、**服务级按 tag 回滚**共 8 个脚本。
- `deploy-ruoyi/`：实机部署与调优配置（Nginx 并发与 gzip_static、G1GC 与 JMX 叠加层、MySQL 慢查询与 15 个索引、Redis 内存与淘汰策略、Jenkins Pipeline 与通知适配器）；`ai/` 含本地大模型监控 Exporter、报告书生成与 AI 辅助运维脚本、vLLM 生产编排。

## 关键设计约定

1. 端口：`ruoyi-monitor` 占 9100，Node Exporter 宿主机映射 9101，JMX 9401–9407，避免冲突。
2. 告警：钉钉（经 System 转发接口）+ 邮件（原生 SMTP），凭证不入仓库。
3. 故障处置：优先单服务 `restart` 或按 tag 回滚；仅 Docker 引擎异常才重启 Docker；改配置须 `up -d` 重建。
4. AI 推理区为弱依赖，不可用时降级转人工，不影响随访业务主流程。

## 说明

- 本任务为运维方向，与课程仓库默认的测试用例协作目录不同；交付物按运维实训要求组织，统一放在本学生目录下。
- `造口系统运维实训答辩.pptx` 为切换到 RuoYi-Cloud 新栈之前的旧版归档材料，仅供对照，不作为本次答辩依据。
- 性能指标以实机压测与监控数据为准，来源与采集命令在部署文档中标注，未实测项仍标注"目标/待演练"。

## 提交记录

- 2026-12-21：初版（造口单体栈）全套交付物，已归档到本地 `archive-stoma-deliverables/`。
- 2026-12-22：切换到 RuoYi-Cloud 微服务栈；重做架构图与系统需求分析，校准容量规划、运维方案、计划表与部署手册；补齐钉钉/邮件告警、镜像 tag 版本化与服务级回滚、大模型与 AI 运维方案。
- 2026-12-23：完成实机部署全链路（VMware/Linux、中间件、Nacos/Gateway/Auth/各微服务、Nginx+Vue3、Docker 镜像与 Compose、Jenkins Pipeline #6 SUCCESS）与可观测栈（Prometheus/Node Exporter/JMX、Loki/Promtail、AlertManager 钉钉/邮件）；完成 Nginx 并发、JVM G1GC、MySQL 慢查询与索引、Redis 缓存策略四项调优，同步 14 份过程文档、24 张实机截图与答辩三问。
- 2026-12-24：完成本地大模型部署（`qwen3:8b` 替换原默认模型，本机 GPU 100% 推理）、vLLM 生产替代编排、Ollama Prometheus Exporter 与 Grafana 大模型监控大盘、AI 告警规则及实机巡检报告书生成；同步 16 份过程文档、30 张实机截图。
