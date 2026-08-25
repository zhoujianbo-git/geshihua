"""通过飞书 API 创建审批定义（方案 B：售后退款审批）

用法：
    python _create_approval_definition.py [--dry-run]

说明：
- 通过 POST /open-apis/approval/v4/approvals 创建
- 审批人节点为「发起人自选」(Free)，发起实例时通过 FEISHU_APPROVER_OPEN_ID 指定
- 注意：API 创建的审批定义无法从后台停用/删除，请谨慎
- 成功后自动把 approval_code 写入 .env.dev 的 FEISHU_APPROVAL_CODE
"""
from __future__ import annotations

import json
import sys

import httpx

from config.log_config import get_logger
from config.settings import settings

logger = get_logger("create_approval")

_CREATE_URL = "https://open.feishu.cn/open-apis/approval/v4/approvals"
_TOKEN_URL = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"


async def _get_token() -> str:
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            _TOKEN_URL,
            json={"app_id": settings.FEISHU_APP_ID, "app_secret": settings.FEISHU_APP_SECRET},
        )
    body = resp.json()
    if body.get("code") != 0:
        raise RuntimeError(f"获取 token 失败: {body.get('msg')}")
    return body["tenant_access_token"]


def build_body() -> dict:
    """构造创建审批定义请求体（表单：reason/amount/order_id，审批人：发起人自选）"""
    return {
        "approval_name": "@i18n@aftersale_approval_name",
        "viewers": [{"viewer_type": "TENANT"}],
        "form": {
            "form_content": json.dumps(
                [
                    {"id": "reason", "name": "@i18n@reason_label", "required": True, "type": "textarea"},
                    {"id": "amount", "name": "@i18n@amount_label", "required": False, "type": "number"},
                    {"id": "order_id", "name": "@i18n@order_id_label", "required": False, "type": "input"},
                ],
                ensure_ascii=False,
            )
        },
        "node_list": [
            {"id": "START"},
            {"id": "APPROVER_1", "name": "@i18n@approver_node_name",
             "node_type": "OR", "approver": [{"type": "Free"}]},
            {"id": "END"},
        ],
        "i18n_resources": [
            {
                "locale": "zh-CN",
                "is_default": True,
                "texts": [
                    {"key": "@i18n@aftersale_approval_name", "value": "售后退款审批"},
                    {"key": "@i18n@reason_label", "value": "事由"},
                    {"key": "@i18n@amount_label", "value": "金额"},
                    {"key": "@i18n@order_id_label", "value": "订单号"},
                    {"key": "@i18n@approver_node_name", "value": "审批人"},
                ],
            }
        ],
    }


async def main() -> None:
    dry_run = "--dry-run" in sys.argv
    body = build_body()

    if dry_run:
        print("=" * 50)
        print("DRY-RUN：仅打印请求体，不调用 API")
        print("=" * 50)
        print(json.dumps(body, ensure_ascii=False, indent=2))
        return

    print("创建审批定义中...")
    token = await _get_token()
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            _CREATE_URL,
            headers={"Authorization": f"Bearer {token}"},
            json=body,
        )
    data = resp.json()
    print(f"HTTP {resp.status_code}: {json.dumps(data, ensure_ascii=False)}")

    if data.get("code") != 0:
        print(f"\n❌ 创建失败: code={data.get('code')} msg={data.get('msg')}")
        print("常见原因：应用未开通审批相关权限（approval:approval），需在开放平台添加权限并发布版本")
        sys.exit(1)

    approval_code = (data.get("data") or {}).get("approval_code", "")
    if not approval_code:
        print("❌ 响应缺少 approval_code")
        sys.exit(1)

    print(f"\n✅ 审批定义创建成功！approval_code = {approval_code}")

    # 写入 .env.dev
    env_path = ".env.dev"
    with open(env_path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    found = False
    for i, line in enumerate(lines):
        if line.startswith("FEISHU_APPROVAL_CODE="):
            lines[i] = f"FEISHU_APPROVAL_CODE={approval_code}"
            found = True
            break
    if not found:
        lines.append(f"FEISHU_APPROVAL_CODE={approval_code}")
    with open(env_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(f"已写入 {env_path} → FEISHU_APPROVAL_CODE={approval_code}")
    print("\n重启服务后售后审批全链路生效。")
    print("提示：审批人节点为『发起人自选』，建议在 .env.dev 配置 FEISHU_APPROVER_OPEN_ID 指定审批人。")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
