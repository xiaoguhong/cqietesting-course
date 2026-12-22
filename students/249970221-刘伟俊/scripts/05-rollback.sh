#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
BACKUP_FILE="${1:-}"
if [ -z "$BACKUP_FILE" ] || [ ! -f "$BACKUP_FILE" ]; then
  echo "用法: bash 05-rollback.sh <备份的 mysql-*.sql>"
  exit 1
fi

set -a
. "$HERE/config/.env"
set +a

echo "==> 停止应用服务"
cd "$HERE/config"
docker compose stop ruoyi-gateway ruoyi-auth ruoyi-system ruoyi-gen ruoyi-job ruoyi-file ruoyi-monitor ruoyi-nginx || true

echo "==> 恢复数据库"
docker exec -i ruoyi-mysql mysql -uroot -p"$MYSQL_ROOT_PASSWORD" < "$BACKUP_FILE"

echo "==> 重启服务"
docker compose start ruoyi-gateway ruoyi-auth ruoyi-system ruoyi-gen ruoyi-job ruoyi-file ruoyi-monitor ruoyi-nginx

echo "==> 回滚完成"
