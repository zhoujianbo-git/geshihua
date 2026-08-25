import json
from typing import List, Dict
from knowledge_agent.core.config import HISTORY_FILE, MAX_HISTORY_ROUND, LOGS_DIR

# 程序启动自动创建日志文件
LOGS_DIR.mkdir(parents=True, exist_ok=True)
if not HISTORY_FILE.exists():
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump([], f, ensure_ascii=False, indent=2)


def load_all_history() -> List[Dict]:
    """读取本地 JSON 存储的所有对话记录"""
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data
    except Exception as e:
        print(f"读取对话历史失败：{e}")
        return []


def get_user_history(user_id: str, limit: int = None) -> List[Dict]:
    """获取指定用户的历史问答，限制最大轮数"""
    all_data = load_all_history()
    user_records = [item for item in all_data if item.get("user_id") == user_id]
    n = limit if limit is not None else MAX_HISTORY_ROUND
    return user_records[-n:]


def save_chat_record(user_id: str, user_query: str, ai_answer: str) -> None:
    """新增一轮用户+AI 对话记录并持久化"""
    all_data = load_all_history()
    new_record = {
        "user_id": user_id,
        "user_query": user_query,
        "ai_answer": ai_answer
    }
    all_data.append(new_record)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)


def clear_user_history(user_id: str) -> None:
    """清空某个用户所有历史对话"""
    all_data = load_all_history()
    new_data = [item for item in all_data if item.get("user_id") != user_id]
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(new_data, f, ensure_ascii=False, indent=2)


def build_history_context(user_id: str) -> str:
    """读取用户历史对话，拼接成字符串，注入 Prompt 实现多轮记忆"""
    history_list = get_user_history(user_id)
    if len(history_list) == 0:
        return "暂无历史对话记录"

    history_block = []
    for idx, record in enumerate(history_list, start=1):
        history_block.append(
            f"【第{idx}轮对话】\n用户：{record['user_query']}\nAI助手：{record['ai_answer']}"
        )
    return "\n\n".join(history_block)


if __name__ == "__main__":
    test_uid = "shop_user_001"
    save_chat_record(test_uid, "亚马逊新品广告预算怎么设置", "根据SOP...")
    hist = get_user_history(test_uid)
    print("用户历史对话：", hist)
    hist_text = build_history_context(test_uid)
    print("拼接后的历史上下文：\n", hist_text)
    # clear_user_history(test_uid)