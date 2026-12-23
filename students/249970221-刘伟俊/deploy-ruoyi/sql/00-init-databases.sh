#!/bin/sh
set -e
# 按库名分流初始化：业务库 ry-cloud 与 Nacos 配置库 ry-config 分开导入
mysql -uroot -p"$MYSQL_ROOT_PASSWORD" <<'SQL'
CREATE DATABASE IF NOT EXISTS `ry-cloud` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
CREATE DATABASE IF NOT EXISTS `ry-config` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
SQL
mysql -uroot -p"$MYSQL_ROOT_PASSWORD" ry-cloud < /docker-entrypoint-initdb.d/sql/01-ry-cloud.sql
mysql -uroot -p"$MYSQL_ROOT_PASSWORD" ry-cloud < /docker-entrypoint-initdb.d/sql/02-quartz.sql
mysql -uroot -p"$MYSQL_ROOT_PASSWORD" ry-config < /docker-entrypoint-initdb.d/sql/03-ry-config.sql
mysql -uroot -p"$MYSQL_ROOT_PASSWORD" ry-cloud < /docker-entrypoint-initdb.d/sql/04-tuning-indexes.sql
echo "INIT_DB_DONE: ry-cloud + ry-config + tuning indexes"
