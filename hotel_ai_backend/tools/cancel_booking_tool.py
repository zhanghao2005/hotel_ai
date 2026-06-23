import logging

from tools.base import ToolResult, ToolContext
from services.booking_service import BookingService
from crud.booking import BookingRepository

logger = logging.getLogger(__name__)


class CancelBookingTool:
    """取消预订工具"""

    def execute(self, guest_name: str = "", room_number: str = "",
                phone: str = "") -> ToolResult:
        try:
            with ToolContext() as db:
                repo = BookingRepository(db)
                booking = None
                if guest_name and room_number:
                    booking = repo.find_by_guest_and_room(guest_name, room_number)
                if not booking and guest_name:
                    booking = repo.find_by_guest_name(guest_name)
                if not booking and phone and room_number:
                    booking = repo.find_by_phone_and_room(phone, room_number)
                if not booking:
                    return ToolResult.fail(
                        error="BOOKING_NOT_FOUND",
                        message=f"未找到 {guest_name or phone or ''} 的有效预订记录",
                    )

                booking.status = "cancelled"
                db.commit()

                room_number = ""
                for bi in booking.room_items:
                    if bi.room:
                        room_number = bi.room.room_number
                        bi.room.status = "available"
                        break

                logger.info("取消预订成功: booking=%s guest=%s room=%s",
                            booking.id, guest_name, room_number)
                return ToolResult.ok(
                    message="预订已取消",
                    data={
                        "action": "cancel",
                        "guest_name": booking.guest.name if booking.guest else guest_name,
                        "room_number": room_number,
                        "booking_id": str(booking.id),
                        "status": "cancelled",
                    },
                )

        except Exception as e:
            logger.exception("CancelBookingTool 执行异常")
            return ToolResult.fail(error=type(e).__name__, message=str(e))
