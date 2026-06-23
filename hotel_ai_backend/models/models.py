import uuid
from datetime import datetime

from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Text,
    JSON,
    text,
)
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID

from db.session import Base


def _uuid():
    return uuid.uuid4()


def _now():
    return datetime.utcnow()


# ============================================================
# 1. 宾客表
# ============================================================
class Guest(Base):
    __tablename__ = "guests"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    name = Column(String(50), nullable=False, comment="姓名")
    phone = Column(String(20), unique=True, nullable=True, index=True, comment="手机号")
    email = Column(String(100), unique=True, comment="邮箱")
    id_number = Column(String(18), unique=True, comment="身份证号")
    gender = Column(String(10), comment="性别")
    created_at = Column(DateTime, default=_now, comment="创建时间")
    updated_at = Column(DateTime, default=_now, onupdate=_now, comment="更新时间")

    bookings = relationship("Booking", back_populates="guest")
    checkin_records = relationship("CheckinRecord", back_populates="guest")
    payments = relationship("Payment", back_populates="guest")


# ============================================================
# 2. 员工表
# ============================================================
class Staff(Base):
    __tablename__ = "staffs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    username = Column(String(50), unique=True, nullable=False, comment="登录名")
    password_hash = Column(String(255), nullable=False, comment="密码哈希")
    full_name = Column(String(50), nullable=False, comment="真实姓名")
    phone = Column(String(20), unique=True, comment="手机号（用于验证码登录）")
    role = Column(
        String(20),
        nullable=False,
        default="front_desk",
        comment="角色: admin / front_desk / housekeeping / manager",
    )
    is_active = Column(Boolean, default=True, comment="是否在职")
    created_at = Column(DateTime, default=_now, comment="创建时间")
    updated_at = Column(DateTime, default=_now, onupdate=_now, comment="更新时间")

    sessions = relationship("StaffSession", back_populates="staff")


# ============================================================
# 3. 房型表
# ============================================================
class RoomType(Base):
    __tablename__ = "room_types"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    name = Column(String(50), unique=True, nullable=False, comment="房型名称")
    description = Column(Text, comment="描述")
    base_price = Column(Float, nullable=False, comment="基础房价/晚")
    max_occupancy = Column(Integer, default=2, comment="最大入住人数")
    bed_type = Column(String(30), comment="床型: king / queen / twin / single")
    amenities = Column(JSON, comment="设施列表(JSON)")
    created_at = Column(DateTime, default=_now, comment="创建时间")
    updated_at = Column(DateTime, default=_now, onupdate=_now, comment="更新时间")

    rooms = relationship("Room", back_populates="room_type")


# ============================================================
# 4. 房间表
# ============================================================
class Room(Base):
    __tablename__ = "rooms"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    room_number = Column(String(10), unique=True, nullable=False, index=True, comment="房间号")
    room_type_id = Column(UUID(as_uuid=True), ForeignKey("room_types.id"), nullable=False, comment="房型ID")
    floor = Column(Integer, comment="楼层")
    status = Column(
        String(20),
        nullable=False,
        default="available",
        comment="available / occupied / maintenance / cleaning",
    )
    version = Column(Integer, default=0, comment="乐观锁版本号")
    created_at = Column(DateTime, default=_now, comment="创建时间")
    updated_at = Column(DateTime, default=_now, onupdate=_now, comment="更新时间")

    room_type = relationship("RoomType", back_populates="rooms")
    status_logs = relationship("RoomStatus", back_populates="room")
    booking_items = relationship("BookingRoomItem", back_populates="room")

    __table_args__ = (
        Index("ix_rooms_status", "status"),
        Index("ix_rooms_floor", "floor"),
    )


# ============================================================
# 5. 房态记录表（仅追加，不修改）
# ============================================================
class RoomStatus(Base):
    __tablename__ = "room_status"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    room_id = Column(UUID(as_uuid=True), ForeignKey("rooms.id"), nullable=False, index=True, comment="房间ID")
    status = Column(String(20), nullable=False, comment="状态值")
    changed_by = Column(UUID(as_uuid=True), ForeignKey("staffs.id"), comment="操作员工ID")
    note = Column(String(200), comment="备注")
    created_at = Column(DateTime, default=_now, comment="记录时间（不可修改）")

    room = relationship("Room", back_populates="status_logs")
    staff = relationship("Staff")

    __table_args__ = (
        Index("ix_room_status_created", "created_at"),
    )


# ============================================================
# 6. 预订表
# ============================================================
class Booking(Base):
    __tablename__ = "bookings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    guest_id = Column(UUID(as_uuid=True), ForeignKey("guests.id"), nullable=False, index=True, comment="宾客ID")
    booking_date = Column(DateTime, default=_now, comment="预订时间")
    checkin_date = Column(DateTime, nullable=False, comment="预计入住时间")
    checkout_date = Column(DateTime, nullable=False, comment="预计退房时间")
    status = Column(
        String(20),
        nullable=False,
        default="booked",
        comment="booked / checked_in / checked_out / cancelled",
    )
    total_amount = Column(Float, default=0.0, comment="总金额")
    deposit = Column(Float, default=0.0, comment="押金/预付款")
    special_requests = Column(Text, comment="特殊要求")
    created_by = Column(UUID(as_uuid=True), ForeignKey("staffs.id"), comment="操作员工ID")
    version = Column(Integer, default=0, comment="乐观锁版本号")
    created_at = Column(DateTime, default=_now, comment="创建时间")
    updated_at = Column(DateTime, default=_now, onupdate=_now, comment="更新时间")

    guest = relationship("Guest", back_populates="bookings")
    room_items = relationship("BookingRoomItem", back_populates="booking")
    checkin_record = relationship("CheckinRecord", back_populates="booking", uselist=False)
    payments = relationship("Payment", back_populates="booking")
    staff = relationship("Staff")

    __table_args__ = (
        Index("ix_bookings_status", "status"),
        Index("ix_bookings_dates", "checkin_date", "checkout_date"),
    )


# ============================================================
# 7. 预订房间明细表
# ============================================================
class BookingRoomItem(Base):
    __tablename__ = "booking_room_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    booking_id = Column(UUID(as_uuid=True), ForeignKey("bookings.id"), nullable=False, index=True, comment="预订ID")
    room_id = Column(UUID(as_uuid=True), ForeignKey("rooms.id"), nullable=False, comment="房间ID")
    price_per_night = Column(Float, default=0.0, comment="每晚价格")

    booking = relationship("Booking", back_populates="room_items")
    room = relationship("Room", back_populates="booking_items")


# ============================================================
# 8. 入住记录表
# ============================================================
class CheckinRecord(Base):
    __tablename__ = "checkin_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    booking_id = Column(UUID(as_uuid=True), ForeignKey("bookings.id"), unique=True, comment="关联预订ID")
    guest_id = Column(UUID(as_uuid=True), ForeignKey("guests.id"), nullable=False, index=True, comment="宾客ID")
    checkin_time = Column(DateTime, default=_now, comment="实际入住时间")
    expected_checkout_time = Column(DateTime, nullable=False, comment="预计退房时间")
    actual_checkout_time = Column(DateTime, comment="实际退房时间")
    status = Column(
        String(20),
        nullable=False,
        default="checked_in",
        comment="checked_in / checked_out",
    )
    id_document_type = Column(String(20), default="id_card", comment="证件类型")
    id_document_number = Column(String(50), comment="证件号码")
    guest_count = Column(Integer, default=1, comment="入住人数")
    created_by = Column(UUID(as_uuid=True), ForeignKey("staffs.id"), comment="办理员工ID")
    version = Column(Integer, default=0, comment="乐观锁版本号")
    created_at = Column(DateTime, default=_now, comment="创建时间")
    updated_at = Column(DateTime, default=_now, onupdate=_now, comment="更新时间")

    booking = relationship("Booking", back_populates="checkin_record")
    guest = relationship("Guest", back_populates="checkin_records")
    room_items = relationship("CheckinRoomItem", back_populates="checkin")
    payments = relationship("Payment", back_populates="checkin")
    staff = relationship("Staff")


# ============================================================
# 9. 入住房间明细表
# ============================================================
class CheckinRoomItem(Base):
    __tablename__ = "checkin_room_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    checkin_id = Column(
        UUID(as_uuid=True), ForeignKey("checkin_records.id"), nullable=False, index=True, comment="入住记录ID"
    )
    room_id = Column(UUID(as_uuid=True), ForeignKey("rooms.id"), nullable=False, comment="房间ID")
    room_type = Column(String(50), comment="入住房型名称")
    price_per_night = Column(Float, default=0.0, comment="每晚价格")

    checkin = relationship("CheckinRecord", back_populates="room_items")
    room = relationship("Room")


# ============================================================
# 10. 支付记录表（不可变 — 不回写不修改）
# ============================================================
class Payment(Base):
    __tablename__ = "payments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    booking_id = Column(UUID(as_uuid=True), ForeignKey("bookings.id"), index=True, comment="关联预订ID")
    checkin_id = Column(UUID(as_uuid=True), ForeignKey("checkin_records.id"), comment="关联入住ID")
    guest_id = Column(UUID(as_uuid=True), ForeignKey("guests.id"), nullable=False, index=True, comment="宾客ID")
    amount = Column(Float, nullable=False, comment="支付金额")
    payment_type = Column(
        String(20),
        nullable=False,
        default="room_charge",
        comment="费用类型: deposit / room_charge / other",
    )
    payment_method = Column(
        String(20),
        nullable=False,
        comment="支付方式: cash / wechat / alipay / bank_card",
    )
    status = Column(
        String(20),
        nullable=False,
        default="completed",
        comment="pending / completed / failed / refunded",
    )
    transaction_id = Column(String(100), comment="第三方交易号")
    paid_at = Column(DateTime, default=_now, comment="支付时间")
    created_by = Column(UUID(as_uuid=True), ForeignKey("staffs.id"), comment="操作员工ID")
    created_at = Column(DateTime, default=_now, comment="记录创建时间（不可修改）")

    booking = relationship("Booking", back_populates="payments")
    checkin = relationship("CheckinRecord", back_populates="payments")
    guest = relationship("Guest", back_populates="payments")
    refunds = relationship("PaymentRefund", back_populates="payment")
    staff = relationship("Staff")

    __table_args__ = (
        Index("ix_payments_booking", "booking_id"),
        Index("ix_payments_guest", "guest_id"),
    )


# ============================================================
# 11. 退款记录表（不可变）
# ============================================================
class PaymentRefund(Base):
    __tablename__ = "payment_refunds"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    payment_id = Column(
        UUID(as_uuid=True), ForeignKey("payments.id"), nullable=False, index=True, comment="原支付记录ID"
    )
    amount = Column(Float, nullable=False, comment="退款金额")
    reason = Column(String(200), comment="退款原因")
    refund_method = Column(String(20), nullable=False, comment="退款方式")
    refunded_by = Column(UUID(as_uuid=True), ForeignKey("staffs.id"), comment="退款操作员工")
    created_at = Column(DateTime, default=_now, comment="退款时间（不可修改）")

    payment = relationship("Payment", back_populates="refunds")
    staff = relationship("Staff")


# ============================================================
# 12. 客房服务表
# ============================================================
class Housekeeping(Base):
    __tablename__ = "housekeeping"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    room_id = Column(UUID(as_uuid=True), ForeignKey("rooms.id"), nullable=False, index=True, comment="房间ID")
    task_type = Column(
        String(20),
        nullable=False,
        comment="任务类型: cleaning / maintenance / inspection",
    )
    status = Column(
        String(20),
        nullable=False,
        default="pending",
        comment="pending / in_progress / completed",
    )
    assigned_to = Column(UUID(as_uuid=True), ForeignKey("staffs.id"), comment="指派员工ID")
    scheduled_time = Column(DateTime, comment="计划执行时间")
    completed_time = Column(DateTime, comment="实际完成时间")
    note = Column(String(200), comment="备注")
    created_by = Column(UUID(as_uuid=True), ForeignKey("staffs.id"), comment="创建员工ID")
    created_at = Column(DateTime, default=_now, comment="创建时间")
    updated_at = Column(DateTime, default=_now, onupdate=_now, comment="更新时间")

    room = relationship("Room")
    assigned_staff = relationship("Staff", foreign_keys=[assigned_to])
    creator = relationship("Staff", foreign_keys=[created_by])

    __table_args__ = (
        Index("ix_housekeeping_status", "status"),
    )


# ============================================================
# 13. 酒店配置表
# ============================================================
class HotelConfig(Base):
    __tablename__ = "hotel_config"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    config_key = Column(String(50), unique=True, nullable=False, comment="配置键")
    config_value = Column(Text, nullable=False, comment="配置值")
    description = Column(String(200), comment="配置说明")
    updated_by = Column(UUID(as_uuid=True), ForeignKey("staffs.id"), comment="更新员工ID")
    created_at = Column(DateTime, default=_now, comment="创建时间")
    updated_at = Column(DateTime, default=_now, onupdate=_now, comment="更新时间")

    staff = relationship("Staff")


# ============================================================
# 14. 会话记录表
# ============================================================
class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    session_id = Column(String(64), nullable=False, index=True, comment="会话标识")
    staff_id = Column(UUID(as_uuid=True), ForeignKey("staffs.id"), comment="员工ID")
    messages = Column(JSON, nullable=False, default=list, comment="完整对话 JSON")
    message_count = Column(Integer, default=0, comment="消息轮数")
    created_at = Column(DateTime, default=_now, comment="创建时间")
    updated_at = Column(DateTime, default=_now, onupdate=_now, comment="更新时间")

    staff = relationship("Staff")

    __table_args__ = (
        Index("ix_conversations_session", "session_id"),
    )


# ============================================================
# 15. 验证码表
# ============================================================
class VerificationCode(Base):
    __tablename__ = "verification_codes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    phone = Column(String(20), nullable=False, index=True, comment="目标手机号")
    code = Column(String(6), nullable=False, comment="6 位数字验证码")
    purpose = Column(String(20), nullable=False, default="login", comment="用途: login / reset_password")
    is_used = Column(Boolean, default=False, comment="是否已使用")
    expires_at = Column(DateTime, nullable=False, comment="过期时间")
    created_at = Column(DateTime, default=_now, comment="创建时间")


# ============================================================
# 16. 员工会话表
# ============================================================
class StaffSession(Base):
    __tablename__ = "staff_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    staff_id = Column(UUID(as_uuid=True), ForeignKey("staffs.id"), nullable=False, comment="员工ID")
    token = Column(String(128), unique=True, nullable=False, index=True, comment="会话 token")
    is_active = Column(Boolean, default=True, comment="是否有效")
    expires_at = Column(DateTime, nullable=False, comment="过期时间")
    created_at = Column(DateTime, default=_now, comment="创建时间")

    staff = relationship("Staff", back_populates="sessions")


# ============================================================
# 17. 操作审计日志表
# ============================================================
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    staff_id = Column(UUID(as_uuid=True), ForeignKey("staffs.id"), nullable=False, index=True, comment="操作员工ID")
    staff_name = Column(String(50), nullable=False, comment="冗余: 员工姓名")
    action = Column(
        String(30),
        nullable=False,
        comment="操作类型: booking / checkin / checkout / cancel_booking / room_status / query",
    )
    target_type = Column(String(30), comment="目标类型: booking / room / guest")
    target_id = Column(String(64), comment="目标记录 ID")
    detail = Column(JSON, comment="结构化操作详情")
    status = Column(
        String(20),
        nullable=False,
        default="success",
        comment="执行结果: success / failed / cancelled",
    )
    ip_address = Column(String(45), comment="操作 IP")
    created_at = Column(DateTime, default=_now, comment="操作时间（不可修改）")

    staff = relationship("Staff")

    __table_args__ = (
        Index("ix_audit_logs_staff", "staff_id"),
        Index("ix_audit_logs_action", "action"),
        Index("ix_audit_logs_created", "created_at"),
    )
