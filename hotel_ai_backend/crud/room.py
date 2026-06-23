from uuid import UUID

from sqlalchemy.orm import Session, joinedload

from models import Room, RoomStatus, RoomType
from crud.base import BaseRepository


class RoomRepository(BaseRepository[Room]):
    def __init__(self, db: Session):
        super().__init__(Room, db)

    def get_all(self):
        return self.db.query(Room).options(joinedload(Room.room_type)).order_by(Room.room_number).all()

    def get_by_number(self, room_number: str) -> Room | None:
        return self.db.query(Room).filter(Room.room_number == room_number).first()

    def get_available(self):
        return self.db.query(Room).filter(Room.status == "available").order_by(Room.room_number).all()

    def get_available_by_type(self, room_type_name: str) -> list[Room]:
        """按房型获取可用房间列表，按房间号排序（确定性分配）。"""
        return (
            self.db.query(Room)
            .join(RoomType)
            .filter(Room.status == "available", RoomType.name.contains(room_type_name))
            .order_by(Room.room_number)
            .all()
        )

    def get_available_by_numbers(self, room_numbers: list[str]) -> list[Room]:
        """批量获取指定房间号的可用房间。"""
        return (
            self.db.query(Room)
            .filter(Room.room_number.in_(room_numbers), Room.status == "available")
            .order_by(Room.room_number)
            .all()
        )

    def find_available_rooms(self, count: int, room_type_name: str | None = None) -> list[Room]:
        """查找指定数量的可用房间，可选按房型过滤。"""
        base_q = self.db.query(Room).filter(Room.status == "available")
        if room_type_name:
            base_q = base_q.join(RoomType).filter(RoomType.name.contains(room_type_name))
        return base_q.order_by(Room.room_number).limit(count).all()

    def optimistic_update_status(
        self, room_id: UUID, expected_version: int, new_status: str,
        changed_by: UUID | None = None, note: str | None = None,
    ) -> bool:
        rows = (
            self.db.query(Room)
            .filter(Room.id == room_id, Room.version == expected_version)
            .update({"status": new_status, "version": Room.version + 1}, synchronize_session=False)
        )
        if rows == 0:
            return False

        status_log = RoomStatus(
            id=None,
            room_id=room_id,
            status=new_status,
            changed_by=changed_by,
            note=note or f"状态变更为: {new_status}",
        )
        self.db.add(status_log)
        self.db.flush()
        return True

    def add_status_log(self, room_id: UUID, status: str, changed_by: UUID | None = None, note: str | None = None) -> RoomStatus:
        log = RoomStatus(id=None, room_id=room_id, status=status, changed_by=changed_by, note=note)
        self.db.add(log)
        self.db.flush()
        return log
