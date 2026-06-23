import logging

from tools.base import ToolResult, ToolContext
from services.booking_service import BookingService
from core.lock import room_lock
from core.exceptions import BatchOperationError

logger = logging.getLogger(__name__)


class BookingTool:
    """预订工具 — 支持单人预订和批量预订。

    企业级设计原则：
      - Tool 只负责透传 Service 的结构化数据 + 添加 action 标签
      - 不生成自然语言，不访问 ORM 对象
      - 所有数据字段由 Service 在 commit 前从活 ORM 提取，100% 准确
    """

    def execute(
        self,
        guest_name: str,
        guest_phone: str,
        room_number: str = "",
        checkin_date: str | None = None,
        checkout_date: str | None = None,
        special_requests: str | None = None,
    ) -> ToolResult:
        try:
            with ToolContext() as db:
                svc = BookingService(db)
                if not room_number:
                    rooms = svc.get_available_rooms()
                    if not rooms:
                        return ToolResult.fail(error="NO_AVAILABLE_ROOM", message="抱歉，当前没有空房。")
                    room_number = rooms[0].room_number

                with room_lock(room_number) as acquired:
                    if not acquired:
                        return ToolResult.fail(
                            error="LOCK_CONFLICT",
                            message=f"{room_number} 号房间正在被其他用户预订，请稍后再试。",
                        )
                    result = svc.create_booking(
                        guest_name=guest_name,
                        guest_phone=guest_phone,
                        room_number=room_number,
                        checkin_date=checkin_date,
                        checkout_date=checkout_date,
                        special_requests=special_requests,
                    )

                # Service 已返回完整 dict，直接加 action 标签
                result["action"] = "booking"
                return ToolResult.ok(message="预订成功", data=result)

        except Exception as e:
            logger.exception("BookingTool 执行异常")
            return ToolResult.fail(error=type(e).__name__, message=str(e))

    def execute_batch(
        self,
        guests: list[dict],
        room_type: str | None = None,
        room_numbers: list[str] | None = None,
        checkin_date: str | None = None,
        checkout_date: str | None = None,
        special_requests: str | None = None,
    ) -> ToolResult:
        if not guests:
            return ToolResult.fail(error="EMPTY_GUESTS", message="宾客列表不能为空")

        try:
            with ToolContext() as db:
                svc = BookingService(db)
                results = svc.create_batch_booking(
                    guests=guests,
                    room_type=room_type,
                    room_numbers=room_numbers,
                    checkin_date=checkin_date,
                    checkout_date=checkout_date,
                    special_requests=special_requests,
                )
                return ToolResult.ok(
                    message=f"批量预订成功：{len(results)} 间房间",
                    data={
                        "action": "booking_batch",
                        "bookings": results,
                    },
                )
        except BatchOperationError as e:
            logger.warning("批量预订失败: %s", e.message)
            return ToolResult.fail(error="BATCH_BOOKING_FAILED", message=e.message)
        except Exception as e:
            logger.exception("BookingTool 批量执行异常")
            return ToolResult.fail(error=type(e).__name__, message=str(e))
