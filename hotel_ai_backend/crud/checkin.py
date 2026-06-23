from uuid import UUID

from sqlalchemy.orm import Session, joinedload

from models import CheckinRecord, CheckinRoomItem, Guest, Room
from crud.base import BaseRepository


class CheckinRepository(BaseRepository[CheckinRecord]):
    def __init__(self, db: Session):
        super().__init__(CheckinRecord, db)

    def get_by_booking_id(self, booking_id: UUID) -> CheckinRecord | None:
        return self.db.query(CheckinRecord).filter(CheckinRecord.booking_id == booking_id).first()

    def find_active_by_guest(self, guest_name: str) -> CheckinRecord | None:
        return (
            self.db.query(CheckinRecord)
            .join(Guest)
            .filter(Guest.name == guest_name, CheckinRecord.status == "checked_in")
            .first()
        )

    def find_active_by_room(self, room_number: str) -> CheckinRecord | None:
        return (
            self.db.query(CheckinRecord)
            .filter(CheckinRecord.status == "checked_in")
            .filter(
                CheckinRecord.room_items.any(
                    CheckinRoomItem.room.has(Room.room_number == room_number)
                )
            )
            .first()
        )

    def find_active_by_rooms(self, room_numbers: list[str]) -> list[CheckinRecord]:
        """批量按房间号查找活跃入住记录。"""
        if not room_numbers:
            return []
        return (
            self.db.query(CheckinRecord)
            .filter(CheckinRecord.status == "checked_in")
            .filter(
                CheckinRecord.room_items.any(
                    CheckinRoomItem.room.has(Room.room_number.in_(room_numbers))
                )
            )
            .options(
                joinedload(CheckinRecord.room_items).joinedload(CheckinRoomItem.room),
                joinedload(CheckinRecord.guest),
            )
            .all()
        )

    def find_active_by_guests(self, guest_names: list[str]) -> list[CheckinRecord]:
        """批量按宾客姓名查找活跃入住记录。"""
        if not guest_names:
            return []
        return (
            self.db.query(CheckinRecord)
            .join(Guest)
            .filter(Guest.name.in_(guest_names), CheckinRecord.status == "checked_in")
            .options(
                joinedload(CheckinRecord.room_items).joinedload(CheckinRoomItem.room),
                joinedload(CheckinRecord.guest),
            )
            .all()
        )

    def get_with_items(self, checkin_id: UUID) -> CheckinRecord | None:
        return (
            self.db.query(CheckinRecord)
            .options(joinedload(CheckinRecord.room_items).joinedload(CheckinRoomItem.room))
            .filter(CheckinRecord.id == checkin_id)
            .first()
        )

    def get_with_items_batch(self, checkin_ids: list[UUID]) -> list[CheckinRecord]:
        if not checkin_ids:
            return []
        return (
            self.db.query(CheckinRecord)
            .options(joinedload(CheckinRecord.room_items).joinedload(CheckinRoomItem.room))
            .filter(CheckinRecord.id.in_(checkin_ids))
            .all()
        )

    def optimistic_update_status(self, checkin_id: UUID, expected_version: int, **fields) -> bool:
        updates = {"version": CheckinRecord.version + 1, **fields}
        rows = (
            self.db.query(CheckinRecord)
            .filter(CheckinRecord.id == checkin_id, CheckinRecord.version == expected_version)
            .update(updates, synchronize_session=False)
        )
        return rows > 0

    def add_room_item(self, checkin_id: UUID, room_id: UUID, room_type_name: str | None = None, price_per_night: float = 0.0) -> CheckinRoomItem:
        item = CheckinRoomItem(
            id=None, checkin_id=checkin_id, room_id=room_id,
            room_type=room_type_name, price_per_night=price_per_night,
        )
        self.db.add(item)
        self.db.flush()
        return item
