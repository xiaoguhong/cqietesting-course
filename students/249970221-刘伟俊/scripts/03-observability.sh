#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
cd "$HERE/config"

echo "==> 准备 JMX Agent"
bash "$HERE/scripts/06-fetch-jmx-agent.sh"

echo "==> 启动可观测组件"
docker compose -f docker-compose.yml -f docker-compose.observability.yml up -d --remove-orphans

echo "==> 访问入口"
echo "Prometheus: http://127.0.0.1:9090"
echo "Grafana:    http://127.0.0.1:3000  (admin / 见 .env)"
echo "AlertManager: http://127.0.0.1:9093"
echo "Loki:       http://127.0.0.1:3100"
