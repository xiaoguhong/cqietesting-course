# 本地大模型推理与监控服务启动脚本（PowerShell）
# 以 Windows 本机 Ollama（GPU 加速）作为推理后端，避免与 18 个业务容器争抢系统内存。

$Py = "C:\Users\30128\AppData\Local\Programs\Python\Python314\python.exe"
$Base = Split-Path -Parent $MyInvocation.MyCommand.Path

# 1. 确认 Ollama 服务与报告书模型
ollama list
if (-not ((ollama list) -match "qwen3:8b")) {
    Write-Host "未找到 qwen3:8b，请先执行: ollama pull qwen3:8b" -ForegroundColor Yellow
}

# 2. 启动大模型监控采集器 (:9114) —— 若已在运行则跳过
if (-not (Get-NetTCPConnection -LocalPort 9114 -State Listen -ErrorAction SilentlyContinue)) {
    Start-Process -FilePath $Py -ArgumentList "`"$Base\ollama-exporter.py`"" -WindowStyle Hidden
    Write-Host "ollama-exporter started on :9114"
} else {
    Write-Host "ollama-exporter already running on :9114"
}

# 3. 生成实机运维巡检报告书
& $Py "$Base\report_generator.py"

# 4. 生成 AI 辅助运维分析
& $Py "$Base\ops_assistant.py"
