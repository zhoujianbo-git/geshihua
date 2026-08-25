"""
人工审核服务 — MySQL 存储
──────────────────────────────────────────
审核AI生成的采购建议，支持修改、审批通过/拒绝、批量审批
"""

from typing import List, Optional, Dict, Tuple
from datetime import datetime
import logging

from procurement_agent.core.db import execute_query, execute_insert

logger = logging.getLogger("review_service")


class ReviewService:
    """人工审核服务：修改AI建议数据 + 审批通过/拒绝"""

    def __init__(self):
        pass

    # ── 待审核列表 ────────────────────────────────────

    async def list_pending_reviews(self, status: str = "pending") -> List[dict]:
        """
        获取待审核的采购建议列表
        :param status: pending=待审核 / approved=已通过 / rejected=已拒绝 / all=全部
        :return: 审核记录列表
        """
        if status == "all":
            rows = execute_query(
                "SELECT * FROM review_records ORDER BY created_at DESC"
            )
        else:
            rows = execute_query(
                "SELECT * FROM review_records WHERE status = :status ORDER BY created_at DESC",
                {"status": status}
            )
        return rows

    async def get_review_detail(self, review_id: str) -> Optional[dict]:
        """
        获取单条审核详情（含明细）
        :param review_id: 审核记录ID
        :return: 审核详情（含AI原始建议 + 人工修改后的数据）
        """
        records = execute_query(
            "SELECT * FROM review_records WHERE review_id = :review_id",
            {"review_id": review_id}
        )
        if not records:
            return None

        record = records[0]
        items = execute_query(
            "SELECT * FROM review_items WHERE review_id = :review_id ORDER BY id",
            {"review_id": review_id}
        )
        # Decimal → float
        for item in items:
            for k in ("daily_sales_avg",):
                if k in item and item[k] is not None:
                    item[k] = float(item[k])

        record["items"] = items
        return record

    # ── 修改AI建议 ────────────────────────────────────

    async def update_suggested_quantity(
        self,
        review_id: str,
        sku: str,
        new_quantity: int,
        reason: str = ""
    ) -> Tuple[bool, str]:
        """
        人工修改AI建议的采购数量
        """
        try:
            execute_insert(
                """UPDATE review_items 
                   SET human_modified_qty = :qty, modify_reason = :reason
                   WHERE review_id = :review_id AND sku = :sku""",
                {"qty": new_quantity, "reason": reason,
                 "review_id": review_id, "sku": sku}
            )
            logger.info(f"人工修改 {sku} 采购量 → {new_quantity}，原因：{reason}")
            return True, "修改成功"
        except Exception as e:
            logger.error(f"修改采购量失败: {e}")
            return False, str(e)

    # ── 审批操作 ──────────────────────────────────────

    async def approve_review(
        self,
        review_id: str,
        approver: str,
        comment: str = ""
    ) -> Tuple[bool, str]:
        """审批通过"""
        try:
            # 计算最终总数量
            items = execute_query(
                """SELECT sku, ai_suggested_qty, human_modified_qty 
                   FROM review_items WHERE review_id = :review_id""",
                {"review_id": review_id}
            )
            total_final = sum(
                (item.get("human_modified_qty") or item["ai_suggested_qty"])
                for item in items
            )

            updated = execute_insert(
                """UPDATE review_records SET status='approved', approver=:approver,
                   comment=:comment, total_final_qty=:total_final, reviewed_at=:now
                   WHERE review_id=:review_id AND status='pending'""",
                {"approver": approver, "comment": comment,
                 "total_final": total_final, "now": datetime.now().isoformat(),
                 "review_id": review_id}
            )
            if updated == 0:
                logger.info(f"审核单已处理或不存在，跳过重复通过: {review_id}")
                return False, "审核单已处理或不存在"
            logger.info(f"审核通过: {review_id}，审批人: {approver}")
            return True, "审批通过"
        except Exception as e:
            logger.error(f"审批失败: {e}")
            return False, str(e)

    async def reject_review(
        self,
        review_id: str,
        approver: str,
        reason: str = ""
    ) -> Tuple[bool, str]:
        """审批拒绝"""
        try:
            updated = execute_insert(
                """UPDATE review_records SET status='rejected', approver=:approver,
                   comment=:reason, total_final_qty=0, reviewed_at=:now
                   WHERE review_id=:review_id AND status='pending'""",
                {"approver": approver, "reason": reason,
                 "now": datetime.now().isoformat(), "review_id": review_id}
            )
            if updated == 0:
                logger.info(f"审核单已处理或不存在，跳过重复驳回: {review_id}")
                return False, "审核单已处理或不存在"
            logger.info(f"审核拒绝: {review_id}，审批人: {approver}，原因: {reason}")
            return True, "已拒绝"
        except Exception as e:
            logger.error(f"拒绝失败: {e}")
            return False, str(e)

    # ── 批量审批 ──────────────────────────────────────

    async def batch_approve(
        self,
        review_ids: List[str],
        approver: str
    ) -> Tuple[int, int]:
        """批量审批通过"""
        success = 0
        for rid in review_ids:
            ok, _ = await self.approve_review(rid, approver)
            if ok:
                success += 1
        return success, len(review_ids) - success


# 全局实例
review_service = ReviewService()
