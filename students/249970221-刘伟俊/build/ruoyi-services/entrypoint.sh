#!/bin/sh
set -e

case "${SERVICE}" in
  gateway)
    DIR=ruoyi-gateway
    MAIN=com.ruoyi.gateway.RuoYiGatewayApplication
    ;;
  auth)
    DIR=ruoyi-auth
    MAIN=com.ruoyi.auth.RuoYiAuthApplication
    ;;
  system)
    DIR=ruoyi-system
    MAIN=com.ruoyi.system.RuoYiSystemApplication
    ;;
  gen)
    DIR=ruoyi-gen
    MAIN=com.ruoyi.gen.RuoYiGenApplication
    ;;
  job)
    DIR=ruoyi-job
    MAIN=com.ruoyi.job.RuoYiJobApplication
    ;;
  file)
    DIR=ruoyi-file
    MAIN=com.ruoyi.file.RuoYiFileApplication
    ;;
  monitor)
    DIR=ruoyi-visual-monitor
    MAIN=com.ruoyi.modules.monitor.RuoYiMonitorApplication
    ;;
  *)
    echo "SERVICE must be one of: gateway auth system gen job file monitor" >&2
    exit 1
    ;;
esac

echo "starting ${SERVICE}: ${MAIN}"
exec java ${JAVA_OPTS} -cp "/app/${DIR}/conf:/app/${DIR}/lib/*" "${MAIN}"
