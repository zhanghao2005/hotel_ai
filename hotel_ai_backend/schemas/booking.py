from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


# ============================================================
# Guest 信息（含姓名+手机号）
# ============================================================
class GuestInfo(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    phone: str = Field(..., min_length=6, max_length=20, pattern=r"^\d+$")


# ============================================================
# 单人预订（保留向后兼容）
# ============================================================
class BookingCreate(BaseModel):
    guest_name: str = Field(..., min_length=1, max_length=50)
    guest_phone: str = Field(..., min_length=6, max_length=20, pattern=r"^\d+$")
    room_number: str = Field(..., min_length=1, max_length=10)
    checkin_date: str | None = Field(None, description="预计入住日期 yyyy-mm-dd")
    checkout_date: str | None = Field(None, description="预计退房日期 yyyy-mm-dd")
    special_requests: str | None = Field(None, max_length=500)


# ============================================================
# 批量预订
# ============================================================
class BatchBookingCreate(BaseModel):
    guests: list[GuestInfo] = Field(..., min_length=1, max_length=50)
    room_type: str | None = Field(None, description="房型名称，如'大床房'。不指定则自动分配")
    checkin_date: str | None = Field(None, description="预计入住日期 yyyy-mm-dd")
    checkout_date: str | None = Field(None, description="预计退房日期 yyyy-mm-dd")
    special_requests: str | None = Field(None, max_length=500)


# ============================================================
# 单个预订结果（结构化）
# ============================================================
class BookingItemOut(BaseModel):
    guest_name: str
    guest_phone: str
    room_number: str
    room_type: str
    booking_id: str
    status: str = "booked"


# ============================================================
# 批量预订结果
# ============================================================
class BatchBookingOut(BaseModel):
    success: bool
    bookings: list[BookingItemOut] = []
    error: str | None = None


class BookingOut(BaseModel):
    id: UUID
    guest_id: UUID
    booking_date: datetime | None = None
    checkin_date: datetime | None = None
    checkout_date: datetime | None = None
    status: str
    total_amount: float | None = 0.0
    deposit: float | None = 0.0
    special_requests: str | None = None

    model_config = {"from_attributes": True}
