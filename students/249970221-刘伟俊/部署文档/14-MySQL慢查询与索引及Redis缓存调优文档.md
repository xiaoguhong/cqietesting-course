# MySQL 慢查询与索引及 Redis 缓存调优文档

> 学号：249970221 ｜ 姓名：刘伟俊 ｜ 环境：MySQL 8.0 / Redis 7.4.12 / RuoYi-Cloud（ry-cloud、ry-config）

## 一、问题与解决方案

### 问题 1：慢查询日志关闭，缺少 SQL 性能定位依据

**解决方案**

在 `deploy-ruoyi/docker-compose.yml` 的 `ruoyi-mysql.command` 追加参数：

```text
--slow-query-log=ON
--slow-query-log-file=/var/lib/mysql/slow.log
--long-query-time=0.1
--log-queries-not-using-indexes=ON
--log-slow-extra=ON
--performance-schema=ON
--max_connections=500
--innodb-buffer-pool-size=256M
```

`long_query_time=0.1` 为实训定位阈值（生产建议 1s），配合 `log_queries_not_using_indexes` 捕获未走索引语句。`slow.log` 落在 `mysql-data` 卷内，容器重建不丢失。

**实机分析结果**：共采集 33 条日志，最长 `Query_time=0.236569 s`，平均 0.026 s。高频语句为 Nacos 的 `SELECT username,password FROM users WHERE 1=1 LIMIT 0,2147483647`（16 次）以及 RuoYi 启动时全量加载 `sys_job`、`sys_dict_data`、`sys_config`；这些查询无过滤条件且表仅 1–29 行，属于设计预期的全量读取，无需额外建索引。

### 问题 2：业务高频过滤列缺索引，EXPLAIN 显示全表扫描

**解决方案**

新增幂等脚本 `deploy-ruoyi/sql/04-tuning-indexes.sql`（通过 `information_schema.STATISTICS` 判断索引是否存在后动态 `CREATE INDEX`），并挂载到 `00-init-databases.sh` 随库初始化执行。共补充 15 个索引：

| 表 | 新增索引 | 覆盖场景 |
|---|---|---|
| `sys_user` | `idx_user_name`、`idx_user_phone`、`idx_user_dept`、`idx_user_status` | 登录、按手机号/部门/状态检索 |
| `sys_config` | `idx_config_key` | 按 `config_key` 精确取配置 |
| `sys_dict_data` | `idx_dict_type_label(dict_type,dict_label)` | 字典类型与标签联合查询 |
| `sys_menu` | `idx_menu_parent` | 菜单树父节点查询 |
| `sys_notice` | `idx_notice_type_time` | 公告类型与时间范围 |
| `sys_job_log` | `idx_job_name_time` | 定时任务日志检索 |
| `sys_logininfor` | `idx_login_user_time`、`idx_login_ip_time` | 登录用户 / IP 与时间范围 |
| `sys_oper_log` | `idx_oper_name_time`、`idx_oper_title_time` | 操作审计按操作人/标题检索 |
| `sys_role_menu` / `sys_user_role` | `idx_role_menu_menu`、`idx_user_role_role` | 反向关联查询 |

**EXPLAIN 前后对比（ry-cloud 实机）**

| 查询 | 优化前 type / key | 优化后 type / key | 扫描行 |
|---|---|---|---|
| `sys_user WHERE user_name='admin'` | ALL / NULL | `ref` / `idx_user_name` | 2 → 1 |
| `sys_config WHERE config_key='sys.account.captchaEnabled'` | ALL / NULL | `ref` / `idx_config_key` | 1 → 1 |
| `sys_dict_data WHERE dict_type=... AND dict_label=...` | ALL / NULL | `ref` / `idx_dict_type_label` | 29 → 1 |
| `sys_menu WHERE parent_id=0` | ALL / NULL | `ref` / `idx_menu_parent` | 84 → 4 |
| `sys_logininfor WHERE user_name='admin' AND access_time>...` | ALL / NULL | `range` / `idx_sys_logininfor_lt` + `Using index condition` | 5 → 6（命中已有时间索引） |

执行 `ANALYZE TABLE` 刷新统计信息；索引脚本重复执行不报错。

### 问题 3：Redis 无内存上限与淘汰策略，持久化与慢日志未配置

**解决方案**

新增 `deploy-ruoyi/redis.conf` 并以 `redis-server /etc/redis/redis.conf` 启动：

| 配置项 | 取值 | 说明 |
|---|---|---|
| `maxmemory` / `maxmemory-policy` | 128mb / `allkeys-lru` | 超限按 LRU 淘汰，避免字典/配置等无 TTL 缓存占满导致写入 OOM |
| `maxmemory-samples` | 5 | LRU 采样精度与 CPU 开销平衡 |
| `appendonly` / `appendfsync` | yes / `everysec` | AOF 每秒刷盘，兼顾 RPO 与吞吐 |
| `save` | 900 1 / 300 10 / 60 10000 | RDB 定期快照，加快全量恢复 |
| `lazyfree-lazy-eviction/expire/server-del/user-flush` | yes | 后台异步释放大 key，降低主线程阻塞 |
| `slowlog-log-slower-than` / `slowlog-max-len` | 10000 μs / 128 | 记录超过 10ms 的慢命令 |
| `tcp-keepalive` / `hz` | 300 / 10 | 连接探测与过期键巡检频率 |

**缓存策略落地**：验证码 `captcha_codes:*` 短 TTL 一次性读取；登录令牌 `login_tokens:*` 由 RuoYi 设置约 9.8 小时 TTL（实机 `TTL=35233`）；字典与系统参数由业务注解管理，淘汰后自动回源 MySQL。

**实机验证**：`config get` 返回 `maxmemory=134217728`、`allkeys-lru`、`everysec`、`slowlog-log-slower-than=10000`、`lazyfree-lazy-eviction=yes`；业务运行期间 Key 数 422→1225，`keyspace_hits` 增长、`evicted_keys=0`。

## 二、截图证据

![Nginx / MySQL EXPLAIN / Redis 调优实机核验页](证据截图/26-mysql-redis-explain.png)

![Nginx stub_status 实机输出](证据截图/23-nginx-status.png)
