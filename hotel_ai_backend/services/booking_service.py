import logging
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from crud.booking import BookingRepository
from crud.room import RoomRepository
from services.guest_service import GuestService
from core.exceptions import (
    RoomNotFoundError,
    RoomNotAvailableError,
    OptimisticLockError,
    BatchOperationError,
)
from core.lock import multi_room_lock

logger = logging.getLogger(__name__)


class BookingService:
    def __init__(self, db: Session):
        self.db = db
        self.booking_repo = BookingRepository(db)
        self.room_repo = RoomRepository(db)
        self.guest_service = GuestService(db)

    # ============================================================
    # 单人预订 — 返回结构化 dict
    # ============================================================
    def create_booking(
        self,
        guest_name: str,
        guest_phone: str,
        room_number: str,
        checkin_date: str | None = None,
        checkout_date: str | None = None,
        special_requests: str | None = None,
        created_by=None,
    ) -> dict:
        """创建单个预订，返回结构化 dict。

        Returns:
            {
                "guest_name": "师子茹",
                "guest_phone": "138xxxx",
                "room_number": "301",
                "room_type": "行政大床房",
                "booking_id": "uuid",
                "status": "booked",
            }

        关键设计：所有字段在 commit 之前从活 ORM 对象提取，保证 100% 准确。
        """
        room = self.room_repo.get_by_number(room_number)
        if not room:
            raise RoomNotFoundError(f"房间 {room_number} 不存在")
        if room.status != "available":
            raise RoomNotAvailableError(f"房间 {room_number} 当前不可用 (状态: {room.status})")

        guest = self.guest_service.find_or_create(guest_name, guest_phone)

        # —— 在 commit 之前提取所有字段（ORM 对象均在 session 中存活）——
        room_type_name = room.room_type.name if room.room_type else ""

        # 乐观锁更新房间
        ok = self.room_repo.optimistic_update_status(
            room.id, room.version, "occupied", changed_by=created_by,
            note=f"预订人: {guest.name}",
        )
        if not ok:
            raise OptimisticLockError(f"房间 {room.room_number} 乐观锁冲突")

        ci_date = datetime.strptime(checkin_date, "%Y-%m-%d") if checkin_date else datetime.utcnow()
        co_date = (
            datetime.strptime(checkout_date, "%Y-%m-%d")
            if checkout_date
            else ci_date + timedelta(days=1)
        )

        from models import Booking
        booking = Booking(
            id=None,
            guest_id=guest.id,
            checkin_date=ci_date,
            checkout_date=co_date,
            status="booked",
            special_requests=special_requests,
            created_by=created_by,
        )
        self.db.add(booking)
        self.db.flush()

        self.booking_repo.add_room_item(
            booking.id, room.id,
            price_per_night=room.room_type.base_price if room.room_type else 0.0,
        )

        # —— 构建结果 dict（commit 之前，数据 100% 准确）——
        result = {
            "guest_name": guest.name,
            "guest_phone": guest.phone or "",
            "room_number": room.room_number,
            "room_type": room_type_name,
            "booking_id": str(booking.id),
            "status": "booked",
        }

        self.db.commit()
        logger.info("预订成功: booking=%s guest=%s room=%s room_type=%s",
                    booking.id, guest.name, room.room_number, room_type_name)
        return result

    # ============================================================
    # 批量预订 — 企业级事务一致性
    # ============================================================
    def create_batch_booking(
        self,
        guests: list[dict],
        room_type: str | None = None,
        room_numbers: list[str] | None = None,
        checkin_date: str | None = None,
        checkout_date: str | None = None,
        special_requests: str | None = None,
        created_by=None,
    ) -> list:
        if not guests:
            raise BatchOperationError("宾客列表不能为空")

        count = len(guests)

        # 若指定了房间号则使用指定房间，否则自动分配
        if room_numbers:
            if len(room_numbers) != count:
                raise BatchOperationError(
                    f"宾客人数({count})与指定房间数({len(room_numbers)})不一致"
                )
            # 校验所有房间存在且可用
            available = self.room_repo.get_available_by_numbers(room_numbers)
            if len(available) < count:
                missing = set(room_numbers) - {r.room_number for r in available}
                raise BatchOperationError(
                    f"以下房间不存在或不可用：{', '.join(sorted(missing))}"
                )
            # 按指定顺序排列
            room_map = {r.room_number: r for r in available}
            available = [room_map[rn] for rn in room_numbers]
        else:
            available = self.room_repo.find_available_rooms(count, room_type)
            if len(available) < count:
                raise BatchOperationError(
                    f"可用房间不足：需要 {count} 间，当前可用 {len(available)} 间"
                    + (f"（房型: {room_type}）" if room_type else "")
                )
            room_numbers = [r.room_number for r in available[:count]]

        with multi_room_lock(room_numbers) as (acquired, failed):
            if not acquired:
                raise BatchOperationError(
                    f"以下房间锁定失败（可能正在被操作）：{', '.join(failed)}"
                )

            try:
                guest_objs = self.guest_service.find_or_create_batch(guests)
                results: list[dict] = []

                for i, guest in enumerate(guest_objs):
                    room = available[i]
                    # —— 在 commit 前从活 ORM 对象提取数据 ——
                    room_type_name = room.room_type.name if room.room_type else ""

                    ok = self.room_repo.optimistic_update_status(
                        room.id, room.version, "occupied",
                        changed_by=created_by,
                        note=f"批量预订人: {guest.name}",
                    )
                    if not ok:
                        raise OptimisticLockError(f"房间 {room.room_number} 乐观锁冲突")

                    ci_date = datetime.strptime(checkin_date, "%Y-%m-%d") if checkin_date else datetime.utcnow()
                    co_date = (
                        datetime.strptime(checkout_date, "%Y-%m-%d")
                        if checkout_date
                        else ci_date + timedelta(days=1)
                    )

                    from models import Booking
                    booking = Booking(
                        id=None,
                        guest_id=guest.id,
                        checkin_date=ci_date,
                        checkout_date=co_date,
                        status="booked",
                        special_requests=special_requests,
                        created_by=created_by,
                    )
                    self.db.add(booking)
                    self.db.flush()

                    self.booking_repo.add_room_item(
                        booking.id, room.id,
                        price_per_night=room.room_type.base_price if room.room_type else 0.0,
                    )

                    results.append({
                        "guest_name": guest.name,
                        "guest_phone": guest.phone or "",
                        "room_number": room.room_number,
                        "room_type": room_type_name,
                        "booking_id": str(booking.id),
                        "status": "booked",
                    })

                self.db.commit()
                logger.info("批量预订成功: %d 间房间 guests=%s", count,
                           ", ".join(r["guest_name"] for r in results))
                return results

            except Exception:
                self.db.rollback()
                raise

    def get_available_rooms(self):
        return self.room_repo.get_available()

    def get_all_bookings(self):
        return self.booking_repo.get_all_with_details()
