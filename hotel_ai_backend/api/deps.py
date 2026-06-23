from fastapi import Depends, Header
from sqlalchemy.orm import Session
from typing import Optional

from db.session import get_db
from services.room_service import RoomService
from services.guest_service import GuestService
from services.booking_service import BookingService
from services.checkin_service import CheckinService
from services.checkout_service import CheckoutService
from services.staff_service import StaffService


# 给不需要 DI 覆盖的场景用的别名
def get_db_for_auth(db: Session = Depends(get_db)):
    return db


def get_room_service(db: Session = Depends(get_db)) -> RoomService:
    return RoomService(db)


def get_guest_service(db: Session = Depends(get_db)) -> GuestService:
    return GuestService(db)


def get_booking_service(db: Session = Depends(get_db)) -> BookingService:
    return BookingService(db)


def get_checkin_service(db: Session = Depends(get_db)) -> CheckinService:
    return CheckinService(db)


def get_checkout_service(db: Session = Depends(get_db)) -> CheckoutService:
    return CheckoutService(db)


def get_current_staff(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
) -> dict:
    """认证依赖注入：从 Authorization header 提取 staff 信息。"""
    token = ""
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]
    svc = StaffService(db)
    staff = svc.get_current_staff(token)
    if not staff:
        from fastapi import HTTPException
        raise HTTPException(status_code=401, detail="未登录或会话已过期")
    return staff
