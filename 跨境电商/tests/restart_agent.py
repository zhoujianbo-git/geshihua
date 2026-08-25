"""重启采购Agent"""
import subprocess
import time
import os
import signal

# Kill existing process on port 9002
print("1. 停止采购Agent...")
result = subprocess.run(
    ["netstat", "-ano"],
    capture_output=True, text=False
)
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

# Start procurement agent
print("\n2. 启动采购Agent...")
proc = subprocess.Popen(
    [r"d:\跨境电商全域业务智能 Agent\.venv\Scripts\python.exe",
     "-m", "uvicorn",
     "procurement_agent.app:app",
     "--host", "0.0.0.0",
     "--port", "9002",
     "--reload"],
    cwd=r"d:\跨境电商全域业务智能 Agent\agents\采购Agent",
    creationflags=subprocess.CREATE_NEW_CONSOLE
)
print(f"   启动成功 PID={proc.pid}")

time.sleep(3)

# Verify
import httpx
try:
    r = httpx.get("http://127.0.0.1:9002/health", timeout=5)
    print(f"   健康检查: {r.status_code} {r.json()}")
except Exception as e:
    print(f"   健康检查失败: {e}")
