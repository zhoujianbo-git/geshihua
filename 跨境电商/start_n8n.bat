@echo off
title n8n Workflow Engine
echo ============================================
echo   n8n Workflow Engine
echo ============================================
echo.

cd /d "d:\跨境电商全域业务智能 Agent"

set N8N_PORT=5678
set N8N_PROTOCOL=http
set N8N_HOST=localhost
set N8N_DEFAULT_LOCALE=zh
set N8N_EMBEDDING_ENABLED=true

echo Starting n8n on %N8N_PROTOCOL%://%N8N_HOST%:%N8N_PORT% ...
echo Press Ctrl+C to stop
echo ============================================

if exist "node_modules\.bin\n8n.cmd" (
    node_modules\.bin\n8n.cmd start
) else (
    echo [ERROR] n8n not found. Run: npm install n8n
    pause
)
