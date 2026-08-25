# ============================================
# All Services - One-Click Startup
# Starts: n8n(5678) + Knowledge(9000) + Backend(9002) + Finance(9003) + Gateway(9004) + Frontend(5177)
# Usage: .\start_procurement.ps1
# ============================================

$ROOT = Split-Path -Parent $MyInvocation.MyCommand.Path
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Procurement Agent - Starting All Services" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

function Test-Port($port) {
    $conn = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    return $null -ne $conn
}

function Wait-Port($name, $port, $timeoutSeconds = 90) {
    $deadline = (Get-Date).AddSeconds($timeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-Port $port) {
            Write-Host "${name}: OK -> http://localhost:$port" -ForegroundColor Green
            return $true
        }
        Start-Sleep -Seconds 2
    }
    Write-Host "${name}: FAILED after ${timeoutSeconds}s, check logs" -ForegroundColor Red
    return $false
}

$LOG_DIR = Join-Path $ROOT "logs"
if (!(Test-Path $LOG_DIR)) {
    New-Item -ItemType Directory -Path $LOG_DIR | Out-Null
}

function Find-AgentDir($markerDir) {
    $aliasMap = @{
        knowledge_agent = @("知识Agent", "知识agent")
        procurement_agent = @("采购Agent", "采购agent")
        finance_agent = @("财务Agent", "财务agent")
        gateway = @("网关Agent", "网关agent")
    }

    $agentsRoot = Join-Path $ROOT "agents"

    if (Test-Path (Join-Path $agentsRoot $markerDir) -PathType Container) {
        return Join-Path $agentsRoot $markerDir
    }

    foreach ($alias in $aliasMap[$markerDir]) {
        $aliasDir = Join-Path $agentsRoot $alias
        if (Test-Path $aliasDir -PathType Container) {
            return $aliasDir
        }
    }

    $match = Get-ChildItem -Path $agentsRoot -Directory |
        Where-Object { Test-Path (Join-Path $_.FullName $markerDir) } |
        Select-Object -First 1
    if ($null -eq $match) {
        throw "Cannot find agent directory containing $markerDir under $agentsRoot"
    }
    return $match.FullName
}

# -- 1. n8n workflow engine (port 5678) --
if (Test-Port 5678) {
    Write-Host "n8n: port 5678 already in use, skipping" -ForegroundColor Yellow
} else {
    Write-Host "n8n: starting on port 5678..." -ForegroundColor Green
    Start-Process -FilePath "cmd.exe" -ArgumentList "/c npx n8n start" -WindowStyle Normal -PassThru | Out-Null
    if (!(Wait-Port "n8n" 5678 60)) {
        Write-Host "n8n: starting slowly, please wait..." -ForegroundColor Yellow
    }
}

# -- 2. Knowledge Agent (port 9000) - required for login --
if (Test-Port 9000) {
    Write-Host "Knowledge: port 9000 already in use, skipping" -ForegroundColor Yellow
} else {
    Write-Host "Knowledge: starting on port 9000..." -ForegroundColor Green
    $knowledgeDir = Find-AgentDir "knowledge_agent"
    $pythonExe = Join-Path $ROOT ".venv\Scripts\python.exe"
    $env:PYTHONPATH = $ROOT
    $env:HF_HUB_OFFLINE = "1"
    $env:TRANSFORMERS_OFFLINE = "1"
    $knowledgeOut = Join-Path $LOG_DIR "knowledge.out.log"
    $knowledgeErr = Join-Path $LOG_DIR "knowledge.err.log"
    Start-Process -FilePath $pythonExe `
        -ArgumentList "-m","uvicorn","knowledge_agent.app:app","--host","0.0.0.0","--port","9000" `
        -WorkingDirectory $knowledgeDir `
        -RedirectStandardOutput $knowledgeOut `
        -RedirectStandardError $knowledgeErr `
        -WindowStyle Normal -PassThru | Out-Null
    if (!(Wait-Port "Knowledge" 9000 90)) {
        Write-Host "  log: $knowledgeErr" -ForegroundColor Yellow
    }
}

# -- 3. Backend API (port 9002) --
if (Test-Port 9002) {
    Write-Host "Backend: port 9002 already in use, skipping" -ForegroundColor Yellow
} else {
    Write-Host "Backend: starting Uvicorn on port 9002..." -ForegroundColor Green
    $backendDir = Find-AgentDir "procurement_agent"
    $pythonExe = Join-Path $ROOT ".venv\Scripts\python.exe"
    $backendOut = Join-Path $LOG_DIR "backend.out.log"
    $backendErr = Join-Path $LOG_DIR "backend.err.log"
    Start-Process -FilePath $pythonExe `
        -ArgumentList "-m","uvicorn","procurement_agent.app:app","--host","0.0.0.0","--port","9002" `
        -WorkingDirectory $backendDir `
        -RedirectStandardOutput $backendOut `
        -RedirectStandardError $backendErr `
        -WindowStyle Normal -PassThru | Out-Null
    if (!(Wait-Port "Backend" 9002 60)) {
        Write-Host "  log: $backendErr" -ForegroundColor Yellow
    }
}

# -- 4. Finance Agent (port 9003) --
if (Test-Port 9003) {
    Write-Host "Finance: port 9003 already in use, skipping" -ForegroundColor Yellow
} else {
    Write-Host "Finance: starting Uvicorn on port 9003..." -ForegroundColor Green
    $financeDir = Find-AgentDir "finance_agent"
    $pythonExe = Join-Path $ROOT ".venv\Scripts\python.exe"
    $financeOut = Join-Path $LOG_DIR "finance.out.log"
    $financeErr = Join-Path $LOG_DIR "finance.err.log"
    Start-Process -FilePath $pythonExe `
        -ArgumentList "-m","uvicorn","finance_agent.app:app","--host","0.0.0.0","--port","9003" `
        -WorkingDirectory $financeDir `
        -RedirectStandardOutput $financeOut `
        -RedirectStandardError $financeErr `
        -WindowStyle Normal -PassThru | Out-Null
    if (!(Wait-Port "Finance" 9003 60)) {
        Write-Host "  log: $financeErr" -ForegroundColor Yellow
    }
}

# -- 5. Gateway Agent (port 9004) --
if (Test-Port 9004) {
    Write-Host "Gateway: port 9004 already in use, skipping" -ForegroundColor Yellow
} else {
    Write-Host "Gateway: starting gateway service on port 9004..." -ForegroundColor Green
    $gatewayDir = Find-AgentDir "gateway"
    $pythonExe = Join-Path $ROOT ".venv\Scripts\python.exe"
    $gatewayOut = Join-Path $LOG_DIR "gateway.out.log"
    $gatewayErr = Join-Path $LOG_DIR "gateway.err.log"
    Start-Process -FilePath $pythonExe `
        -ArgumentList "main.py" `
        -WorkingDirectory $gatewayDir `
        -RedirectStandardOutput $gatewayOut `
        -RedirectStandardError $gatewayErr `
        -WindowStyle Normal -PassThru | Out-Null
    if (!(Wait-Port "Gateway" 9004 60)) {
        Write-Host "  log: $gatewayErr" -ForegroundColor Yellow
    }
}

# -- 6. Frontend (port 5177) --
if (Test-Port 5177) {
    Write-Host "Frontend: port 5177 already in use, skipping" -ForegroundColor Yellow
} else {
    Write-Host "Frontend: starting Vite on port 5177..." -ForegroundColor Green
    $frontendDir = Join-Path $ROOT "frontend-admin"
    Start-Process -FilePath "cmd.exe" -ArgumentList "/c cd /d `"$frontendDir`" & npx vite --port 5177" -WindowStyle Normal -PassThru | Out-Null
    Wait-Port "Frontend" 5177 60 | Out-Null
}

# -- Summary --
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  All services launched" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "  n8n:      http://localhost:5678" -ForegroundColor White
Write-Host "  Knowledge: http://localhost:9000" -ForegroundColor White
Write-Host "  Backend:   http://localhost:9002" -ForegroundColor White
Write-Host "  Finance:   http://localhost:9003" -ForegroundColor White
Write-Host "  Gateway:   http://localhost:9004" -ForegroundColor White
Write-Host "  Frontend: http://localhost:5177" -ForegroundColor White
Write-Host ""
Write-Host "  Test flow:" -ForegroundColor Gray
Write-Host "    1. Open http://localhost:5177" -ForegroundColor Gray
Write-Host "    2. Click trigger workflow -> wait for review dialog" -ForegroundColor Gray
Write-Host "    3. Modify quantities -> fill reject reason -> reject and retrigger" -ForegroundColor Gray
Write-Host "    4. Check if new review adopted your modifications" -ForegroundColor Gray
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Read-Host "Press Enter to exit"
