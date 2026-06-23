import logging

from tools.base import ToolResult, ToolContext
from services.checkin_service import CheckinService
from core.exceptions import (
    BookingNotFoundError,
    BatchOperationError,
    RoomNotFoundError,
    RoomNotAvailableError,
)

logger = logging.getLogger(__name__)


class CheckinTool:
    """入住工具 — 透传 Service 结构化数据。"""

    def execute(
        self,
        guest_name: str = "",
        guest_phone: str = "",
        room_number: str = "",
    ) -> ToolResult:
        try:
            with ToolContext() as db:
                svc = CheckinService(db)
                result = svc.checkin(
                    guest_name=guest_name or None,
                    guest_phone=guest_phone or None,
                    room_number=room_number or None,
                )

            # Service 已返回完整 dict，直接加 action 标签
            result["action"] = "checkin"
            return ToolResult.ok(message="入住成功", data=result)

        except BookingNotFoundError as e:
            detail = f"未找到 {guest_name or room_number} 的预订记录且信息不足无法办理入住" if (guest_name or room_number) else "请提供您的姓名和房号"
            return ToolResult.fail(error="BOOKING_NOT_FOUND", message=f"入住失败：{detail}")
        except RoomNotFoundError as e:
            return ToolResult.fail(error="ROOM_NOT_FOUND", message=f"入住失败：{e.message}")
        except RoomNotAvailableError as e:
            return ToolResult.fail(error="ROOM_NOT_AVAILABLE", message=f"入住失败：{e.message}")
        except Exception as e:
            logger.exception("CheckinTool 执行异常")
            return ToolResult.fail(error=type(e).__name__, message=str(e))

    def execute_batch(
        self,
        guests: list[dict],
        room_numbers: list[str] | None = None,
    ) -> ToolResult:
        if not guests:
            return ToolResult.fail(error="EMPTY_GUESTS", message="宾客列表不能为空")

        try:
            with ToolContext() as db:
                svc = CheckinService(db)
                results = svc.batch_checkin(
                    guests=guests,
                    room_numbers=room_numbers,
                )
                return ToolResult.ok(
                    message=f"批量入住成功：{len(results)} 位宾客",
                    data={
                        "action": "checkin_batch",
                        "checkins": results,
                    },
                )
        except (BookingNotFoundError, BatchOperationError) as e:
            logger.warning("批量入住失败: %s", e.message)
            return ToolResult.fail(error="BATCH_CHECKIN_FAILED", message=f"批量入住失败：{e.message}")
        except Exception as e:
            logger.exception("CheckinTool 批量执行异常")
            return ToolResult.fail(error=type(e).__name__, message=str(e))
