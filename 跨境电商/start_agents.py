#!/usr/bin/env python3
"""One-click launcher for the local business Agent demo.

Starts:
- n8n workflow engine: 5678
- Knowledge Agent: 9000
- Procurement Agent: 9002
- Finance Agent: 9003
- Gateway Agent: 9004
- Frontend admin: 5177
"""

from __future__ import annotations

import os
import json
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parent
AGENTS_DIR = ROOT / "agents"
LOG_DIR = ROOT / "logs"
VENV_PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
PORTS = [9000, 9002, 9003, 9004, 5177]
AGENT_DIR_ALIASES = {
    "knowledge_agent": ["知识Agent", "knowledgeAgent", "知识agent"],
    "procurement_agent": ["采购Agent", "procurementAgent", "采购agent"],
    "finance_agent": ["财务Agent", "financeAgent", "财务agent"],
    "gateway": ["网关Agent", "gatewayAgent", "网关agent"],
}


def print_header() -> None:
    print("=" * 64)
    print("  Cross-border Business Intelligence Agent - one-click start")
    print("=" * 64)


def require_runtime() -> None:
    if not VENV_PYTHON.exists():
        print(f"[ERROR] Python venv not found: {VENV_PYTHON}")
        sys.exit(1)
    if not AGENTS_DIR.exists():
        print(f"[ERROR] agents directory not found: {AGENTS_DIR}")
        sys.exit(1)
    LOG_DIR.mkdir(exist_ok=True)


def load_dotenv_file() -> None:
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def apply_ngrok_public_backend_url() -> None:
    try:
        with urllib.request.urlopen("http://127.0.0.1:4040/api/tunnels", timeout=2) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception:
        return

    for tunnel in payload.get("tunnels", []):
        public_url = tunnel.get("public_url", "")
        addr = str(tunnel.get("config", {}).get("addr", ""))
        if public_url.startswith("https://") and "9002" in addr:
            os.environ["PUBLIC_BACKEND_URL"] = public_url
            print(f"  [OK] PUBLIC_BACKEND_URL from ngrok: {public_url}")
            return


def find_agent_dir(marker: str) -> Path:
    direct_dir = AGENTS_DIR / marker
    if direct_dir.is_dir():
        return direct_dir

    for alias in AGENT_DIR_ALIASES.get(marker, []):
        alias_dir = AGENTS_DIR / alias
        if alias_dir.is_dir():
            return alias_dir

    for child in AGENTS_DIR.iterdir():
        if child.is_dir() and (child / marker).exists():
            return child
    raise FileNotFoundError(f"Could not find agent directory containing: {marker}")


def is_port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def wait_port(name: str, port: int, timeout_seconds: int) -> bool:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        if is_port_open(port):
            print(f"  [OK] {name} is listening on port {port}")
            return True
        time.sleep(1)
    print(f"  [WARN] {name} did not listen on port {port} within {timeout_seconds}s")
    return False


def stop_known_ports() -> None:
    powershell = (
        "$ports=@("
        + ",".join(str(port) for port in PORTS)
        + ");"
        "$pidMap=@{};"
        "netstat -ano -p tcp | ForEach-Object {"
        "  $line=$_;"
        "  foreach($port in $ports){"
        "    if($line -match (':'+$port+'\\s+.*LISTENING\\s+(\\d+)\\s*$')){"
        "      $pidMap[$Matches[1]]=$true"
        "    }"
        "  }"
        "};"
        "if($pidMap.Count){"
        "  foreach($pidText in $pidMap.Keys){"
        "    Write-Host ('  stopping pid '+$pidText);"
        "    Stop-Process -Id ([int]$pidText) -Force -ErrorAction SilentlyContinue"
        "  };"
        "  Start-Sleep -Seconds 2"
        "}else{Write-Host '  no existing project ports are listening'}"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", powershell],
        cwd=ROOT,
        check=False,
    )


def start_process(
    name: str,
    cmd: list[str],
    cwd: Path,
    port: int,
    timeout_seconds: int,
    env: dict[str, str] | None = None,
) -> subprocess.Popen:
    out_path = LOG_DIR / f"{name}.out.log"
    err_path = LOG_DIR / f"{name}.err.log"
    out_file = out_path.open("w", encoding="utf-8", errors="replace")
    err_file = err_path.open("w", encoding="utf-8", errors="replace")

    print(f"  starting {name} on port {port}...")
    process = subprocess.Popen(
        cmd,
        cwd=cwd,
        env=env,
        stdout=out_file,
        stderr=err_file,
        stdin=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
    )
    wait_port(name, port, timeout_seconds)
    return process


def main() -> None:
    print_header()
    require_runtime()
    load_dotenv_file()
    apply_ngrok_public_backend_url()

    knowledge_dir = find_agent_dir("knowledge_agent")
    procurement_dir = find_agent_dir("procurement_agent")
    finance_dir = find_agent_dir("finance_agent")
    gateway_dir = find_agent_dir("gateway")
    frontend_dir = ROOT / "frontend-admin"
    n8n_cmd = ROOT / "node_modules" / ".bin" / "n8n.cmd"

    if not frontend_dir.exists():
        print(f"[ERROR] frontend-admin directory not found: {frontend_dir}")
        sys.exit(1)
    if not is_port_open(5678) and not n8n_cmd.exists():
        print("[WARN] n8n 未安装且 5678 没有服务，本次跳过 n8n 启动")

    print()
    print("[1/3] Cleaning known project ports...")
    stop_known_ports()

    print()
    print("[2/3] Starting services...")
    base_env = os.environ.copy()
    base_env["PYTHONPATH"] = str(ROOT)

    n8n_env = base_env.copy()
    n8n_env.update(
        {
            "N8N_PORT": "5678",
            "N8N_PROTOCOL": "http",
            "N8N_HOST": "localhost",
            "N8N_USER_FOLDER": str(ROOT / ".n8n-data"),
            "N8N_DEFAULT_LOCALE": "zh",
            "N8N_EMBEDDING_ENABLED": "true",
        }
    )
    if is_port_open(5678):
        print("  [OK] n8n is already listening on port 5678")
    elif n8n_cmd.exists():
        start_process("n8n", ["cmd", "/c", str(n8n_cmd), "start"], ROOT, 5678, 90, n8n_env)

    knowledge_env = base_env.copy()
    knowledge_env["HF_HUB_OFFLINE"] = "1"
    knowledge_env["TRANSFORMERS_OFFLINE"] = "1"
    start_process("knowledge", [str(VENV_PYTHON), "main.py"], knowledge_dir, 9000, 120, knowledge_env)

    start_process(
        "procurement",
        [str(VENV_PYTHON), "-m", "uvicorn", "procurement_agent.app:app", "--host", "0.0.0.0", "--port", "9002"],
        procurement_dir,
        9002,
        60,
        base_env,
    )
    start_process(
        "finance",
        [str(VENV_PYTHON), "-m", "uvicorn", "finance_agent.app:app", "--host", "0.0.0.0", "--port", "9003"],
        finance_dir,
        9003,
        60,
        base_env,
    )
    start_process("gateway", [str(VENV_PYTHON), "main.py"], gateway_dir, 9004, 60, base_env)
    start_process(
        "frontend",
        ["cmd", "/c", "npx.cmd", "vite", "--host", "0.0.0.0", "--port", "5177"],
        frontend_dir,
        5177,
        90,
        base_env,
    )

    print()
    print("[3/3] Startup command completed.")
    print("=" * 64)
    print("Frontend admin: http://localhost:5177")
    print("Gateway Agent:   http://localhost:9004")
    print("Procurement:     http://localhost:9002")
    print("Finance:         http://localhost:9003")
    print("Knowledge:       http://localhost:9000")
    print("n8n editor:      http://localhost:5678")
    print()
    print("Frontend accounts:")
    print("  admin / admin123")
    print("  procurement / procurement123")
    print("  finance / finance123")
    print("n8n account:")
    print("  admin@company.com / Admin123!")
    print()
    print(f"Logs: {LOG_DIR}")
    print("=" * 64)


if __name__ == "__main__":
    main()
