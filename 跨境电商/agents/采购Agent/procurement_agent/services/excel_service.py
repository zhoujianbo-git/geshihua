"""
采购审核 Excel 导出服务
──────────────────────────────────────────
将审核明细导出为 .xlsx 文件，供飞书卡片下载和归档使用。
"""

import os
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional

from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

logger = logging.getLogger("excel_service")

# Excel 文件存储目录
EXPORT_DIR = Path(__file__).resolve().parent.parent.parent / "exports"
EXPORT_DIR.mkdir(exist_ok=True)


class ExcelService:
    """采购审核 Excel 导出服务"""

    def generate_review_excel(self, review_id: str, items: List[Dict], 
                               approver: str = "", total_qty: int = 0) -> str:
        """
        生成审核单 Excel 文件
        
        Args:
            review_id: 审核单号
            items: 审核明细列表
            approver: 审批人
            total_qty: 总采购量
            
        Returns:
            生成的文件路径（相对路径，供下载 API 使用）
        """
        wb = Workbook()
        ws = wb.active
        ws.title = "采购审核单"

        # ── 样式定义 ──
        header_font = Font(name="微软雅黑", size=14, bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="1890FF", end_color="1890FF", fill_type="solid")
        sub_font = Font(name="微软雅黑", size=10, color="666666")
        col_header_font = Font(name="微软雅黑", size=10, bold=True, color="FFFFFF")
        col_header_fill = PatternFill(start_color="434343", end_color="434343", fill_type="solid")
        urgent_fill = PatternFill(start_color="FFF2E8", end_color="FFF2E8", fill_type="solid")
        border = Border(
            left=Side(style="thin"), right=Side(style="thin"),
            top=Side(style="thin"), bottom=Side(style="thin")
        )

        # ── 标题区 ──
        ws.merge_cells("A1:I1")
        title_cell = ws["A1"]
        title_cell.value = f"采购审核单 — {review_id}"
        title_cell.font = header_font
        title_cell.fill = header_fill
        title_cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 40

        # ── 摘要信息 ──
        ws.merge_cells("A2:I2")
        info_cell = ws["A2"]
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        info_cell.value = f"审批人：{approver}  |  总采购量：{total_qty:,} 件  |  SKU 数：{len(items)}  |  生成时间：{now_str}"
        info_cell.font = sub_font
        info_cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[2].height = 25

        # ── 列头 ──
        headers = ["序号", "SKU编码", "商品名称", "品类", "当前库存", "日均销量",
                    "可售天数", "AI建议量", "最终采购量"]
        col_widths = [6, 22, 28, 12, 10, 10, 10, 12, 12]

        for col_idx, (header, width) in enumerate(zip(headers, col_widths), 1):
            cell = ws.cell(row=4, column=col_idx, value=header)
            cell.font = col_header_font
            cell.fill = col_header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = border
            ws.column_dimensions[cell.column_letter].width = width
        ws.row_dimensions[4].height = 28

        # ── 数据行 ──
        for row_idx, item in enumerate(items, 1):
            data_row = row_idx + 4
            sku = item.get("sku", "")
            name = item.get("sku_name", "")
            category = item.get("category", "")
            stock = item.get("current_stock", 0)
            daily_avg = item.get("daily_sales_avg", 0) or 0
            ai_qty = item.get("ai_suggested_qty", 0)
            final_qty = item.get("human_modified_qty") or ai_qty
            
            available_days = round(stock / daily_avg, 1) if daily_avg > 0 else 999

            row_data = [row_idx, sku, name, category, stock, 
                       daily_avg, available_days, ai_qty, final_qty]

            is_urgent = available_days < 3
            for col_idx, value in enumerate(row_data, 1):
                cell = ws.cell(row=data_row, column=col_idx, value=value)
                cell.font = Font(name="微软雅黑", size=9)
                cell.alignment = Alignment(horizontal="center" if col_idx <= 1 or col_idx >= 5 else "left",
                                          vertical="center")
                cell.border = border
                if is_urgent:
                    cell.fill = urgent_fill

        # ── 保存文件 ──
        filename = f"{review_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}.xlsx"
        filepath = EXPORT_DIR / filename
        wb.save(str(filepath))
        logger.info(f"[Excel] 已生成: {filepath}")

        return filename

    def get_file_path(self, filename: str) -> Optional[Path]:
        """根据文件名获取完整路径"""
        filepath = EXPORT_DIR / filename
        if filepath.exists():
            return filepath
        return None


# 全局实例
excel_service = ExcelService()
