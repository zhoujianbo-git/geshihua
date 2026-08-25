"""
财务Agent 配置模块
──────────────────────────────────────────
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# 加载项目根目录 .env
_project_root = Path(__file__).resolve().parent.parent.parent.parent.parent
load_dotenv(_project_root / ".env", override=True)


class FinanceConfig:
    """财务Agent配置"""
    # 服务端口
    port: int = int(os.getenv("FINANCE_PORT", "9003"))

    # 月度预算额度
    monthly_budget: float = float(os.getenv("FINANCE_MONTHLY_BUDGET", "500000"))

    # 飞书财务通知群 Webhook（与采购通知群分开）
    feishu_finance_webhook: str = os.getenv(
        "FEISHU_FINANCE_WEBHOOK",
        os.getenv("FEISHU_WEBHOOK_URL", "")  # 降级复用采购群
    )

    # 财务主管飞书ID（用于 @ 提醒）
    feishu_finance_manager_id: str = os.getenv(
        "FEISHU_FINANCE_MANAGER_ID",
        os.getenv("FEISHU_MANAGER_ID", "")
    )

    # 财务应用（企业自建应用）凭据：发卡片走应用API（卡片交互回调必需），不配则回退 webhook
    feishu_finance_app_id: str = os.getenv(
        "FEISHU_FINANCE_APP_ID",
        os.getenv("FEISHU_APP_ID", "")
    )
    feishu_finance_app_secret: str = os.getenv(
        "FEISHU_FINANCE_APP_SECRET",
        os.getenv("FEISHU_APP_SECRET", "")
    )
    # 财务通知群的 chat_id（应用API发消息到群必需）
    feishu_finance_chat_id: str = os.getenv(
        "FEISHU_FINANCE_CHAT_ID",
        os.getenv("FEISHU_CHAT_ID", "")
    )

    # n8n 财务工作流 Webhook 地址（采购审批通过后 POST 到这里）
    n8n_finance_webhook: str = os.getenv(
        "N8N_FINANCE_WEBHOOK",
        "http://localhost:5678/webhook/finance/approval"
    )

    # LLM 配置（复用项目全局配置）
    llm_api_url: str = os.getenv("LLM_API_URL", "http://127.0.0.1:9000/v1/chat/completions")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_model_name: str = os.getenv("LLM_MODEL_NAME", "deepseek-chat")


finance_config = FinanceConfig()
