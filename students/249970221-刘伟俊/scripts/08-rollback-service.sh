#!/usr/bin/env bash
# 服务级版本回滚：按镜像 tag 回滚单服务 / 整栈，不动数据卷、不重启 Docker 引擎。
# 对应 03-运维方案与计划表.md §7 故障判断树「版本回滚」分支。
#
# 用法：
#   bash 08-rollback-service.sh --list                  查看当前 tag 与各服务镜像
#   bash 08-rollback-service.sh <服务名> <tag>          回滚单个服务到指定 tag
#   bash 08-rollback-service.sh --all <tag>             整栈回滚到指定 tag
# 示例：
#   bash 08-rollback-service.sh ruoyi-system 1.0.3
#   bash 08-rollback-service.sh --all 1.0.3
set -euo pipefail

HERE="$(cd "$(dirname "$0")/.." && pwd)"
CFG="$HERE/config"
COMPOSE="docker compose -f $CFG/docker-compose.yml"
[ -f "$CFG/docker-compose.observability.yml" ] && COMPOSE="$COMPOSE -f $CFG/docker-compose.observability.yml"

cd "$CFG"
[ -f .env ] && { set -a; . ./.env; set +a; }
IMAGE_TAG="${IMAGE_TAG:-1.0.0}"

list_tags() {
  echo "==> 当前 .env IMAGE_TAG = $IMAGE_TAG"
  $COMPOSE images 2>/dev/null || $COMPOSE config --images
}

TARGET="${1:-}"
TAG="${2:-}"

if [ -z "$TARGET" ]; then
  echo "用法: bash 08-rollback-service.sh --list | <服务名> <tag> | --all <tag>"
  exit 1
fi

if [ "$TARGET" = "--list" ]; then
  list_tags
  exit 0
fi

if [ -z "$TAG" ]; then
  echo "错误: 缺少目标 tag。可用 --list 查看当前版本，或从部署台账查上一版 tag。"
  exit 1
fi

if [ "$TARGET" != "--all" ] && ! $COMPOSE config --services | grep -qx "$TARGET"; then
  echo "错误: 未知服务 '$TARGET'。可用服务："
  $COMPOSE config --services
  exit 1
fi

echo "==> 回滚前状态"
list_tags

if [ "$TARGET" = "--all" ]; then
  echo "==> 整栈回滚到 tag=$TAG"
  IMAGE_TAG="$TAG" $COMPOSE up -d --remove-orphans
else
  echo "==> 单服务回滚 $TARGET → tag=$TAG（--no-deps 不动依赖服务）"
  IMAGE_TAG="$TAG" $COMPOSE up -d --no-deps --force-recreate "$TARGET"
fi

echo "==> 等待服务就绪"
sleep 5
$COMPOSE ps

echo "==> 建议继续执行 bash scripts/07-verify.sh 完成验证"
