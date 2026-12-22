#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$HERE/jmx/jmx_prometheus_javaagent.jar"
VERSION="0.20.0"
URL="https://repo1.maven.org/maven2/io/prometheus/jmx/jmx_prometheus_javaagent/${VERSION}/jmx_prometheus_javaagent-${VERSION}.jar"

if [ -f "$DEST" ]; then
  echo "已存在: $DEST"
  exit 0
fi
mkdir -p "$HERE/jmx"
echo "==> 下载 JMX Agent: $URL"
curl -fsSL "$URL" -o "$DEST"
ls -lh "$DEST"
