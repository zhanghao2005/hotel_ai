import logging
from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session, joinedload

from crud.checkin import CheckinRepository
from crud.booking import BookingRepository
from crud.room import RoomRepository
from crud.payment import PaymentRepository
from models import Booking, BookingRoomItem, Guest, Room, CheckinRecord
from core.exceptions import (
    BookingNotFoundError,
    CheckinNotFoundError,
    OptimisticLockError,
    BatchOperationError,
)

logger = logging.getLogger(__name__)


class CheckoutService:
    def __init__(self, db: Session):
        self.db = db
        self.checkin_repo = CheckinRepository(db)
        self.booking_repo = BookingRepository(db)
        self.room_repo = RoomRepository(db)
        self.payment_repo = PaymentRepository(db)

    # ============================================================
    # 单人退房 — 返回结构化 dict（支持仅预订未入住的退房）
    # ============================================================
    def checkout(
        self,
        booking_id: UUID | None = None,
        guest_name: str | None = None,
        room_number: str | None = None,
        payment_method: str | None = None,
        amount: float | None = None,
        created_by=None,
    ) -> dict:
        """办理单人退房，返回结构化 dict。

        支持两种模式：
          1. 已入住退房 — 找到活跃入住记录，办理退房
          2. 仅预订退房 — 找到预订记录（未入住），直接取消/退房

        Returns:
            {
                "guest_name", "room_number", "room_type",
                "checkout_id", "status": "checked_out",
            }
        """
        checkin = None
        booking = None
        is_booking_only = False

        # 先尝试找入住记录
        if booking_id:
            checkin = self.checkin_repo.get_by_booking_id(booking_id)
            if checkin and checkin.status != "checked_in":
                checkin = None
        if not checkin and guest_name:
            checkin = self.checkin_repo.find_active_by_guest(guest_name)
        if not checkin and room_number:
            checkin = self.checkin_repo.find_active_by_room(room_number)

        # 如果没找到入住记录，查找仅预订（booked 状态）的记录
        if not checkin:
            booking = self._find_active_booking(guest_name, room_number)
            if not booking:
                raise CheckinNotFoundError(
                    f"未找到 {(guest_name or room_number)} 的有效入住或预订记录"
                )
            is_booking_only = True

        # —— 在 commit 前从活 ORM 提取字段 ——
        if is_booking_only:
            actual_guest_name = booking.guest.name if booking.guest else (guest_name or "")
            actual_room_number = room_number or ""
            room_type_name = ""
            for bi in booking.room_items:
                if bi.room:
                    actual_room_number = bi.room.room_number
                    room_type_name = bi.room.room_type.name if bi.room.room_type else ""
                    break

            # 更新预订状态
            ok = self.booking_repo.optimistic_update_status(booking.id, booking.version, "checked_out")
            if not ok:
                raise OptimisticLockError(f"预订 {booking.id} 乐观锁冲突")

            # 释放房间
            for bi in booking.room_items:
                room = self.room_repo.get_by_id(bi.room_id)
                if room:
                    self.room_repo.optimistic_update_status(
                        room.id, room.version, "available", changed_by=created_by,
                        note="退订（未入住），已释放",
                    )

            result = {
                "guest_name": actual_guest_name,
                "room_number": actual_room_number,
                "room_type": room_type_name,
                "checkout_id": str(booking.id),
                "status": "checked_out",
            }
        else:
            actual_guest_name = checkin.guest.name if checkin.guest else (guest_name or "")
            actual_room_number = room_number or ""
            room_type_name = ""
            for item in checkin.room_items:
                if item.room:
                    actual_room_number = item.room.room_number
                    room_type_name = item.room.room_type.name if item.room.room_type else ""
                    break

            # 乐观锁更新入住记录
            ok = self.checkin_repo.optimistic_update_status(
                checkin.id, checkin.version,
                status="checked_out",
                actual_checkout_time=datetime.utcnow(),
            )
            if not ok:
                raise OptimisticLockError(f"入住记录 {checkin.id} 乐观锁冲突")
            self.db.refresh(checkin)

            if checkin.booking_id:
                self.booking_repo.update_status(checkin.booking_id, "checked_out")

            # 释放房间
            for item in checkin.room_items:
                room = self.room_repo.get_by_id(item.room_id)
                if room:
                    self.room_repo.optimistic_update_status(
                        room.id, room.version, "available", changed_by=created_by,
                        note="退房，已释放",
                    )

            if payment_method and amount:
                self.payment_repo.create(
                    booking_id=checkin.booking_id,
                    checkin_id=checkin.id,
                    guest_id=checkin.guest_id,
                    amount=amount,
                    payment_type="room_charge",
                    payment_method=payment_method,
                    status="completed",
                    created_by=created_by,
                )

            result = {
                "guest_name": actual_guest_name,
                "room_number": actual_room_number,
                "room_type": room_type_name,
                "checkout_id": str(checkin.id),
                "status": "checked_out",
            }

        self.db.commit()
        logger.info("退房成功%s: guest=%s room=%s room_type=%s",
                    " (仅预订)" if is_booking_only else "",
                    result["guest_name"], result["room_number"], result["room_type"])
        return result

    def _find_active_booking(self, guest_name: str | None, room_number: str | None) -> Booking | None:
        """查找活跃预订（booked 或 checked_in 状态）。"""
        filters = [Booking.status.in_(["booked", "checked_in"])]
        if guest_name:
            filters.append(Booking.guest.has(Guest.name == guest_name))
        if room_number:
            filters.append(
                Booking.room_items.any(BookingRoomItem.room.has(Room.room_number == room_number))
            )

        if not filters:
            return None

        return (
            self.db.query(Booking)
            .options(
                joinedload(Booking.guest),
                joinedload(Booking.room_items).joinedload(BookingRoomItem.room),
            )
            .filter(*filters)
            .order_by(Booking.created_at.desc())
            .first()
        )

    # ============================================================
    # 批量退房 — 支持仅预订的房间
    # ============================================================
    def batch_checkout(
        self,
        guest_names: list[str] | None = None,
        room_numbers: list[str] | None = None,
        payment_method: str | None = None,
        created_by=None,
    ) -> list:
        checkins: list[CheckinRecord] = []
        bookings_only: list[Booking] = []

        if room_numbers:
            checkins = self.checkin_repo.find_active_by_rooms(room_numbers)
            found_rooms = {
                item.room.room_number
                for c in checkins
                for item in c.room_items
                if item.room
            }
            missing = set(room_numbers) - found_rooms
            # 对未找到入住记录的房间，尝试查找活跃预订
            if missing:
                for rn in sorted(missing):
                    booking = self._find_active_booking(guest_name=None, room_number=rn)
                    if booking:
                        bookings_only.append(booking)
                    else:
                        raise BatchOperationError(
                            f"房间 {rn} 未找到有效入住或预订记录"
                        )
        elif guest_names:
            checkins = self.checkin_repo.find_active_by_guests(guest_names)
            found_names = {c.guest.name for c in checkins if c.guest}
            missing = set(guest_names) - found_names
            if missing:
                for name in sorted(missing):
                    booking = self._find_active_booking(guest_name=name, room_number=None)
                    if booking:
                        bookings_only.append(booking)
                    else:
                        raise BatchOperationError(
                            f"宾客 {name} 未找到有效入住或预订记录"
                        )
        else:
            raise BatchOperationError("请提供宾客姓名或房间号列表")

        try:
            results: list[dict] = []
            for checkin in checkins:
                result = self._build_checkout_result(
                    checkin=checkin,
                    payment_method=payment_method,
                    created_by=created_by,
                )
                results.append(result)
            for booking in bookings_only:
                result = self._build_booking_only_checkout_result(
                    booking=booking,
                    created_by=created_by,
                )
                results.append(result)

            self.db.commit()
            logger.info("批量退房成功: %d 位宾客 (含 %d 仅预订)", len(results), len(bookings_only))
            return results

        except Exception:
            self.db.rollback()
            raise

    # ============================================================
    # 内部方法
    # ============================================================
    def _build_checkout_result(self, checkin, payment_method=None, created_by=None) -> dict:
        """执行单个退房并在 commit 前构建结构化 dict（不 commit）。"""
        # 提取房间信息（commit 前，ORM 活）
        room_number = ""
        room_type_name = ""
        for item in checkin.room_items:
            if item.room:
                room_number = item.room.room_number
                room_type_name = item.room.room_type.name if item.room.room_type else ""
                break

        guest_name = checkin.guest.name if checkin.guest else ""

        ok = self.checkin_repo.optimistic_update_status(
            checkin.id, checkin.version,
            status="checked_out",
            actual_checkout_time=datetime.utcnow(),
        )
        if not ok:
            raise OptimisticLockError(f"入住记录 {checkin.id} 乐观锁冲突")
        self.db.refresh(checkin)

        if checkin.booking_id:
            self.booking_repo.update_status(checkin.booking_id, "checked_out")

        for item in checkin.room_items:
            room = self.room_repo.get_by_id(item.room_id)
            if room:
                self.room_repo.optimistic_update_status(
                    room.id, room.version, "available", changed_by=created_by,
                    note="批量退房，已释放",
                )

        return {
            "guest_name": guest_name,
            "room_number": room_number,
            "room_type": room_type_name,
            "checkout_id": str(checkin.id),
            "status": "checked_out",
        }

    def _build_booking_only_checkout_result(self, booking, created_by=None) -> dict:
        """对仅预订（未入住）的房间执行退订，在 commit 前构建结构化 dict。"""
        room_number = ""
        room_type_name = ""
        for bi in booking.room_items:
            if bi.room:
                room_number = bi.room.room_number
                room_type_name = bi.room.room_type.name if bi.room.room_type else ""
                break

        guest_name = booking.guest.name if booking.guest else ""

        ok = self.booking_repo.optimistic_update_status(booking.id, booking.version, "checked_out")
        if not ok:
            raise OptimisticLockError(f"预订 {booking.id} 乐观锁冲突")

        for bi in booking.room_items:
            room = self.room_repo.get_by_id(bi.room_id)
            if room:
                self.room_repo.optimistic_update_status(
                    room.id, room.version, "available", changed_by=created_by,
                    note="批量退订（未入住），已释放",
                )

        return {
            "guest_name": guest_name,
            "room_number": room_number,
            "room_type": room_type_name,
            "checkout_id": str(booking.id),
            "status": "checked_out",
        }

    # 保留旧方法以兼容
    def _do_checkout(
        self, checkin, payment_method=None, amount=None, created_by=None,
    ) -> CheckinRecord:
        result = self._build_checkout_result(checkin, payment_method, created_by)
        self.db.commit()
        return self.checkin_repo.get_by_id(UUID(result["checkout_id"]))

    def _do_checkout_core(self, checkin, payment_method=None, created_by=None) -> dict:
        """别名，兼容旧代码。"""
        return self._build_checkout_result(checkin, payment_method, created_by)
