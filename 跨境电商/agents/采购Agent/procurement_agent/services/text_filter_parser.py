"""
文本筛选条件解析服务
使用 LLM 将自由文本指令解析为结构化的 SKU 级别调整
"""
import logging
import json
import re
import httpx
from typing import Dict, List, Any
from config.config import llm_config

logger = logging.getLogger(__name__)

# LLM 解析 prompt
PARSE_PROMPT = """你是一个采购指令解析助手。你的任务是解析用户输入的文本筛选条件，提取出针对每个商品的操作指令。

当前库存中的商品列表（SKU → 名称）：
{sku_info}

用户输入的文本筛选条件：
"{text_filter}"

    请解析上述文本，输出一个 JSON 数组，每项包含：
- "sku": 匹配的 SKU 编码（必须是上面列表中的）
- "action": 操作类型，只能是以下之一：
  - "skip"     — 不采购 / 暂停 / 不需要 / 暂缓
  - "reduce"   — 减少采购量 / 降低库存
  - "increase" — 增加采购量 / 加大采购
  - "set"      — 设置具体数量（需配合 quantity 字段）
- "quantity": 仅 action 为 "set" 时需要，指定具体数量（整数），其他 action 填 0
- "reason": 简短说明为什么做此调整（从文本中提取原因）

规则：
1. 只输出 JSON 数组，不要输出其他内容
2. 如果文本中没有提到某个商品，就不要包含在输出中
3. 如果用户说"暂时不需要"、"暂缓"、"不采购"，action 为 "skip"
4. 如果用户说"减少XX件"或"减少XX库存"，action 为 "reduce"，quantity 为减少的数量
5. 如果用户说"增加到XX件"，action 为 "set"，quantity 为该数量
6. 如果用户说"多采购XX件"，action 为 "increase"，quantity 为增加的数量
    7. 如果用户提到了商品但没给具体数量，根据语义判断 action，quantity 填 0
    8. 如果用户提到的是品类，例如"护肤品不采购"，请将该品类下所有商品都输出为 skip

示例输出：
[
  {{"sku": "TOS-CICA-200ML", "action": "skip", "quantity": 0, "reason": "暂缓采购"}},
  {{"sku": "TOS-VITC-MASK-5", "action": "increase", "quantity": 500, "reason": "加大采购"}},
  {{"sku": "TOS-CICA-TONER-150ML", "action": "reduce", "quantity": 300, "reason": "减少库存300件"}}
]"""


async def parse_text_filter(text_filter: str, sku_list: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    调用 LLM 解析文本筛选条件
    
    Args:
        text_filter: 用户输入的文本，如 "积雪草舒缓爽肤水暂时不采购，维C面膜增加500件"
        sku_list: 当前库存SKU列表，每项含 sku, name, current_stock 等字段
    
    Returns:
        解析后的指令列表: [{"sku": "xxx", "action": "skip", "quantity": 0, "reason": "..."}]
    """
    if not text_filter or not text_filter.strip():
        return []

    # 构建 SKU 信息文本
    sku_info_lines = []
    for s in sku_list:
        sku_info_lines.append(
            f"  {s.get('sku', '')} → {s.get('name', '')}"
            f"（品类: {s.get('category', '')}，当前库存: {s.get('current_stock', 0)} 件）"
        )
    sku_info = "\n".join(sku_info_lines)

    prompt = PARSE_PROMPT.format(sku_info=sku_info, text_filter=text_filter.strip())

    logger.info(f"[text_filter_parser] 解析文本指令: '{text_filter}', SKU数量: {len(sku_list)}")

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                llm_config.API_URL,
                json={
                    "model": llm_config.MODEL_NAME,
                    "messages": [
                        {"role": "system", "content": "你是一个JSON解析助手，只输出JSON格式数据。"},
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0.1,
                    "max_tokens": 1000
                },
                headers={"Authorization": f"Bearer {llm_config.API_KEY}"} if llm_config.API_KEY else {}
            )

        if resp.status_code != 200:
            logger.warning(f"[text_filter_parser] LLM 调用失败: HTTP {resp.status_code}")
            return _fallback_parse(text_filter, sku_list)

        result_text = resp.json().get("choices", [{}])[0].get("message", {}).get("content", "")
        logger.info(f"[text_filter_parser] LLM 原始输出: {result_text}")

        # 提取 JSON
        parsed = _extract_json(result_text)
        if parsed:
            # 验证 SKU 是否合法
            valid_skus = {s.get("sku", "") for s in sku_list}
            validated = [item for item in parsed if item.get("sku", "") in valid_skus]
            logger.info(f"[text_filter_parser] 解析成功: {len(validated)} 条指令")
            return validated
        else:
            logger.warning(f"[text_filter_parser] JSON 解析失败，回退到关键词匹配")
            return _fallback_parse(text_filter, sku_list)

    except Exception as e:
        logger.error(f"[text_filter_parser] 解析失败: {e}")
        return _fallback_parse(text_filter, sku_list)


def _extract_json(text: str) -> List[Dict[str, Any]]:
    """从 LLM 输出中提取 JSON 数组"""
    # 尝试直接解析
    text = text.strip()
    if text.startswith("["):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

    # 尝试提取 ```json ... ``` 块
    m = re.search(r'```(?:json)?\s*\n?(.*?)```', text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1).strip())
        except json.JSONDecodeError:
            pass

    # 尝试提取 [ ... ] 块
    m = re.search(r'\[.*\]', text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            pass

    return []


def _fallback_parse(text_filter: str, sku_list: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    回退方案：关键词匹配解析（不依赖 LLM）
    简单匹配"不采购/暂缓/不需要"等关键词，支持部分名称匹配
    """
    results = []
    skip_keywords = ["不采购", "不需要", "暂缓", "暂停", "暂不", "不要", "停止"]
    reduce_keywords = ["减少", "降低"]
    increase_keywords = ["增加", "加大", "多采购", "追加"]
    category_skip_map = {}

    categories = sorted({sku.get("category", "") for sku in sku_list if sku.get("category")}, key=len, reverse=True)
    for category in categories:
        if category and category in text_filter and any(kw in text_filter for kw in skip_keywords):
            category_skip_map[category] = True

    for sku in sku_list:
        name = sku.get("name", "")
        sku_code = sku.get("sku", "")
        category = sku.get("category", "")

        if category_skip_map.get(category):
            results.append({
                "sku": sku_code,
                "action": "skip",
                "quantity": 0,
                "reason": f"品类指令: {category}不采购"
            })
            continue

        # 部分名称匹配：去除规格后缀（如"150ml""5片装"）再匹配
        name_base = name.split()[0] if name else ""  # 取第一个空格前的部分
        name_short = "".join(c for c in name_base if '\u4e00' <= c <= '\u9fff')  # 只取中文部分

        matched = False
        if name_short and len(name_short) >= 2 and name_short in text_filter:
            matched = True
        elif name and name in text_filter:
            matched = True

        if matched:
            # 尝试从文本中提取数字（如"减少300件""增加500件"）
            import re as _re
            qty_match = _re.search(r'(\d+)', text_filter)
            extracted_qty = int(qty_match.group(1)) if qty_match else 0

            # 判断操作类型
            for kw in skip_keywords:
                if kw in text_filter:
                    results.append({"sku": sku_code, "action": "skip", "quantity": 0, "reason": f"文本指令: {kw}"})
                    break
            else:
                for kw in reduce_keywords:
                    if kw in text_filter:
                        results.append({"sku": sku_code, "action": "reduce", "quantity": extracted_qty, "reason": f"文本指令: {kw}{extracted_qty}件" if extracted_qty else f"文本指令: {kw}"})
                        break
                else:
                    for kw in increase_keywords:
                        if kw in text_filter:
                            results.append({"sku": sku_code, "action": "increase", "quantity": extracted_qty, "reason": f"文本指令: {kw}{extracted_qty}件" if extracted_qty else f"文本指令: {kw}"})
                            break

    return results
