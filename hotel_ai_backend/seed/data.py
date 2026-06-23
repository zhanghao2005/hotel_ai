"""种子数据脚本 — 独立运行: python -m seed.data"""
import logging
from datetime import datetime, timedelta

from db.session import SessionLocal, engine, Base
from models.models import (
    Guest, Staff, RoomType, Room, RoomStatus,
    Booking, BookingRoomItem, CheckinRecord, CheckinRoomItem,
    Payment, Housekeeping, HotelConfig,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-5s | %(message)s", datefmt="%H:%M:%S")
logger = logging.getLogger(__name__)

_DEFAULT_PASSWORD_HASH = "$2b$12$LJ3m4ys3Lk0TSwHCpNqrOeY0XMqPz6GyREW8ZBfPZ7P7vYfODEweG"


def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(HotelConfig).count() > 0:
            logger.info("种子数据已存在，跳过初始化")
            return

        logger.info("===== 开始初始化酒店种子数据 =====")
        _seed_staffs(db)
        _seed_room_types(db)
        _seed_rooms(db)
        _seed_hotel_config(db)
        _seed_guests_and_bookings(db)
        db.commit()
        logger.info("===== 种子数据初始化完成 =====")
    finally:
        db.close()


def _seed_staffs(db):
    logger.info("  → 创建员工…")
    staffs = [
        Staff(id=None, username="admin", password_hash=_DEFAULT_PASSWORD_HASH,
              full_name="系统管理员", phone="13800000001", role="admin", is_active=True),
        Staff(id=None, username="wangqiang", password_hash=_DEFAULT_PASSWORD_HASH,
              full_name="王强", phone="13800000002", role="front_desk", is_active=True),
        Staff(id=None, username="lina", password_hash=_DEFAULT_PASSWORD_HASH,
              full_name="李娜", phone="13800000003", role="front_desk", is_active=True),
        Staff(id=None, username="zhangwei", password_hash=_DEFAULT_PASSWORD_HASH,
              full_name="张伟", phone="13800000004", role="front_desk", is_active=True),
        Staff(id=None, username="liuyang", password_hash=_DEFAULT_PASSWORD_HASH,
              full_name="刘洋", phone="13800000005", role="housekeeping", is_active=True),
    ]
    db.add_all(staffs)
    db.flush()
    logger.info("      员工: %d 人", len(staffs))


def _seed_room_types(db):
    logger.info("  → 创建房型…")
    types = [
        RoomType(id=None, name="行政大床房", description="2.0米大床，50㎡，一室一厅格局，含行政酒廊",
                 base_price=888.0, max_occupancy=3, bed_type="king",
                 amenities={"wifi": True, "breakfast": True, "bathtub": True, "tv": True, "ac": True,
                            "minibar": True, "sofa": True}),
        RoomType(id=None, name="商务双床房", description="1.5米双床，42㎡，配办公区",
                 base_price=668.0, max_occupancy=2, bed_type="twin",
                 amenities={"wifi": True, "breakfast": True, "bathtub": False, "tv": True, "ac": True,
                            "desk": True, "lamp": True}),
        RoomType(id=None, name="豪华套房", description="2.2米大床，80㎡，两室一厅，奢华体验",
                 base_price=1888.0, max_occupancy=4, bed_type="king",
                 amenities={"wifi": True, "breakfast": True, "bathtub": True, "tv": True, "ac": True,
                            "minibar": True, "sofa": True, "butler": True}),
    ]
    db.add_all(types)
    db.flush()
    logger.info("      房型: %d 种", len(types))


def _seed_rooms(db):
    logger.info("  → 创建房间…")
    types = {t.name: t for t in db.query(RoomType).all()}
    rooms = []

    # 1楼: 行政大床房 x4
    for i in range(1, 5):
        rooms.append(Room(id=None, room_number=f"10{i}", room_type_id=types["行政大床房"].id,
                          floor=1, status="available"))

    # 2楼: 商务双床房 x4
    for i in range(1, 5):
        rooms.append(Room(id=None, room_number=f"20{i}", room_type_id=types["商务双床房"].id,
                          floor=2, status="available"))

    # 3楼: 行政大床房 + 商务双床房 + 豪华套房 x2
    rooms.append(Room(id=None, room_number="301", room_type_id=types["行政大床房"].id, floor=3, status="available"))
    rooms.append(Room(id=None, room_number="302", room_type_id=types["商务双床房"].id, floor=3, status="available"))
    rooms.append(Room(id=None, room_number="303", room_type_id=types["豪华套房"].id, floor=3, status="available"))
    rooms.append(Room(id=None, room_number="304", room_type_id=types["豪华套房"].id, floor=3, status="available"))

    db.add_all(rooms)
    db.flush()
    logger.info("      房间: %d 间", len(rooms))


def _seed_hotel_config(db):
    logger.info("  → 创建酒店配置…")
    configs = [
        HotelConfig(id=None, config_key="hotel_name", config_value="云栖智慧酒店", description="酒店名称"),
        HotelConfig(id=None, config_key="hotel_address", config_value="杭州市西湖区文三路518号", description="酒店地址"),
        HotelConfig(id=None, config_key="contact_phone", config_value="0571-88886666", description="联系电话"),
        HotelConfig(id=None, config_key="checkin_time", config_value="14:00", description="入住时间"),
        HotelConfig(id=None, config_key="checkout_time", config_value="12:00", description="退房时间"),
        HotelConfig(id=None, config_key="deposit_standard", config_value="500", description="标准房型押金(元)"),
        HotelConfig(id=None, config_key="deposit_executive", config_value="1000", description="行政/商务房型押金(元)"),
        HotelConfig(id=None, config_key="deposit_presidential", config_value="3000", description="豪华套房押金(元)"),
        HotelConfig(id=None, config_key="breakfast_time", config_value="07:00-10:00", description="早餐时间"),
        HotelConfig(id=None, config_key="breakfast_price", config_value="48", description="早餐价格(元/位)"),
        HotelConfig(id=None, config_key="wifi_name", config_value="Yunxi-Hotel", description="WiFi名称"),
        HotelConfig(id=None, config_key="wifi_password", config_value="yunxi2024", description="WiFi密码"),
        HotelConfig(id=None, config_key="cancellation_hours", config_value="24", description="免费取消时限(小时)"),
        HotelConfig(id=None, config_key="parking_fee_guest", config_value="0", description="住客停车费(元)"),
        HotelConfig(id=None, config_key="smoking_fine", config_value="500", description="吸烟罚款(元)"),
    ]
    db.add_all(configs)
    db.flush()
    logger.info("      配置: %d 项", len(configs))


def _seed_guests_and_bookings(db):
    logger.info("  → 创建宾客和预订数据…")
    guests_data = {
        "张浩": Guest(id=None, name="张浩", phone="13900001111", email="zhanghao@email.com",
                      id_number="330102199001011234", gender="男"),
        "李华": Guest(id=None, name="李华", phone="13900002222", email="lihua@email.com",
                      id_number="330102199102022345", gender="女"),
        "王芳": Guest(id=None, name="王芳", phone="13900003333", email="wangfang@email.com",
                      id_number="330102199203033456", gender="女"),
        "赵磊": Guest(id=None, name="赵磊", phone="13900004444", email="zhaolei@email.com",
                      id_number="330102199304044567", gender="男"),
    }
    for g in guests_data.values():
        db.add(g)
    db.flush()

    guests = {g.name: g for g in db.query(Guest).all()}
    rooms = {r.room_number: r for r in db.query(Room).all()}
    staffs = {s.full_name: s for s in db.query(Staff).all()}
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

    def _dt(days_offset: int, hour: int = 14) -> datetime:
        return today + timedelta(days=days_offset, hours=hour - today.hour)

    def _make_booking(guest_name, room_no, checkin_offset, checkout_offset, status, created_by):
        g = guests[guest_name]
        r = rooms[room_no]
        b = Booking(
            id=None, guest_id=g.id,
            booking_date=_dt(checkin_offset, 10),
            checkin_date=_dt(checkin_offset, 14),
            checkout_date=_dt(checkout_offset, 12),
            status=status,
            total_amount=r.room_type.base_price * max(1, (checkout_offset - checkin_offset)),
            deposit=500.0 if r.room_type.base_price < 1000 else 1000.0,
            created_by=staffs[created_by].id if created_by in staffs else None,
        )
        db.add(b)
        db.flush()
        db.add(BookingRoomItem(id=None, booking_id=b.id, room_id=r.id,
                               price_per_night=r.room_type.base_price))
        return b

    # ---- 历史已完成 ----
    b1 = _make_booking("赵磊", "101", -3, -2, "checked_out", "王强")
    c1 = CheckinRecord(
        id=None, booking_id=b1.id, guest_id=b1.guest_id,
        checkin_time=_dt(-3, 14), expected_checkout_time=_dt(-2, 12),
        actual_checkout_time=_dt(-2, 11), status="checked_out",
        id_document_type="id_card", id_document_number="330102199304044567",
        guest_count=1, created_by=staffs["王强"].id,
    )
    db.add(c1)
    db.flush()
    db.add(CheckinRoomItem(id=None, checkin_id=c1.id, room_id=rooms["101"].id,
                           room_type="行政大床房", price_per_night=888.0))
    db.add(Payment(id=None, booking_id=b1.id, checkin_id=c1.id, guest_id=b1.guest_id,
                   amount=888.0, payment_type="room_charge", payment_method="wechat"))
    db.add(Payment(id=None, booking_id=b1.id, checkin_id=c1.id, guest_id=b1.guest_id,
                   amount=1000.0, payment_type="deposit", payment_method="wechat"))

    # ---- 当前入住中 ----
    b2 = _make_booking("张浩", "301", -1, 2, "checked_in", "李娜")
    c2 = CheckinRecord(
        id=None, booking_id=b2.id, guest_id=b2.guest_id,
        checkin_time=_dt(-1, 15), expected_checkout_time=_dt(2, 12),
        status="checked_in",
        id_document_type="id_card", id_document_number="330102199001011234",
        guest_count=1, created_by=staffs["李娜"].id,
    )
    db.add(c2)
    db.flush()
    db.add(CheckinRoomItem(id=None, checkin_id=c2.id, room_id=rooms["301"].id,
                           room_type="行政大床房", price_per_night=888.0))
    db.add(Payment(id=None, booking_id=b2.id, checkin_id=c2.id, guest_id=b2.guest_id,
                   amount=1000.0, payment_type="deposit", payment_method="wechat"))

    # 更新 301 房态为 occupied
    rooms["301"].status = "occupied"
    rooms["301"].version = 1
    db.add(RoomStatus(id=None, room_id=rooms["301"].id, status="occupied",
                      changed_by=staffs["李娜"].id, note="入住: 张浩"))

    # ---- 未来预订 ----
    _make_booking("李华", "201", 1, 3, "booked", "王强")
    _make_booking("王芳", "302", 2, 4, "booked", "张伟")

    db.flush()
    logger.info("      预订: %d 条, 入住: %d 条, 支付: %d 条",
                db.query(Booking).count(), db.query(CheckinRecord).count(), db.query(Payment).count())


if __name__ == "__main__":
    seed()
