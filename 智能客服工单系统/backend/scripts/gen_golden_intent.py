#!/usr/bin/env python3
"""M1-Day3: 生成 golden_intent.jsonl（30 条意图分类测试集）

每条格式：
{
  "id": 1,
  "question": "用户问题",
  "expected_category": "售前|售后-退换|售后-维修|售后-技术|投诉|物流|财务|建议|其他",
  "expected_priority": 1-5,   # 1 最高
  "expected_tags": ["标签1", "标签2"]
}

评测方法（M3 用）：LLM 分类输出与 expected 对比 → Accuracy
"""
import json
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "eval"

INTENT = [
    # ---- 售前（4 条）----
    {"q": "X1 音箱和上一代有什么区别？现在买有优惠吗？", "cat": "售前", "pri": 3, "tags": ["产品咨询", "促销"]},
    {"q": "我想买 10 台门锁给公司宿舍用，能便宜点吗？", "cat": "售前", "pri": 3, "tags": ["企业采购", "批量"]},
    {"q": "这个摄像头能防水吗？装在室外雨淋会不会坏？", "cat": "售前", "pri": 3, "tags": ["产品咨询", "参数"]},
    {"q": "现在下单什么时候能发货？", "cat": "售前", "pri": 2, "tags": ["发货时效"]},

    # ---- 售后-退换（5 条）----
    {"q": "音箱用了 3 天不喜欢想退货，运费谁出？", "cat": "售后-退换", "pri": 3, "tags": ["7天无理由", "退货运费"]},
    {"q": "门锁装上去才发现不合适，能退吗？", "cat": "售后-退换", "pri": 3, "tags": ["退货", "安装后"]},
    {"q": "收到的音箱有杂音，想换个新的", "cat": "售后-退换", "pri": 2, "tags": ["质量问题", "换货"]},
    {"q": "退货申请提交 2 天了还没审核，帮我催一下", "cat": "售后-退换", "pri": 1, "tags": ["催办", "审核超时"]},
    {"q": "赠品忘退了会不会影响退款？", "cat": "售后-退换", "pri": 3, "tags": ["赠品", "退款"]},

    # ---- 售后-维修（5 条）----
    {"q": "摄像头进水开不了机，能保修吗？", "cat": "售后-维修", "pri": 3, "tags": ["人为损坏", "保修判定"]},
    {"q": "门锁的电机好像坏了，怎么申请维修？", "cat": "售后-维修", "pri": 2, "tags": ["维修申请", "门锁"]},
    {"q": "维修一般要修多久？我着急用", "cat": "售后-维修", "pri": 2, "tags": ["维修周期", "加急"]},
    {"q": "保修期内维修要收费吗？", "cat": "售后-维修", "pri": 3, "tags": ["保修费用"]},
    {"q": "音箱摔了一下屏幕碎了，能修吗大概多少钱？", "cat": "售后-维修", "pri": 3, "tags": ["人为损坏", "报价"]},

    # ---- 售后-技术（4 条）----
    {"q": "音箱连不上家里的 Wi-Fi，一直提示配网失败", "cat": "售后-技术", "pri": 3, "tags": ["配网", "故障排查"]},
    {"q": "摄像头画面一直转圈加载不出来", "cat": "售后-技术", "pri": 3, "tags": ["画面异常", "故障排查"]},
    {"q": "门锁提示电量低，怎么换电池？", "cat": "售后-技术", "pri": 3, "tags": ["电池", "门锁"]},
    {"q": "App 升级后设备全部离线了", "cat": "售后-技术", "pri": 2, "tags": ["App异常", "设备离线"]},

    # ---- 投诉（4 条）----
    {"q": "你们客服电话打了一个小时都没人接，太过分了！", "cat": "投诉", "pri": 1, "tags": ["服务投诉", "客服"]},
    {"q": "说好 3 天到货现在 10 天了还没收到，我要投诉", "cat": "投诉", "pri": 1, "tags": ["物流延误", "投诉"]},
    {"q": "退的货款一直不到账，再拖我就去消协投诉", "cat": "投诉", "pri": 1, "tags": ["退款拖延", "投诉"]},
    {"q": "收到的商品和描述完全不符，怀疑是二手货", "cat": "投诉", "pri": 1, "tags": ["货不对板", "投诉"]},

    # ---- 物流（4 条）----
    {"q": "我的快递到哪了？帮我查一下", "cat": "物流", "pri": 3, "tags": ["物流查询"]},
    {"q": "可以改收货地址吗？我搬家了", "cat": "物流", "pri": 3, "tags": ["改地址"]},
    {"q": "物流显示签收但我没收到货", "cat": "物流", "pri": 2, "tags": ["异常签收", "丢件"]},
    {"q": "新疆乌鲁木齐能送吗？多久能到？", "cat": "物流", "pri": 3, "tags": ["偏远地区", "时效"]},

    # ---- 财务（2 条）----
    {"q": "发票抬头写错了能改吗？", "cat": "财务", "pri": 3, "tags": ["发票修改"]},
    {"q": "公司采购要开专票，需要提供什么？", "cat": "财务", "pri": 3, "tags": ["专票", "企业"]},

    # ---- 建议（1 条）----
    {"q": "建议你们出一个白色的音箱，放卧室好看", "cat": "建议", "pri": 4, "tags": ["产品建议"]},

    # ---- 其他（1 条）----
    {"q": "你们公司还招客服吗？", "cat": "其他", "pri": 5, "tags": ["招聘"]},
]


def main() -> None:
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    out = EVAL_DIR / "golden_intent.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for i, item in enumerate(INTENT, start=1):
            record = {
                "id": i,
                "question": item["q"],
                "expected_category": item["cat"],
                "expected_priority": item["pri"],
                "expected_tags": item["tags"],
            }
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f"已生成 {len(INTENT)} 条 golden_intent → {out}")

    from collections import Counter
    cats = Counter(item["cat"] for item in INTENT)
    print("分类分布:", dict(cats))


if __name__ == "__main__":
    main()
