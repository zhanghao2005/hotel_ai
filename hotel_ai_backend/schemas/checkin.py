from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from schemas.booking import GuestInfo, BookingItemOut


# ============================================================
# 单人入住/退房（保留向后兼容）
# ============================================================
class CheckinRequest(BaseModel):
    booking_id: UUID | None = None
    guest_name: str | None = Field(None, min_length=1, max_length=50)
    guest_phone: str | None = Field(None, min_length=6, max_length=20)
    room_number: str | None = Field(None, min_length=1, max_length=10)
    id_document_type: str | None = "id_card"
    id_document_number: str | None = None
    guest_count: int | None = 1


class CheckoutRequest(BaseModel):
    booking_id: UUID | None = None
    guest_name: str | None = Field(None, min_length=1, max_length=50)
    room_number: str | None = Field(None, min_length=1, max_length=10)
    payment_method: str | None = Field(None, description="结算方式: cash / wechat / alipay / bank_card")
    amount: float | None = Field(None, description="实收金额")


# ============================================================
# 批量入住
# ============================================================
class BatchCheckinRequest(BaseModel):
    guests: list[GuestInfo] = Field(..., min_length=1, max_length=50)
    room_numbers: list[str] | None = Field(None, description="可选：指定房间号列表，与guests一一对应")
    id_document_type: str = "id_card"


# ============================================================
# 批量退房
# ============================================================
class BatchCheckoutRequest(BaseModel):
    guest_names: list[str] | None = Field(None, description="宾客姓名列表")
    room_numbers: list[str] | None = Field(None, description="房间号列表")
    payment_method: str | None = None


# ============================================================
# 单个入住/退房结果
# ============================================================
class CheckinItemOut(BaseModel):
    guest_name: str
    room_number: str
    room_type: str
    checkin_id: str
    status: str = "checked_in"


class CheckoutItemOut(BaseModel):
    guest_name: str
    room_number: str
    room_type: str
    checkout_id: str
    status: str = "checked_out"


# ============================================================
# 批量入住/退房结果
# ============================================================
class BatchCheckinOut(BaseModel):
    success: bool
    checkins: list[CheckinItemOut] = []
    error: str | None = None


class BatchCheckoutOut(BaseModel):
    success: bool
    checkouts: list[CheckoutItemOut] = []
    error: str | None = None


class CheckinRecordOut(BaseModel):
    id: UUID
    booking_id: UUID | None = None
    guest_id: UUID
    checkin_time: datetime | None = None
    expected_checkout_time: datetime | None = None
    actual_checkout_time: datetime | None = None
    status: str
    guest_count: int | None = 1

    model_config = {"from_attributes": True}


class PaymentCreate(BaseModel):
    booking_id: UUID | None = None
    checkin_id: UUID | None = None
    guest_id: UUID | None = None
    amount: float = Field(..., gt=0)
    payment_type: str = Field(..., pattern=r"^(deposit|room_charge|other)$")
    payment_method: str = Field(..., pattern=r"^(cash|wechat|alipay|bank_card)$")
    transaction_id: str | None = None


class PaymentOut(BaseModel):
    id: UUID
    booking_id: UUID | None = None
    guest_id: UUID
    amount: float
    payment_type: str
    payment_method: str
    status: str
    transaction_id: str | None = None
    paid_at: datetime | None = None

    model_config = {"from_attributes": True}
