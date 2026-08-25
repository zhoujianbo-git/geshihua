"""财务Agent 启动入口"""
import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "finance_agent.app:app",
        host="0.0.0.0",
        port=9003,
        reload=True,
    )
