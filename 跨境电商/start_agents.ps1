# start_agents.ps1
# 一键启动所有后端 Agent 服务

$ROOT = $PSScriptRoot

# 检查虚拟环境
if (-Not (Test-Path "$ROOT\.venv\Scripts\python.exe")) {
    Write-Host "错误: 找不到 Python 虚拟环境" -ForegroundColor Red
    Write-Host "请先运行: python -m venv .venv" -ForegroundColor Red
    exit 1
}

# 使用 Python 脚本启动所有 Agent
& "$ROOT\.venv\Scripts\python.exe" "$ROOT\start_agents.py"
