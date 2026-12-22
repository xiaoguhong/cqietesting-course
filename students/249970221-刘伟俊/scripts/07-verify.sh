#!/usr/bin/env bash
set -uo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
cd "$HERE/config"

echo "==> 容器状态"
docker compose ps

echo "==> 端口连通性"
for p in 80 8080 8848 3306 6379 9200 9201 9202 9203 9300 9100; do
  if curl -s -o /dev/null -m 3 "http://127.0.0.1:$p/"; then
    echo "  $p OK"
  else
    echo "  $p 无 HTTP 响应（数据库/Redis 可能正常，仅无 HTTP 服务）"
  fi
done

echo "==> MySQL 表数量"
docker exec ruoyi-mysql mysql -uroot -p"${MYSQL_ROOT_PASSWORD:-password}" -N -e \
  "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='ry-cloud';" 2>/dev/null || true

echo "==> Nacos 配置数量"
docker exec ruoyi-mysql mysql -uroot -p"${MYSQL_ROOT_PASSWORD:-password}" -N -e \
  "SELECT COUNT(*) FROM ry-config.config_info;" 2>/dev/null || true
