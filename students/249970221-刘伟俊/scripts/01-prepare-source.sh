#!/usr/bin/env bash
set -euo pipefail

# 把工程源码复制到构建上下文
SRC_ROOT="${1:-/d/task/MIX_LAB/cqie-ruoyi}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"

echo "==> 后端源码: $SRC_ROOT/RuoYi-Cloud-springboot2"
rm -rf "$HERE/build/ruoyi-services/backend"
mkdir -p "$HERE/build/ruoyi-services/backend"
cp -a "$SRC_ROOT/RuoYi-Cloud-springboot2/." "$HERE/build/ruoyi-services/backend/"

echo "==> 前端源码: $SRC_ROOT/RuoYi-Cloud-Vue3-master"
# Vue3 工程不含 Dockerfile / nginx.conf，直接复制到 build/frontend 根目录即可
for item in "$SRC_ROOT/RuoYi-Cloud-Vue3-master"/*; do
  base="$(basename "$item")"
  rm -rf "$HERE/build/frontend/$base"
  cp -a "$item" "$HERE/build/frontend/$base"
done

echo "==> 初始化 SQL"
mkdir -p "$HERE/config/sql"
cp -a "$SRC_ROOT/RuoYi-Cloud-springboot2/sql/ry_20260417.sql" "$HERE/config/sql/"
cp -a "$SRC_ROOT/RuoYi-Cloud-springboot2/sql/quartz.sql" "$HERE/config/sql/"
cp "$HERE/config/nacos/ry_config_docker.sql" "$HERE/config/sql/"

echo "==> 准备完成"
