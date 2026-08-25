"""
成本分析服务
──────────────────────────────────────────
职责：
  1. 采购成本趋势分析（指定 SKU 在时间范围内的采购单价变化）
  2. 价格波动分析（标准差、波动率、最高/最低价）
  3. 成本优化建议（批量采购、替代供应商、采购时机）

数据来源：procurement_service 的订单历史数据（JSON 文件）
后续可接入供应商报价系统获取更精确的市场价格数据
"""

import logging
import statistics
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from collections import defaultdict

logger = logging.getLogger("cost_analysis")


def _get_historical_prices(sku: str, days: int = 90) -> List[Dict]:
    """
    从历史订单中提取指定 SKU 的采购价格记录

    遍历所有已完成订单，提取包含该 SKU 的明细行价格

    :param sku: 商品 SKU
    :param days: 查询最近 N 天
    :return: [{"date": "2026-07-01", "unit_price": 18.50, "quantity": 330, "supplier": "xxx"}, ...]
    """
    # 延迟导入，避免循环依赖
    from procurement_agent.services.procurement_service import list_orders

    orders = list_orders(limit=500)
    cutoff = (datetime.now() - timedelta(days=days)).isoformat()

    price_records = []
    for order in orders:
        # 只统计已完成的订单（approved/ordered/received）
        if order.get("status") not in ("approved", "ordered", "received"):
            continue
        if order.get("created_at", "") < cutoff:
            continue

        for item in order.get("items", []):
            if item.get("sku") == sku:
                price_records.append({
                    "date": order.get("created_at", "")[:10],
                    "unit_price": item.get("unit_price", 0),
                    "quantity": item.get("quantity", 0),
                    "supplier": order.get("supplier", "未知"),
                    "order_id": order.get("order_id", "")
                })

    # 按日期排序
    price_records.sort(key=lambda x: x["date"])
    return price_records


def _get_all_sku_prices(days: int = 90) -> Dict[str, List[Dict]]:
    """
    获取所有 SKU 的历史采购价格（按 SKU 分组）

    :param days: 查询最近 N 天
    :return: { sku: [price_records], ... }
    """
    from procurement_agent.services.procurement_service import list_orders

    orders = list_orders(limit=500)
    cutoff = (datetime.now() - timedelta(days=days)).isoformat()

    sku_prices = defaultdict(list)
    for order in orders:
        if order.get("status") not in ("approved", "ordered", "received"):
            continue
        if order.get("created_at", "") < cutoff:
            continue

        for item in order.get("items", []):
            sku = item.get("sku", "unknown")
            sku_prices[sku].append({
                "date": order.get("created_at", "")[:10],
                "unit_price": item.get("unit_price", 0),
                "quantity": item.get("quantity", 0),
                "supplier": order.get("supplier", "未知"),
            })

    return dict(sku_prices)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  核心分析接口
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def analyze_cost_trend(sku: str, days: int = 30) -> Dict:
    """
    分析指定 SKU 的采购成本趋势

    输出内容：
      - 时间范围内每次采购的单价记录
      - 加权平均成本（按采购量加权）
      - 趋势判断：上涨 / 下降 / 稳定
      - 环比变化率（最近一次 vs 上一次）

    :param sku: 商品 SKU
    :param days: 分析天数（默认30天）
    :return: 成本趋势报告
    """
    logger.info(f"分析成本趋势: SKU={sku}, 天数={days}")

    price_records = _get_historical_prices(sku, days)

    if not price_records:
        return {
            "sku": sku,
            "period": f"最近{days}天",
            "records": [],
            "trend": "无数据",
            "message": "该 SKU 在指定时间范围内无采购记录"
        }

    # 提取单价序列
    prices = [r["unit_price"] for r in price_records if r["unit_price"] > 0]

    if not prices:
        return {
            "sku": sku,
            "period": f"最近{days}天",
            "records": price_records,
            "trend": "无有效价格",
            "message": "所有记录单价为0"
        }

    # 加权平均成本 = Σ(单价 × 数量) / Σ(数量)
    total_cost = sum(r["unit_price"] * r["quantity"] for r in price_records)
    total_qty = sum(r["quantity"] for r in price_records)
    weighted_avg = total_cost / total_qty if total_qty > 0 else 0

    # 趋势判断：对比前半段和后半段均价
    mid = len(prices) // 2
    first_half_avg = statistics.mean(prices[:mid]) if mid > 0 else prices[0]
    second_half_avg = statistics.mean(prices[mid:]) if mid > 0 else prices[-1]

    if first_half_avg > 0:
        change_rate = (second_half_avg - first_half_avg) / first_half_avg * 100
    else:
        change_rate = 0

    if change_rate > 3:
        trend = "上涨"
    elif change_rate < -3:
        trend = "下降"
    else:
        trend = "稳定"

    # 环比变化率（最近一次 vs 上一次）
    recent_change = 0
    if len(prices) >= 2:
        prev = prices[-2]
        curr = prices[-1]
        if prev > 0:
            recent_change = round((curr - prev) / prev * 100, 2)

    result = {
        "sku": sku,
        "period": f"最近{days}天",
        "records": price_records,
        "record_count": len(price_records),
        "weighted_avg_cost": round(weighted_avg, 2),
        "latest_price": prices[-1],
        "min_price": min(prices),
        "max_price": max(prices),
        "trend": trend,
        "change_rate": round(change_rate, 2),
        "recent_change_rate": recent_change,
        "analyzed_at": datetime.now().isoformat()
    }

    logger.info(f"成本趋势分析完成: {sku}, 趋势={trend}, 加权均价=¥{weighted_avg:.2f}")
    return result


def analyze_price_volatility(sku: str, days: int = 90) -> Dict:
    """
    分析指定 SKU 的采购价格波动

    输出内容：
      - 价格标准差（衡量波动幅度）
      - 变异系数 CV（标准差/均值，标准化波动率）
      - 最高/最低价及对应日期
      - 波动等级：低波动(<5%) / 中波动(5-15%) / 高波动(>15%)

    用途：
      - 高波动 SKU 建议锁定长期合同价
      - 低波动 SKU 可灵活选择供应商

    :param sku: 商品 SKU
    :param days: 分析天数（默认90天）
    :return: 价格波动分析报告
    """
    logger.info(f"分析价格波动: SKU={sku}, 天数={days}")

    price_records = _get_historical_prices(sku, days)
    prices = [r["unit_price"] for r in price_records if r["unit_price"] > 0]

    if len(prices) < 2:
        return {
            "sku": sku,
            "period": f"最近{days}天",
            "volatility_level": "数据不足",
            "message": "至少需要2条有效价格记录才能计算波动"
        }

    # 统计指标
    mean_price = statistics.mean(prices)
    stdev_price = statistics.stdev(prices)
    cv = (stdev_price / mean_price * 100) if mean_price > 0 else 0  # 变异系数

    # 最高/最低价及对应记录
    max_record = max(price_records, key=lambda r: r["unit_price"])
    min_record = min(price_records, key=lambda r: r["unit_price"])

    # 波动等级
    if cv < 5:
        level = "低波动"
        level_desc = "价格稳定，适合灵活采购"
    elif cv < 15:
        level = "中波动"
        level_desc = "价格有一定波动，建议关注市场动态"
    else:
        level = "高波动"
        level_desc = "价格波动剧烈，建议锁定长期合同价或寻找替代供应商"

    # 按供应商统计价格差异
    supplier_prices = defaultdict(list)
    for r in price_records:
        if r["unit_price"] > 0:
            supplier_prices[r["supplier"]].append(r["unit_price"])

    supplier_comparison = []
    for supplier, sp in supplier_prices.items():
        supplier_comparison.append({
            "supplier": supplier,
            "avg_price": round(statistics.mean(sp), 2),
            "order_count": len(sp),
            "min_price": round(min(sp), 2),
            "max_price": round(max(sp), 2)
        })
    supplier_comparison.sort(key=lambda x: x["avg_price"])

    result = {
        "sku": sku,
        "period": f"最近{days}天",
        "sample_count": len(prices),
        "mean_price": round(mean_price, 2),
        "stdev": round(stdev_price, 2),
        "cv_percent": round(cv, 2),
        "volatility_level": level,
        "level_description": level_desc,
        "max_price": {
            "price": max_record["unit_price"],
            "date": max_record["date"],
            "supplier": max_record["supplier"]
        },
        "min_price": {
            "price": min_record["unit_price"],
            "date": min_record["date"],
            "supplier": min_record["supplier"]
        },
        "supplier_comparison": supplier_comparison,
        "analyzed_at": datetime.now().isoformat()
    }

    logger.info(f"价格波动分析完成: {sku}, CV={cv:.2f}%, 等级={level}")
    return result


def suggest_cost_optimization(top_n: int = 10) -> List[Dict]:
    """
    生成全局成本优化建议

    分析逻辑：
      1. 扫描所有 SKU 的历史采购数据
      2. 识别高波动 SKU → 建议锁定合同价
      3. 识别多供应商采购的 SKU → 建议集中采购量给最低价供应商
      4. 识别采购频次高的 SKU → 建议合并订单批量采购降低物流成本
      5. 识别近期涨价的 SKU → 建议提前囤货或寻找替代品

    :param top_n: 返回前 N 条最重要的建议
    :return: 优化建议列表，每条包含 {type, sku, suggestion, potential_saving, priority}
    """
    logger.info("生成全局成本优化建议...")

    all_prices = _get_all_sku_prices(days=90)
    suggestions = []

    for sku, records in all_prices.items():
        prices = [r["unit_price"] for r in records if r["unit_price"] > 0]
        if len(prices) < 2:
            continue

        mean_price = statistics.mean(prices)
        stdev = statistics.stdev(prices)
        cv = (stdev / mean_price * 100) if mean_price > 0 else 0
        total_qty = sum(r["quantity"] for r in records)
        total_cost = sum(r["unit_price"] * r["quantity"] for r in records)
        order_count = len(records)

        # ── 规则1：高波动 SKU → 锁定合同价 ──
        if cv > 15:
            # 如果用最低价采购，能省多少
            min_price = min(prices)
            potential_saving = (mean_price - min_price) * total_qty
            if potential_saving > 0:
                suggestions.append({
                    "type": "锁定合同价",
                    "sku": sku,
                    "suggestion": f"该 SKU 价格波动率 {cv:.1f}%，建议与供应商签订长期固定价格合同",
                    "potential_saving": round(potential_saving, 2),
                    "priority": "high" if potential_saving > 5000 else "medium",
                    "detail": f"当前均价 ¥{mean_price:.2f}，最低价 ¥{min_price:.2f}，"
                              f"如果按最低价采购可节省约 ¥{potential_saving:.0f}"
                })

        # ── 规则2：多供应商 → 集中采购 ──
        suppliers = set(r["supplier"] for r in records)
        if len(suppliers) > 1:
            supplier_avg = defaultdict(list)
            for r in records:
                supplier_avg[r["supplier"]].append(r["unit_price"])

            best_supplier = min(supplier_avg.items(), key=lambda x: statistics.mean(x[1]))
            worst_supplier = max(supplier_avg.items(), key=lambda x: statistics.mean(x[1]))
            best_avg = statistics.mean(best_supplier[1])
            worst_avg = statistics.mean(worst_supplier[1])

            # 如果把最差供应商的量转给最优供应商
            worst_qty = sum(r["quantity"] for r in records if r["supplier"] == worst_supplier[0])
            saving = (worst_avg - best_avg) * worst_qty
            if saving > 0:
                suggestions.append({
                    "type": "集中采购",
                    "sku": sku,
                    "suggestion": f"该 SKU 有 {len(suppliers)} 家供应商，建议将采购量集中到最低价供应商「{best_supplier[0]}」",
                    "potential_saving": round(saving, 2),
                    "priority": "high" if saving > 3000 else "medium",
                    "detail": f"最优供应商「{best_supplier[0]}」均价 ¥{best_avg:.2f}，"
                              f"最差供应商「{worst_supplier[0]}」均价 ¥{worst_avg:.2f}"
                })

        # ── 规则3：高频采购 → 合并订单 ──
        if order_count >= 5:
            # 假设每次订单固定物流成本 ¥200，合并后节省的物流费
            logistics_saving = (order_count - 1) * 200
            suggestions.append({
                "type": "合并订单",
                "sku": sku,
                "suggestion": f"该 SKU 近90天采购 {order_count} 次，建议合并为更少批次以降低物流成本",
                "potential_saving": logistics_saving,
                "priority": "medium" if logistics_saving > 1000 else "low",
                "detail": f"当前 {order_count} 次采购，预估物流成本 ¥{order_count * 200}，"
                          f"合并为1次可节省约 ¥{logistics_saving}"
            })

        # ── 规则4：近期涨价 → 提前囤货预警 ──
        if len(prices) >= 3:
            recent = prices[-1]
            prev_avg = statistics.mean(prices[:-1])
            if prev_avg > 0:
                increase = (recent - prev_avg) / prev_avg * 100
                if increase > 10:
                    suggestions.append({
                        "type": "涨价预警",
                        "sku": sku,
                        "suggestion": f"该 SKU 最近一次采购价 ¥{recent:.2f} 较历史均价 ¥{prev_avg:.2f} 上涨 {increase:.1f}%",
                        "potential_saving": round((recent - prev_avg) * total_qty / order_count, 2),
                        "priority": "high" if increase > 20 else "medium",
                        "detail": "建议寻找替代供应商或在价格回落时提前囤货"
                    })

    # 按潜在节省金额排序，取前 N 条
    suggestions.sort(key=lambda x: x["potential_saving"], reverse=True)
    result = suggestions[:top_n]

    total_potential = sum(s["potential_saving"] for s in result)
    logger.info(f"成本优化建议生成完成: 共{len(result)}条, 预估总节省 ¥{total_potential:.0f}")

    return result
