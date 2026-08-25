import sys
from pathlib import Path

# 将项目根目录与 Agent 根目录加入 Python 路径，确保能导入 config 与 knowledge_agent 包
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
AGENT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(AGENT_ROOT))

import uvicorn
from knowledge_agent.app import app
from config.config import api_config

if __name__ == "__main__":
    uvicorn.run(
        app,
        host=api_config.HOST,
        port=api_config.PORT
    )