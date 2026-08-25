# Part 1 直接生成完整实时工单 + 完整导出 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 订单翻译后直接生成一张完整、实时可导出的“待排”工单，并在①订单页展示 SKU 模板依据；同时补齐⑤质检“详细描述”链路。

**Architecture:** 后端继续使用内存 `Workshop`，翻译结果 + `PRODUCT_TEMPLATES` 组装完整工单；导出时实时读取 `Workshop.workOrders`。前端沿用单文件 Vue/Tailwind `index.html`，新增选中工单和模板依据面板。质检 `detailDesc` 从 AI 提取、草稿核对到入库保存全链路打通。

**Tech Stack:** Flask + LlamaIndex/DeepSeek + openpyxl + Vue 3（本地 `vue.global.prod.js`）+ Tailwind Play CDN + Python `unittest`。

## Global Constraints

- 只做 Part 1 和⑤质检 `detailDesc`；不改排产、开工、报工、异常、简报模块。
- 不新增人工审核操作；新工单直接 `status = "待排"`。
- 不接 ERP/MES/IoT，不新增数据库；数据仍来自订单 mock、DeepSeek 翻译/兜底、`PRODUCT_TEMPLATES`、内存 `Workshop`。
- “实时”指导出时读取当前 `Workshop.workOrders`，不是真实工厂数据。
- 字段名必须与设计文档一致：`processes[].line/mold`、`bom[].note`、`suggestedLine`、`leadDays`、`materialReady`、`priority`、`planStartDate`、`planEndDate`、`source`、`createdAt`、`updatedAt`、`timeline`。
- 保持现有中文界面和 `btn/card/stat-chip/progress-bar/input` 风格，不做页面重设计。
- Python 一律用 `C:\Users\32584\Desktop\车间智能协同demo\LlamaIndex\llama_index-main\.venv\Scripts\python.exe`；测试用标准库 `unittest`，不依赖 pytest。
- 文件修改用 `apply_patch`；不清理用户已有 untracked 文件。
- 代码所在 Git 仓库根目录是 `C:\Users\32584`，提交时只 add 本项目文件，路径相对仓库根目录为 `Desktop/车间智能协同demo/...`。

## File Structure

- Modify: `LlamaIndex/llama_index-main/web_chat.py`
  - `PRODUCT_TEMPLATES`：补齐产线、模具、BOM 备注、建议产线、lead days、齐套说明。
  - `Workshop.translate()`：组装完整工单对象。
  - `/qc/extract`：让 AI 抽取并默认补齐 `detailDesc`。
  - `/doc/workorder`：区分“无工单”和“指定工单不存在”。
- Modify: `LlamaIndex/llama_index-main/excelgen.py`
  - `gen_workorder_xlsx()`：输出三个 Sheet，字段完整。
- Modify: `index.html`
  - ①订单页：工单卡片可选、可单独导出、展示“SKU 模板依据”。
  - ⑤质检草稿：展示和提交 `detailDesc`。
- Create: `LlamaIndex/llama_index-main/test_part1_workorder.py`
  - 校验完整工单生成和 `/qc/extract` 的 `detailDesc`。
- Create: `LlamaIndex/llama_index-main/test_part1_export.py`
  - 校验三个 Sheet 和完整字段。

---

### Task 1: 后端生成完整工单

**Files:**
- Create: `LlamaIndex/llama_index-main/test_part1_workorder.py`
- Modify: `LlamaIndex/llama_index-main/web_chat.py`（`PRODUCT_TEMPLATES` 约 57-111 行，`Workshop.translate()` 约 312-362 行）

**Interfaces:**
- Consumes: `Workshop.orders`、`Workshop.workOrders`、`Workshop.TRANSLATIONS`、`Settings.llm.complete`。
- Produces: `Workshop.translate(order_id) -> {"ok": True, "translation": tr, "workOrder": wo}`；`wo` 为设计文档定义的完整字段对象。

- [ ] **Step 1: 写失败测试**

Create `LlamaIndex/llama_index-main/test_part1_workorder.py`:

```python
import json
import unittest

import web_chat


class FakeLLM:
    def __init__(self, text):
        self.text = text


TRANSLATION = {
    "customerCN": "绿叶家居（美国）",
    "tradeTerms": "FOB 深圳",
    "translation": "主题：采购订单 PO-20260812-007 中文翻译",
    "items": [{
        "productEN": "Polypropylene Storage Box 35L Clear",
        "productCN": "聚丙烯收纳盒 35L 透明",
        "sku": "PB-35L-CLR",
        "spec": "350×250×200mm 透明",
        "qty": 5000,
        "unit": "件",
        "unitPrice": "2.35 美元",
        "deliveryDate": "2026-09-10",
        "specialReq": "整柜装运，每件单独 PE 袋包装，条码 0123456789，FOB 深圳港",
        "confidence": "high",
    }],
}


class WorkOrderGenerationTest(unittest.TestCase):
    def setUp(self):
        self._orig_complete = web_chat.Settings.llm.complete
        web_chat.Settings.llm.complete = lambda prompt: FakeLLM(
            json.dumps(TRANSLATION, ensure_ascii=False)
        )
        web_chat.ws.seed()

    def tearDown(self):
        web_chat.Settings.llm.complete = self._orig_complete

    def test_translate_generates_complete_work_order(self):
        result = web_chat.ws.translate("ORD1")
        self.assertTrue(result.get("ok"), result)
        wo = result["workOrder"]

        self.assertEqual(wo["status"], "待排")
        self.assertIsNone(wo["line"])
        self.assertEqual(wo["orderNo"], "PO-20260812-007")
        self.assertEqual(wo["sku"], "PB-35L-CLR")
        self.assertEqual(wo["spec"], "350×250×200mm 透明")
        self.assertEqual(wo["planEndDate"], "2026-09-10")
        self.assertEqual(wo["planStartDate"], "2026-08-25")
        self.assertEqual(wo["suggestedLine"], "注塑1线")
        self.assertEqual(wo["materialReady"], "PP料齐套，PE袋/贴纸8-20到货，外箱库存充足")
        self.assertIn(wo["priority"], ["高", "中", "低"])
        self.assertTrue(wo.get("source"))
        self.assertTrue(wo.get("createdAt"))
        self.assertTrue(wo.get("updatedAt"))

        self.assertTrue(wo["processes"])
        self.assertTrue(all(p.get("line") for p in wo["processes"]))
        self.assertTrue(all("mold" in p for p in wo["processes"]))
        self.assertEqual(wo["processes"][0]["mold"], "M-PB35L-A")

        self.assertTrue(wo["bom"])
        self.assertTrue(all(b.get("note") for b in wo["bom"]))
        self.assertTrue(any(b.get("code") == "M-LB-012" for b in wo["bom"]))

        self.assertIn("生成", [s["step"] for s in wo["timeline"]])
        self.assertEqual(wo["timeline"][0]["actor"], "翻译Agent")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
cd "C:\Users\32584\Desktop\车间智能协同demo\LlamaIndex\llama_index-main"
.\\.venv\\Scripts\\python.exe -m unittest test_part1_workorder -v
```

Expected: FAIL，例如 `KeyError: 'priority'` 或 `AssertionError: False is not true`。

- [ ] **Step 3: 补齐 `PRODUCT_TEMPLATES`**

Replace the current `PRODUCT_TEMPLATES` dict in `web_chat.py` with:

```python
    # sku -> 工序模板 / BOM 模板（翻译生成工单时按 sku 取）
    PRODUCT_TEMPLATES = {
        "PB-35L-CLR": {
            "product": "聚丙烯收纳盒 35L 透明", "spec": "350×250×200mm 透明",
            "suggestedLine": "注塑1线", "leadDays": 16,
            "materialReady": "PP料齐套，PE袋/贴纸8-20到货，外箱库存充足",
            "processes": [
                {"seq": 1, "name": "注塑成型", "line": "注塑1线", "mold": "M-PB35L-A", "stdTime": "0.45 h/百件"},
                {"seq": 2, "name": "去毛刺检验", "line": "后处理组", "mold": "-", "stdTime": "0.20 h/百件"},
                {"seq": 3, "name": "包装入箱", "line": "包装1线", "mold": "-", "stdTime": "0.30 h/百件"},
            ],
            "bom": [
                {"material": "PP 注塑料", "code": "M-PP-001", "qty": 5100, "unit": "kg", "lossRate": "2%", "note": "含损耗，单重约1.02kg"},
                {"material": "PE 包装袋", "code": "M-PB-035", "qty": 5050, "unit": "个", "lossRate": "1%", "note": "35L规格，每件独立包装"},
                {"material": "条码贴纸", "code": "M-LB-012", "qty": 5050, "unit": "张", "lossRate": "1%", "note": "条码 0123456789"},
                {"material": "外箱", "code": "M-CB-35", "qty": 210, "unit": "个", "lossRate": "0%", "note": "24件/箱"},
            ],
        },
        "PB-25L-BLU": {
            "product": "收纳盒 25L 蓝色", "spec": "300×200×160mm 蓝色",
            "suggestedLine": "注塑1线", "leadDays": 8,
            "materialReady": "PP料齐套，标签/箱规供应商确认中",
            "processes": [
                {"seq": 1, "name": "注塑成型", "line": "注塑1线", "mold": "M-PB25L-A", "stdTime": "0.40 h/百件"},
                {"seq": 2, "name": "去毛刺检验", "line": "后处理组", "mold": "-", "stdTime": "0.18 h/百件"},
                {"seq": 3, "name": "包装入箱", "line": "包装1线", "mold": "-", "stdTime": "0.25 h/百件"},
            ],
            "bom": [
                {"material": "PP 注塑料", "code": "M-PP-001", "qty": 4100, "unit": "kg", "lossRate": "2%", "note": "含损耗，单重约1.37kg"},
                {"material": "客户标签", "code": "M-LB-025", "qty": 4050, "unit": "张", "lossRate": "1%", "note": "客户自有标签，贴标后装箱"},
                {"material": "PE 包装袋", "code": "M-PB-025", "qty": 4050, "unit": "个", "lossRate": "1%", "note": "25L规格"},
                {"material": "外箱", "code": "M-CB-25", "qty": 170, "unit": "个", "lossRate": "0%", "note": "24件/箱"},
            ],
        },
        "PB-50L-GRY": {
            "product": "收纳盒 50L 灰色", "spec": "400×300×220mm 灰色",
            "suggestedLine": "注塑1线", "leadDays": 7,
            "materialReady": "PP料齐套，外箱库存充足，堆叠测试报告待品质准备",
            "processes": [
                {"seq": 1, "name": "注塑成型", "line": "注塑1线", "mold": "M-PB50L-A", "stdTime": "0.55 h/百件"},
                {"seq": 2, "name": "去毛刺检验", "line": "后处理组", "mold": "-", "stdTime": "0.25 h/百件"},
                {"seq": 3, "name": "包装入箱", "line": "包装1线", "mold": "-", "stdTime": "0.35 h/百件"},
            ],
            "bom": [
                {"material": "PP 注塑料", "code": "M-PP-001", "qty": 7600, "unit": "kg", "lossRate": "2%", "note": "含损耗，单重约5.07kg"},
                {"material": "PE 包装袋", "code": "M-PB-050", "qty": 3050, "unit": "个", "lossRate": "1%", "note": "50L规格"},
                {"material": "外箱", "code": "M-CB-50", "qty": 130, "unit": "个", "lossRate": "0%", "note": "50L标准箱规"},
            ],
        },
        "PB-45L-RED": {
            "product": "收纳盒 45L 红色", "spec": "380×280×200mm 红色",
            "suggestedLine": "装配1线", "leadDays": 7,
            "materialReady": "PP料/卡扣齐套，外箱库存充足",
            "processes": [
                {"seq": 1, "name": "注塑成型", "line": "注塑1线", "mold": "M-PB45L-A", "stdTime": "0.50 h/百件"},
                {"seq": 2, "name": "装配卡扣", "line": "装配1线", "mold": "M-KK-01", "stdTime": "0.30 h/百件"},
                {"seq": 3, "name": "包装入箱", "line": "包装1线", "mold": "-", "stdTime": "0.30 h/百件"},
            ],
            "bom": [
                {"material": "PP 注塑料", "code": "M-PP-001", "qty": 6200, "unit": "kg", "lossRate": "2%", "note": "含损耗，单重约3.1kg"},
                {"material": "卡扣", "code": "M-KK-01", "qty": 3050, "unit": "个", "lossRate": "1%", "note": "需做500次开合疲劳测试"},
                {"material": "外箱", "code": "M-CB-45", "qty": 150, "unit": "个", "lossRate": "0%", "note": "45L标准箱规"},
            ],
        },
    }
```
