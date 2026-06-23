from uuid import UUID

from sqlalchemy.orm import Session, joinedload

from crud.room import RoomRepository
from core.exceptions import RoomNotFoundError
from models import Room, Booking, BookingRoomItem, CheckinRecord, Guest


class RoomService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = RoomRepository(db)

    def get_all(self):
        return self.repo.get_all()

    def get_available(self):
        return self.repo.get_available()

    def get_by_number(self, room_number: str):
        room = self.repo.get_by_number(room_number)
        if not room:
            raise RoomNotFoundError(f"房间 {room_number} 不存在")
        return room

    def change_status(
        self, room_id: UUID, expected_version: int, new_status: str,
        changed_by: UUID | None = None, note: str | None = None,
    ) -> bool:
        return self.repo.optimistic_update_status(room_id, expected_version, new_status, changed_by, note)

    # ============================================================
    # 房间详情查询（含当前宾客信息）
    # ============================================================
    def get_room_detail(self, room_number: str) -> dict:
        """获取房间详情，包含当前活跃的预订/入住宾客信息。

        Returns:
            {
                "room_number", "floor", "status",
                "room_type": {"name", "base_price", "bed_type", "max_occupancy"},
                "active_guest": {  # 仅当 status=occupied 或有活跃预订时存在
                    "name", "phone", "checkin_date", "checkout_date",
                    "booking_status", "special_requests",
                },
            }
        """
        room = (
            self.db.query(Room)
            .options(joinedload(Room.room_type))
            .filter(Room.room_number == room_number)
            .first()
        )
        if not room:
            raise RoomNotFoundError(f"房间 {room_number} 不存在")

        # 查找当前活跃的预订（booked 或 checked_in）
        active_booking = (
            self.db.query(Booking)
            .options(
                joinedload(Booking.guest),
                joinedload(Booking.room_items).joinedload(BookingRoomItem.room),
            )
            .filter(
                Booking.room_items.any(BookingRoomItem.room.has(Room.room_number == room_number)),
                Booking.status.in_(["booked", "checked_in"]),
            )
            .order_by(Booking.created_at.desc())
            .first()
        )

        result = {
            "room_number": room.room_number,
            "floor": room.floor,
            "status": room.status,
            "room_type": {
                "name": room.room_type.name if room.room_type else "",
                "base_price": room.room_type.base_price if room.room_type else 0,
                "bed_type": room.room_type.bed_type if room.room_type else "",
                "max_occupancy": room.room_type.max_occupancy if room.room_type else 0,
            },
            "active_guest": None,
        }

        if active_booking and active_booking.guest:
            checkin_date = active_booking.checkin_date
            checkout_date = active_booking.checkout_date

            # 如果已入住，尝试获取实际入住时间
            if active_booking.status == "checked_in" and active_booking.checkin_record:
                checkin_date = active_booking.checkin_record.checkin_time or checkin_date

            result["active_guest"] = {
                "name": active_booking.guest.name,
                "phone": active_booking.guest.phone or "",
                "checkin_date": checkin_date.isoformat() if checkin_date else None,
                "checkout_date": checkout_date.isoformat() if checkout_date else None,
                "booking_status": active_booking.status,
                "special_requests": active_booking.special_requests or "",
            }

        return result

    # ============================================================
    # 房间预订历史查询
    # ============================================================
    def get_room_bookings(self, room_number: str) -> list[dict]:
        """获取指定房间的所有预订记录（含已取消、已退房）。

        Returns:
            [{"booking_id", "guest_name", "guest_phone", "booking_date",
              "checkin_date", "checkout_date", "status", "special_requests"}, ...]
        """
        room = self.repo.get_by_number(room_number)
        if not room:
            raise RoomNotFoundError(f"房间 {room_number} 不存在")

        bookings = (
            self.db.query(Booking)
            .options(
                joinedload(Booking.guest),
                joinedload(Booking.room_items).joinedload(BookingRoomItem.room),
            )
            .filter(
                Booking.room_items.any(BookingRoomItem.room.has(Room.room_number == room_number)),
            )
            .order_by(Booking.created_at.desc())
            .all()
        )

        results = []
        for b in bookings:
            results.append({
                "booking_id": str(b.id),
                "guest_name": b.guest.name if b.guest else "",
                "guest_phone": b.guest.phone if b.guest else "",
                "booking_date": b.booking_date.isoformat() if b.booking_date else None,
                "checkin_date": b.checkin_date.isoformat() if b.checkin_date else None,
                "checkout_date": b.checkout_date.isoformat() if b.checkout_date else None,
                "status": b.status,
                "special_requests": b.special_requests or "",
            })

        return results
