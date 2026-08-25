"""捕获uvicorn日志，重启agent，触发webhook"""
import subprocess
import time
import os
import signal
import threading

# Kill existing process on port 9002
print("1. 停止采购Agent...")
result = subprocess.run(["netstat", "-ano"], capture_output=True)
for line in result.stdout.decode('gbk', errors='replace').split("\n"):
    if ":9002" in line and "LISTEN" in line:
        parts = line.strip().split()
        pid = int(parts[-1])
        print(f"   杀掉进程 PID={pid}")
        try:
            os.kill(pid, signal.SIGTERM)
        except:
            pass

time.sleep(2)

# Start agent with captured output
log_file = r"d:\跨境电商全域业务智能 Agent\tests\agent_log.txt"
print(f"\n2. 启动采购Agent (日志: {log_file})...")

with open(log_file, "w", encoding="utf-8") as f:
    proc = subprocess.Popen(
        [r"d:\跨境电商全域业务智能 Agent\.venv\Scripts\python.exe",
         "-m", "uvicorn",
         "procurement_agent.app:app",
         "--host", "0.0.0.0",
         "--port", "9002",
         "--log-level", "info"],
        cwd=r"d:\跨境电商全域业务智能 Agent\agents\采购Agent",
        stdout=f,
        stderr=subprocess.STDOUT
    )
print(f"   PID={proc.pid}")

# Wait for startup
time.sleep(4)

import httpx
r = httpx.get("http://127.0.0.1:9002/health", timeout=5)
print(f"   健康检查: {r.status_code}")

# Trigger webhook
print("\n3. 触发n8n Webhook...")
r = httpx.post(
    "http://localhost:5678/webhook/procurement/manual-trigger",
    json={"category_list": ["护肤品"], "goods_type": "old", "safety_stock_days": 7},
    timeout=60
)
print(f"   Status: {r.status_code}")
print(f"   Response: {r.text[:300]}")

# Wait a bit for logs to be written
time.sleep(2)

# Read log
print(f"\n4. Agent日志 ({log_file}):")
with open(log_file, "r", encoding="utf-8") as f:
    log_content = f.read()
    # Find lines related to create-review
    for line in log_content.split("\n"):
        if "create-review" in line.lower() or "webhook" in line.lower() or "error" in line.lower() or "500" in line or "debug" in line.lower():
            print(f"   {line}")

# Show full log if short
if len(log_content) < 3000:
    print(f"\n   === 完整日志 ===")
    print(log_content)
