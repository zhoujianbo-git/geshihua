"""
飞书 chat_id 查询工具
────────────────────────────────────
机器人加入目标群后运行本脚本，列出机器人所在的所有群及 chat_id，
把对应群的 chat_id 填入 .env 的 FEISHU_CHAT_ID / FEISHU_FINANCE_CHAT_ID 即可。

用法：
    python tools/fetch_chat_id.py
"""
import json
import sys
import urllib.request
import urllib.parse
import urllib.error

# 从 .env 读取应用凭据
from dotenv import load_dotenv
from pathlib import Path
import os

_root = Path(__file__).resolve().parent.parent
load_dotenv(_root / ".env", override=True)


def api_get(url: str, token: str) -> dict:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return {"code": e.code, "msg": e.read().decode("utf-8", errors="replace")[:300]}


def get_token(app_id: str, app_secret: str) -> str:
    body = json.dumps({"app_id": app_id, "app_secret": app_secret}).encode()
    req = urllib.request.Request(
        "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("code") != 0:
        raise RuntimeError(f"获取 token 失败: {data}")
    return data["tenant_access_token"]


def list_chats(app_id: str, app_secret: str, label: str):
    print(f"\n===== {label}（{app_id}）=====")
    try:
        token = get_token(app_id, app_secret)
    except Exception as e:
        print(f"  ❌ 获取 token 失败: {e}")
        return
    page_token = ""
    total = 0
    while True:
        url = "https://open.feishu.cn/open-apis/im/v1/chats?page_size=20"
        if page_token:
            url += "&page_token=" + urllib.parse.quote(page_token)
        r = api_get(url, token)
        if r.get("code") != 0:
            print(f"  ❌ 列群失败: {r.get('code')} {r.get('msg')}")
            print("     → 请确认：① 应用已发布可用 ② 已启用机器人能力 ③ 机器人已加入目标群")
            return
        data = r.get("data", {})
        items = data.get("items", [])
        for c in items:
            total += 1
            name = c.get("name", "")
            chat_id = c.get("chat_id", "")
            print(f"  📌 chat_id: {chat_id}")
            print(f"     群名: {name} | 类型: {c.get('chat_mode', '')}")
            print()
        page_token = data.get("page_token", "")
        if not page_token or not data.get("has_more"):
            break
    if total == 0:
        print("  ⚠️ 未找到任何群 → 请先把机器人拉进目标群（群设置 → 群机器人 → 添加机器人）")


if __name__ == "__main__":
    app_id = os.getenv("FEISHU_APP_ID", "")
    app_secret = os.getenv("FEISHU_APP_SECRET", "")
    fin_app_id = os.getenv("FEISHU_FINANCE_APP_ID", "")
    fin_app_secret = os.getenv("FEISHU_FINANCE_APP_SECRET", "")

    if not app_id:
        print("请先在 .env 配置 FEISHU_APP_ID / FEISHU_APP_SECRET")
        sys.exit(1)

    list_chats(app_id, app_secret, "采购应用")
    if fin_app_id and fin_app_secret and fin_app_id != app_id:
        list_chats(fin_app_id, fin_app_secret, "财务应用")
