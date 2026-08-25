"""Debug: directly call get_sku_inventory through same path as server"""
import sys
sys.path.insert(0, "agents/采购Agent")

from procurement_agent.services.inventory_service import inventory_service

result = inventory_service.get_sku_inventory(
    category_list=[],
    goods_type="old",
    safety_stock_days=7
)
print(f"Returned {len(result)} SKUs")
for r in result:
    print(f"  {r['sku']}: stock={r['current_stock']}, safety={r['safety_stock']}, supplier={r.get('supplier','N/A')}")
