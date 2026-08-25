"""
定时任务 - 自动采购
- 每日库存检查
- 自动生成补货建议
- 自动创建采购订单（需审批）
"""


def daily_inventory_check():
    """
    每日库存检查任务
    扫描所有 SKU，检查是否低于安全库存
    """
    pass


def auto_generate_suggestions():
    """
    自动生成采购建议
    基于库存状态、销售趋势、供应商交期
    """
    pass


def auto_create_orders(suggestions: list):
    """
    根据采购建议自动创建订单（草稿状态，需人工审批）
    :param suggestions: 采购建议列表
    """
    pass
