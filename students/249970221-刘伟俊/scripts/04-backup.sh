#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
BACKUP_DIR="${1:-$HERE/backups}"
STAMP="$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BACKUP_DIR"

# 从 .env 读取密码
set -a
. "$HERE/config/.env"
set +a

echo "==> 备份 ry-cloud 与 ry-config"
docker exec ruoyi-mysql mysqldump -uroot -p"$MYSQL_ROOT_PASSWORD" \
  --single-transaction --routines --triggers --databases ry-cloud ry-config \
  > "$BACKUP_DIR/mysql-$STAMP.sql"

echo "==> 备份上传文件"
VOL="$(docker volume ls -q | grep 'upload-data' | head -1 || true)"
if [ -n "$VOL" ]; then
  docker run --rm -v "$VOL:/data" -v "$BACKUP_DIR:/backup" alpine \
    tar czf "/backup/upload-$STAMP.tar.gz" -C /data .
else
  echo "未找到 upload-data 卷，跳过"
fi

echo "==> 备份完成: $BACKUP_DIR"
