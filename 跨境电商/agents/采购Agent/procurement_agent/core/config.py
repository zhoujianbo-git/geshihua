"""
采购 Agent 配置
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

INVENTORY_FILE = DATA_DIR / "inventory.json"
SUGGESTIONS_FILE = DATA_DIR / "suggestions.json"
ORDERS_FILE = DATA_DIR / "orders.json"
CUSTOM_TRADE_PROJECTS_FILE = DATA_DIR / "custom_trade_projects.json"
CUSTOM_TRADE_CHANGE_LOG_FILE = DATA_DIR / "custom_trade_change_logs.json"
CUSTOM_TRADE_FLOW_LOG_FILE = DATA_DIR / "custom_trade_flow_logs.json"

# 服务端口
PROCUREMENT_PORT = int(os.getenv("PROCUREMENT_PORT", "9002"))
