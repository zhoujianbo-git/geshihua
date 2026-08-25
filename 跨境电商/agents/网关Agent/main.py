#!/usr/bin/env python3
"""网关 Agent 启动入口"""

import uvicorn
from gateway.core.gateway_config import gateway_config

if __name__ == "__main__":
    uvicorn.run(
        "gateway.app:app",
        host=gateway_config.HOST,
        port=gateway_config.PORT,
        reload=False,
    )
