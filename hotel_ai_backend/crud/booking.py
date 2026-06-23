from uuid import UUID

from sqlalchemy.orm import Session, joinedload

from models import Booking, BookingRoomItem, Guest, Room
from crud.base import BaseRepository


class BookingRepository(BaseRepository[Booking]):
    def __init__(self, db: Session):
        super().__init__(Booking, db)

    def get_by_id_with_items(self, booking_id: UUID) -> Booking | None:
        return (
            self.db.query(Booking)
            .options(joinedload(Booking.room_items).joinedload(BookingRoomItem.room))
            .filter(Booking.id == booking_id)
            .first()
        )

    def find_by_guest_name(self, guest_name: str) -> Booking | None:
        return (
            self.db.query(Booking)
            .join(Guest)
            .filter(Guest.name == guest_name, Booking.status == "booked")
            .order_by(Booking.created_at.desc())
            .first()
        )

    def find_by_guest_and_room(self, guest_name: str, room_number: str) -> Booking | None:
        return (
            self.db.query(Booking)
            .join(Guest)
            .filter(Guest.name == guest_name, Booking.status == "booked")
            .filter(Booking.room_items.any(BookingRoomItem.room.has(Room.room_number == room_number)))
            .first()
        )

    def find_by_phone_and_room(self, guest_phone: str, room_number: str) -> Booking | None:
        return (
            self.db.query(Booking)
            .join(Guest)
            .filter(Guest.phone == guest_phone, Booking.status == "booked")
            .filter(Booking.room_items.any(BookingRoomItem.room.has(Room.room_number == room_number)))
            .first()
        )

    def find_by_names(self, guest_names: list[str]) -> list[Booking]:
        """批量按姓名查找已预订订单（状态=booked）。"""
        if not guest_names:
            return []
        return (
            self.db.query(Booking)
            .join(Guest)
            .filter(Guest.name.in_(guest_names), Booking.status == "booked")
            .options(joinedload(Booking.room_items).joinedload(BookingRoomItem.room))
            .all()
        )

    def find_by_phones(self, guest_phones: list[str]) -> list[Booking]:
        """批量按手机号查找已预订订单。"""
        if not guest_phones:
            return []
        return (
            self.db.query(Booking)
            .join(Guest)
            .filter(Guest.phone.in_(guest_phones), Booking.status == "booked")
            .options(joinedload(Booking.room_items).joinedload(BookingRoomItem.room))
            .all()
        )

    def optimistic_update_status(self, booking_id: UUID, expected_version: int, new_status: str) -> bool:
        rows = (
            self.db.query(Booking)
            .filter(Booking.id == booking_id, Booking.version == expected_version)
            .update({"status": new_status, "version": Booking.version + 1}, synchronize_session=False)
        )
        return rows > 0

    def update_status(self, booking_id: UUID, new_status: str) -> None:
        self.db.query(Booking).filter(Booking.id == booking_id).update(
            {"status": new_status}, synchronize_session=False
        )

    def add_room_item(self, booking_id: UUID, room_id: UUID, price_per_night: float = 0.0) -> BookingRoomItem:
        item = BookingRoomItem(id=None, booking_id=booking_id, room_id=room_id, price_per_night=price_per_night)
        self.db.add(item)
        self.db.flush()
        return item

    def get_all_with_details(self):
        return (
            self.db.query(Booking)
            .options(
                joinedload(Booking.guest),
                joinedload(Booking.room_items).joinedload(BookingRoomItem.room),
            )
            .order_by(Booking.created_at.desc())
            .all()
        )
