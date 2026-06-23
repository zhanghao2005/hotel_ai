import logging

from tools.base import ToolResult, ToolContext
from services.checkout_service import CheckoutService
from core.exceptions import (
    CheckinNotFoundError,
    BookingNotFoundError,
    BatchOperationError,
)

logger = logging.getLogger(__name__)


class CheckoutTool:
    """退房工具 — 透传 Service 结构化数据。"""

    def execute(
        self,
        guest_name: str = "",
        room_number: str = "",
        payment_method: str | None = None,
        amount: float | None = None,
    ) -> ToolResult:
        try:
            with ToolContext() as db:
                svc = CheckoutService(db)
                result = svc.checkout(
                    guest_name=guest_name or None,
                    room_number=room_number or None,
                    payment_method=payment_method,
                    amount=amount,
                )

            # Service 已返回完整 dict，直接加 action 标签
            result["action"] = "checkout"
            return ToolResult.ok(message="退房成功", data=result)

        except CheckinNotFoundError as e:
            detail = f"未找到 {guest_name or room_number} 的入住或预订记录" if (guest_name or room_number) else "请提供您的姓名或房号"
            return ToolResult.fail(error="CHECKIN_NOT_FOUND", message=f"退房失败：{detail}。")
        except Exception as e:
            logger.exception("CheckoutTool 执行异常")
            return ToolResult.fail(error=type(e).__name__, message=str(e))

    def execute_batch(
        self,
        guest_names: list[str] | None = None,
        room_numbers: list[str] | None = None,
        payment_method: str | None = None,
    ) -> ToolResult:
        if not guest_names and not room_numbers:
            return ToolResult.fail(error="EMPTY_INPUT", message="请提供宾客姓名或房间号列表")

        try:
            with ToolContext() as db:
                svc = CheckoutService(db)
                results = svc.batch_checkout(
                    guest_names=guest_names,
                    room_numbers=room_numbers,
                    payment_method=payment_method,
                )
                return ToolResult.ok(
                    message=f"批量退房成功：{len(results)} 位宾客",
                    data={
                        "action": "checkout_batch",
                        "checkouts": results,
                    },
                )
        except (CheckinNotFoundError, BatchOperationError) as e:
            logger.warning("批量退房失败: %s", e.message)
            return ToolResult.fail(error="BATCH_CHECKOUT_FAILED", message=f"批量退房失败：{e.message}")
        except Exception as e:
            logger.exception("CheckoutTool 批量执行异常")
            return ToolResult.fail(error=type(e).__name__, message=str(e))
