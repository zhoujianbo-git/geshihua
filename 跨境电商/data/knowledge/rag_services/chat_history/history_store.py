from pathlib import Path
import json
from typing import List, Dict
# ===================== 全局配置 =====================
# 对话历史存储文件路径
HISTORY_FILE = Path(__file__).parent.parent.parent.parent / "data" / "knowledge" / "logs" / "chat_history.json"
# 单用户最大保存对话轮次，避免上下文过长消耗Token
MAX_HISTORY_ROUND = 7

# 程序启动自动创建日志文件（不存在则新建空数组）
if not HISTORY_FILE.exists():
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump([], f, ensure_ascii=False, indent=2)

def load_all_history() -> List[Dict]:
    """读取本地JSON存储的所有对话记录"""
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data
    except Exception as e:
        print(f"读取对话历史失败：{str(e)}")
        return []

def get_user_history(user_id: str) -> List[Dict]:
    """
    获取指定用户的历史问答，限制最大轮数
    :param user_id: 用户唯一标识（业务系统用户ID）
    :return: 该用户历史对话列表 [{"query":"用户问题","answer":"AI回答"}]
    """
    all_data = load_all_history()
    # 筛选当前用户的对话
    user_records = [item for item in all_data if item["user_id"] == user_id]
    # 只保留最新N轮，截断旧对话防止上下文溢出
    return user_records[-MAX_HISTORY_ROUND:]

def save_chat_record(user_id: str, user_query: str, ai_answer: str) -> None:
    """
    新增一轮用户+AI对话记录并持久化到JSON文件
    :param user_id: 用户ID
    :param user_query: 用户本次提问
    :param ai_answer: AI本次返回回答
    """
    all_data = load_all_history()
    new_record = {
        "user_id": user_id,
        "user_query": user_query,
        "ai_answer": ai_answer
    }
    all_data.append(new_record)
    # 写入本地文件持久化
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)

def clear_user_history(user_id: str) -> None:
    """清空某个用户所有历史对话"""
    all_data = load_all_history()
    # 过滤掉当前用户的记录，保留其他用户
    new_data = [item for item in all_data if item["user_id"] != user_id]
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(new_data, f, ensure_ascii=False, indent=2)

def build_history_context(user_id: str) -> str:
    """
    读取用户历史对话，拼接成字符串，注入Prompt实现多轮记忆
    :param user_id: 用户ID
    :return: 格式化历史对话文本
    """
    history_list = get_user_history(user_id)
    if len(history_list) == 0:
        return "暂无历史对话记录"
    
    history_block = []
    for idx, record in enumerate(history_list, start=1):
        history_block.append(f"【第{idx}轮对话】\n用户：{record['user_query']}\nAI助手：{record['ai_answer']}")
    return "\n\n".join(history_block)

if __name__ == "__main__":
    test_uid = "shop_user_001"
    # 模拟保存一轮对话
    save_chat_record(test_uid, "亚马逊新品广告预算怎么设置", "根据SOP...")
    # 读取该用户历史
    hist = get_user_history(test_uid)
    print("用户历史对话：", hist)
    # 拼接历史上下文
    hist_text = build_history_context(test_uid)
    print("拼接后的历史上下文：\n", hist_text)
    # 清空历史
    # clear_user_history(test_uid)