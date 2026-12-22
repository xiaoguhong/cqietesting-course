#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
cd "$HERE/config"

echo "==> 检查 .env"
[ -f .env ] || cp .env.example .env

echo "==> 构建镜像"
docker compose build --pull

echo "==> 启动服务"
docker compose up -d --remove-orphans

echo "==> 查看状态"
docker compose ps
