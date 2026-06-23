import logging
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy.orm import Session

from crud.checkin import CheckinRepository
from crud.booking import BookingRepository
from crud.room import RoomRepository
from services.guest_service import GuestService
from models import Booking, BookingRoomItem, CheckinRecord
from core.exceptions import (
    BookingNotFoundError,
    OptimisticLockError,
    BatchOperationError,
    RoomNotFoundError,
    RoomNotAvailableError,
)

logger = logging.getLogger(__name__)


class CheckinService:
    def __init__(self, db: Session):
        self.db = db
        self.checkin_repo = CheckinRepository(db)
        self.booking_repo = BookingRepository(db)
        self.room_repo = RoomRepository(db)
        self.guest_service = GuestService(db)

    # ============================================================
    # 单人入住 — 返回结构化 dict（支持无预订 Walk-in）
    # ============================================================
    def checkin(
        self,
        booking_id: UUID | None = None,
        guest_name: str | None = None,
        guest_phone: str | None = None,
        room_number: str | None = None,
        id_document_type: str = "id_card",
        id_document_number: str | None = None,
        guest_count: int = 1,
        created_by=None,
    ) -> dict:
        """办理单人入住，返回结构化 dict。

        支持两种模式：
          1. 有预订入住 — 找到已有预订，办理入住
          2. 无预订 Walk-in — 现场创建预订 + 直接入住

        Returns:
            {
                "guest_name", "room_number", "room_type",
                "checkin_id", "status": "checked_in",
            }
        """
        booking = None
        is_walk_in = False

        if booking_id:
            booking = self.booking_repo.get_by_id_with_items(booking_id)
        if not booking and guest_name and room_number:
            booking = self.booking_repo.find_by_guest_and_room(guest_name, room_number)
        if not booking and guest_name:
            booking = self.booking_repo.find_by_guest_name(guest_name)
        if not booking and guest_phone and room_number:
            booking = self.booking_repo.find_by_phone_and_room(guest_phone, room_number)

        if not booking:
            if not guest_name or not room_number:
                raise BookingNotFoundError("未找到有效预订记录，且信息不足无法办理 Walk-in 入住（需要姓名和房间号）")
            is_walk_in = True
            booking = self._create_walk_in_booking(
                guest_name=guest_name,
                guest_phone=guest_phone or "",
                room_number=room_number,
                created_by=created_by,
            )

        # —— 在 commit 前从活 ORM 提取字段 ——
        actual_guest_name = booking.guest.name if booking.guest else (guest_name or "")

        actual_room_number = room_number or ""
        room_type_name = ""
        for bi in booking.room_items:
            if bi.room:
                actual_room_number = bi.room.room_number
                room_type_name = bi.room.room_type.name if bi.room.room_type else ""
                break

        # 乐观锁更新预订状态
        ok = self.booking_repo.optimistic_update_status(booking.id, booking.version, "checked_in")
        if not ok:
            raise OptimisticLockError(f"预订 {booking.id} 乐观锁冲突")
        self.db.refresh(booking)

        checkin = CheckinRecord(
            id=None,
            booking_id=booking.id,
            guest_id=booking.guest_id,
            expected_checkout_time=booking.checkout_date or datetime.utcnow() + timedelta(days=1),
            id_document_type=id_document_type,
            id_document_number=id_document_number,
            guest_count=guest_count,
            created_by=created_by,
        )
        self.db.add(checkin)
        self.db.flush()

        for bi in booking.room_items:
            self.checkin_repo.add_room_item(
                checkin.id, bi.room_id,
                room_type_name=bi.room.room_type.name if bi.room.room_type else None,
                price_per_night=bi.price_per_night,
            )
            room = self.room_repo.get_by_id(bi.room_id)
            if room and room.status != "occupied":
                self.room_repo.optimistic_update_status(
                    room.id, room.version, "occupied", changed_by=created_by,
                    note=f"入住: {actual_guest_name}",
                )

        result = {
            "guest_name": actual_guest_name,
            "room_number": actual_room_number,
            "room_type": room_type_name,
            "checkin_id": str(checkin.id),
            "status": "checked_in",
        }

        self.db.commit()
        logger.info("入住成功%s: checkin=%s guest=%s room=%s room_type=%s",
                    " (Walk-in)" if is_walk_in else "",
                    checkin.id, actual_guest_name, actual_room_number, room_type_name)
        return result

    # ============================================================
    # Walk-in 预订（现场创建，不单独 commit）
    # ============================================================
    def _create_walk_in_booking(
        self,
        guest_name: str,
        guest_phone: str,
        room_number: str,
        created_by=None,
    ) -> Booking:
        """为 Walk-in 宾客现场创建预订记录（不 commit，由调用方统一 commit）。"""
        room = self.room_repo.get_by_number(room_number)
        if not room:
            raise RoomNotFoundError(f"房间 {room_number} 不存在")
        if room.status != "available":
            raise RoomNotAvailableError(f"房间 {room_number} 当前不可用 (状态: {room.status})")

        guest = self.guest_service.find_or_create(guest_name, guest_phone)

        room_type_name = room.room_type.name if room.room_type else ""

        ok = self.room_repo.optimistic_update_status(
            room.id, room.version, "occupied", changed_by=created_by,
            note=f"Walk-in 入住: {guest.name}",
        )
        if not ok:
            raise OptimisticLockError(f"房间 {room.room_number} 乐观锁冲突")

        now = datetime.utcnow()
        booking = Booking(
            id=None,
            guest_id=guest.id,
            checkin_date=now,
            checkout_date=now + timedelta(days=1),
            status="booked",
            special_requests="Walk-in 入住",
            created_by=created_by,
        )
        self.db.add(booking)
        self.db.flush()

        self.booking_repo.add_room_item(
            booking.id, room.id,
            price_per_night=room.room_type.base_price if room.room_type else 0.0,
        )

        logger.info("Walk-in 预订已创建: booking=%s guest=%s room=%s room_type=%s",
                    booking.id, guest.name, room.room_number, room_type_name)
        return booking

    # ============================================================
    # 批量入住 — 支持 Walk-in
    # ============================================================
    def batch_checkin(
        self,
        guests: list[dict],
        room_numbers: list[str] | None = None,
        id_document_type: str = "id_card",
        created_by=None,
    ) -> list:
        if not guests:
            raise BatchOperationError("宾客列表不能为空")

        if room_numbers and len(room_numbers) != len(guests):
            raise BatchOperationError(
                f"宾客人数({len(guests)})与指定房间数({len(room_numbers)})不一致"
            )

        bookings: list = []
        if room_numbers:
            for guest_info, rn in zip(guests, room_numbers):
                booking = self.booking_repo.find_by_guest_and_room(guest_info["name"], rn)
                if not booking:
                    booking = self.booking_repo.find_by_phone_and_room(
                        guest_info.get("phone", ""), rn
                    )
                if not booking:
                    # Walk-in: 现场创建预订
                    booking = self._create_walk_in_booking(
                        guest_name=guest_info["name"],
                        guest_phone=guest_info.get("phone", ""),
                        room_number=rn,
                        created_by=created_by,
                    )
                bookings.append(booking)
        else:
            names = [g["name"] for g in guests]
            found = self.booking_repo.find_by_names(names)
            name_map = {b.guest.name: b for b in found}
            for guest_info in guests:
                booking = name_map.get(guest_info["name"])
                if not booking:
                    phone_bookings = self.booking_repo.find_by_phones([guest_info.get("phone", "")])
                    if phone_bookings:
                        booking = phone_bookings[0]
                if not booking:
                    raise BatchOperationError(
                        f"未找到 {guest_info['name']} 的有效预订记录，批量 Walk-in 请指定房间号"
                    )
                bookings.append(booking)

        try:
            results: list[dict] = []
            for booking in bookings:
                result = self._build_checkin_result(booking=booking, id_document_type=id_document_type,
                                                    created_by=created_by)
                results.append(result)

            self.db.commit()
            logger.info("批量入住成功: %d 位宾客", len(results))
            return results

        except Exception:
            self.db.rollback()
            raise

    # ============================================================
    # 内部方法
    # ============================================================
    def _build_checkin_result(self, booking, id_document_type="id_card", created_by=None) -> dict:
        """执行单个入住并在 commit 前构建结构化 dict（不 commit）。"""
        # 提取房间信息（commit 前，ORM 活）
        room_number = ""
        room_type_name = ""
        for bi in booking.room_items:
            if bi.room:
                room_number = bi.room.room_number
                room_type_name = bi.room.room_type.name if bi.room.room_type else ""
                break

        guest_name = booking.guest.name if booking.guest else ""

        ok = self.booking_repo.optimistic_update_status(booking.id, booking.version, "checked_in")
        if not ok:
            raise OptimisticLockError(f"预订 {booking.id} 乐观锁冲突")
        self.db.refresh(booking)

        checkin = CheckinRecord(
            id=None,
            booking_id=booking.id,
            guest_id=booking.guest_id,
            expected_checkout_time=booking.checkout_date or datetime.utcnow() + timedelta(days=1),
            id_document_type=id_document_type,
            created_by=created_by,
        )
        self.db.add(checkin)
        self.db.flush()

        for bi in booking.room_items:
            self.checkin_repo.add_room_item(
                checkin.id, bi.room_id,
                room_type_name=bi.room.room_type.name if bi.room.room_type else None,
                price_per_night=bi.price_per_night,
            )
            if bi.room and bi.room.status != "occupied":
                self.room_repo.optimistic_update_status(
                    bi.room.id, bi.room.version, "occupied", changed_by=created_by,
                    note=f"批量入住: {guest_name}",
                )

        return {
            "guest_name": guest_name,
            "room_number": room_number,
            "room_type": room_type_name,
            "checkin_id": str(checkin.id),
            "status": "checked_in",
        }

    # 保留旧 _do_checkin 以兼容可能的直接调用
    def _do_checkin(
        self, booking, id_document_type="id_card",
        id_document_number=None, guest_count=1, created_by=None,
    ) -> CheckinRecord:
        result = self._build_checkin_result(booking, id_document_type, created_by)
        self.db.commit()
        return self.checkin_repo.get_by_id(UUID(result["checkin_id"]))

    def _do_checkin_core(self, booking, id_document_type="id_card", created_by=None) -> dict:
        """别名，兼容旧代码。"""
        return self._build_checkin_result(booking, id_document_type, created_by)
