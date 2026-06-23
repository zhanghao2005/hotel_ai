-- ============================================================
-- 云栖智慧酒店 — 数据库建表 + 种子数据
-- 使用方法: psql -U postgres -d hotel -f seed_hotel.sql
-- ============================================================

-- 启用 UUID 生成扩展
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ============================================================
-- 清理旧表（按依赖顺序删除，方便重复执行）
-- ============================================================
DROP TABLE IF EXISTS payment_refunds CASCADE;
DROP TABLE IF EXISTS payments CASCADE;
DROP TABLE IF EXISTS checkin_room_items CASCADE;
DROP TABLE IF EXISTS checkin_records CASCADE;
DROP TABLE IF EXISTS booking_room_items CASCADE;
DROP TABLE IF EXISTS bookings CASCADE;
DROP TABLE IF EXISTS housekeeping CASCADE;
DROP TABLE IF EXISTS room_status CASCADE;
DROP TABLE IF EXISTS rooms CASCADE;
DROP TABLE IF EXISTS room_types CASCADE;
DROP TABLE IF EXISTS hotel_config CASCADE;
DROP TABLE IF EXISTS staffs CASCADE;
DROP TABLE IF EXISTS guests CASCADE;

-- ============================================================
-- 建表
-- ============================================================

-- 1. 宾客表
CREATE TABLE guests (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(50)  NOT NULL,
    phone       VARCHAR(20)  NOT NULL UNIQUE,
    email       VARCHAR(100) UNIQUE,
    id_number   VARCHAR(18)  UNIQUE,
    gender      VARCHAR(10),
    created_at  TIMESTAMPTZ  DEFAULT now(),
    updated_at  TIMESTAMPTZ  DEFAULT now()
);
CREATE INDEX ix_guests_phone ON guests (phone);
COMMENT ON TABLE guests IS '宾客信息表';
COMMENT ON COLUMN guests.id_number IS '身份证号';

-- 2. 员工表
CREATE TABLE staffs (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username      VARCHAR(50)  NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name     VARCHAR(50)  NOT NULL,
    role          VARCHAR(20)  NOT NULL DEFAULT 'front_desk',
    is_active     BOOLEAN      DEFAULT TRUE,
    created_at    TIMESTAMPTZ  DEFAULT now(),
    updated_at    TIMESTAMPTZ  DEFAULT now()
);
COMMENT ON TABLE staffs IS '员工表';
COMMENT ON COLUMN staffs.role IS '角色: admin / front_desk / housekeeping / manager / finance';

-- 3. 房型表
CREATE TABLE room_types (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name          VARCHAR(50) NOT NULL UNIQUE,
    description   TEXT,
    base_price    FLOAT       NOT NULL,
    max_occupancy INT         DEFAULT 2,
    bed_type      VARCHAR(30),
    amenities     JSONB,
    created_at    TIMESTAMPTZ DEFAULT now(),
    updated_at    TIMESTAMPTZ DEFAULT now()
);
COMMENT ON TABLE room_types IS '房型表';

-- 4. 房间表
CREATE TABLE rooms (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    room_number   VARCHAR(10) NOT NULL UNIQUE,
    room_type_id  UUID        NOT NULL REFERENCES room_types (id),
    floor         INT,
    status        VARCHAR(20) NOT NULL DEFAULT 'available',
    version       INT         DEFAULT 0,
    created_at    TIMESTAMPTZ DEFAULT now(),
    updated_at    TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX ix_rooms_status ON rooms (status);
CREATE INDEX ix_rooms_floor  ON rooms (floor);
COMMENT ON TABLE rooms IS '房间表';
COMMENT ON COLUMN rooms.status IS 'available / occupied / maintenance / cleaning';
COMMENT ON COLUMN rooms.version IS '乐观锁版本号';

-- 5. 房态记录表（仅追加）
CREATE TABLE room_status (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    room_id     UUID         NOT NULL REFERENCES rooms (id),
    status      VARCHAR(20)  NOT NULL,
    changed_by  UUID         REFERENCES staffs (id),
    note        VARCHAR(200),
    created_at  TIMESTAMPTZ  DEFAULT now()
);
CREATE INDEX ix_room_status_room    ON room_status (room_id);
CREATE INDEX ix_room_status_created ON room_status (created_at);
COMMENT ON TABLE room_status IS '房态记录表（仅追加，不可修改）';

-- 6. 预订表
CREATE TABLE bookings (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    guest_id         UUID         NOT NULL REFERENCES guests (id),
    booking_date     TIMESTAMPTZ  DEFAULT now(),
    checkin_date     TIMESTAMPTZ  NOT NULL,
    checkout_date    TIMESTAMPTZ  NOT NULL,
    status           VARCHAR(20)  NOT NULL DEFAULT 'booked',
    total_amount     FLOAT        DEFAULT 0.0,
    deposit          FLOAT        DEFAULT 0.0,
    special_requests TEXT,
    created_by       UUID         REFERENCES staffs (id),
    version          INT          DEFAULT 0,
    created_at       TIMESTAMPTZ  DEFAULT now(),
    updated_at       TIMESTAMPTZ  DEFAULT now()
);
CREATE INDEX ix_bookings_guest  ON bookings (guest_id);
CREATE INDEX ix_bookings_status ON bookings (status);
CREATE INDEX ix_bookings_dates  ON bookings (checkin_date, checkout_date);
COMMENT ON TABLE bookings IS '预订表';
COMMENT ON COLUMN bookings.status IS 'booked / checked_in / checked_out / cancelled';
COMMENT ON COLUMN bookings.version IS '乐观锁版本号';

-- 7. 预订房间明细表
CREATE TABLE booking_room_items (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_id     UUID  NOT NULL REFERENCES bookings (id),
    room_id        UUID  NOT NULL REFERENCES rooms (id),
    price_per_night FLOAT DEFAULT 0.0
);
CREATE INDEX ix_booking_room_items_booking ON booking_room_items (booking_id);
COMMENT ON TABLE booking_room_items IS '预订房间明细';

-- 8. 入住记录表
CREATE TABLE checkin_records (
    id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_id             UUID        UNIQUE REFERENCES bookings (id),
    guest_id               UUID        NOT NULL REFERENCES guests (id),
    checkin_time           TIMESTAMPTZ DEFAULT now(),
    expected_checkout_time TIMESTAMPTZ NOT NULL,
    actual_checkout_time   TIMESTAMPTZ,
    status                 VARCHAR(20) NOT NULL DEFAULT 'checked_in',
    id_document_type       VARCHAR(20) DEFAULT 'id_card',
    id_document_number     VARCHAR(50),
    guest_count            INT         DEFAULT 1,
    created_by             UUID        REFERENCES staffs (id),
    version                INT         DEFAULT 0,
    created_at             TIMESTAMPTZ DEFAULT now(),
    updated_at             TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX ix_checkin_records_guest ON checkin_records (guest_id);
COMMENT ON TABLE checkin_records IS '入住记录表';
COMMENT ON COLUMN checkin_records.status IS 'checked_in / checked_out';

-- 9. 入住房间明细表
CREATE TABLE checkin_room_items (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    checkin_id     UUID        NOT NULL REFERENCES checkin_records (id),
    room_id        UUID        NOT NULL REFERENCES rooms (id),
    room_type      VARCHAR(50),
    price_per_night FLOAT      DEFAULT 0.0
);
CREATE INDEX ix_checkin_room_items_checkin ON checkin_room_items (checkin_id);
COMMENT ON TABLE checkin_room_items IS '入住房间明细';

-- 10. 支付记录表（不可变）
CREATE TABLE payments (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_id      UUID        REFERENCES bookings (id),
    checkin_id      UUID        REFERENCES checkin_records (id),
    guest_id        UUID        NOT NULL REFERENCES guests (id),
    amount          FLOAT       NOT NULL,
    payment_type    VARCHAR(20) NOT NULL DEFAULT 'room_charge',
    payment_method  VARCHAR(20) NOT NULL,
    status          VARCHAR(20) NOT NULL DEFAULT 'completed',
    transaction_id  VARCHAR(100),
    paid_at         TIMESTAMPTZ DEFAULT now(),
    created_by      UUID        REFERENCES staffs (id),
    created_at      TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX ix_payments_booking ON payments (booking_id);
CREATE INDEX ix_payments_guest   ON payments (guest_id);
COMMENT ON TABLE payments IS '支付记录表（不可变 — 不回写不修改）';
COMMENT ON COLUMN payments.payment_type IS 'deposit / room_charge / other';
COMMENT ON COLUMN payments.payment_method IS 'cash / wechat / alipay / bank_card';

-- 11. 退款记录表（不可变）
CREATE TABLE payment_refunds (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    payment_id    UUID        NOT NULL REFERENCES payments (id),
    amount        FLOAT       NOT NULL,
    reason        VARCHAR(200),
    refund_method VARCHAR(20) NOT NULL,
    refunded_by   UUID        REFERENCES staffs (id),
    created_at    TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX ix_payment_refunds_payment ON payment_refunds (payment_id);
COMMENT ON TABLE payment_refunds IS '退款记录表（不可变）';

-- 12. 客房服务表
CREATE TABLE housekeeping (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    room_id         UUID        NOT NULL REFERENCES rooms (id),
    task_type       VARCHAR(20) NOT NULL,
    status          VARCHAR(20) NOT NULL DEFAULT 'pending',
    assigned_to     UUID        REFERENCES staffs (id),
    scheduled_time  TIMESTAMPTZ,
    completed_time  TIMESTAMPTZ,
    note            VARCHAR(200),
    created_by      UUID        REFERENCES staffs (id),
    created_at      TIMESTAMPTZ DEFAULT now(),
    updated_at      TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX ix_housekeeping_room   ON housekeeping (room_id);
CREATE INDEX ix_housekeeping_status ON housekeeping (status);
COMMENT ON TABLE housekeeping IS '客房服务表';
COMMENT ON COLUMN housekeeping.task_type IS 'cleaning / maintenance / inspection';

-- 13. 酒店配置表
CREATE TABLE hotel_config (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    config_key   VARCHAR(50) NOT NULL UNIQUE,
    config_value TEXT        NOT NULL,
    description  VARCHAR(200),
    updated_by   UUID        REFERENCES staffs (id),
    created_at   TIMESTAMPTZ DEFAULT now(),
    updated_at   TIMESTAMPTZ DEFAULT now()
);
COMMENT ON TABLE hotel_config IS '酒店配置表';


-- ============================================================
-- 种子数据
-- ============================================================
DO $$
DECLARE
    -- ===== 房型 ID =====
    rt_std_king   UUID;  -- 标准大床房
    rt_std_twin   UUID;  -- 标准双床房
    rt_dlx_king   UUID;  -- 豪华大床房
    rt_dlx_twin   UUID;  -- 豪华双床房
    rt_exec_king  UUID;  -- 行政大床房
    rt_biz_king   UUID;  -- 商务大床房
    rt_biz_twin   UUID;  -- 商务双床房
    rt_family     UUID;  -- 家庭房
    rt_accessible UUID;  -- 无障碍房
    rt_pres       UUID;  -- 总统套房

    -- ===== 员工 ID =====
    s_admin     UUID;
    s_wangqiang UUID;
    s_lina      UUID;
    s_zhangwei  UUID;
    s_chenjing  UUID;
    s_liuyang   UUID;
    s_zhaomin   UUID;
    s_sunjie    UUID;
    s_huanglei  UUID;
    s_zhouming  UUID;
    s_wuxia     UUID;
    s_qianli    UUID;

    -- ===== 宾客 ID =====
    g_zhangsan  UUID;
    g_lisi      UUID;
    g_wangwu    UUID;
    g_zhaoliu   UUID;
    g_sunqi     UUID;
    g_zhouba    UUID;
    g_wujiu     UUID;
    g_zhengshi  UUID;
    g_chenxm    UUID;
    g_linxh     UUID;
    g_huangdw   UUID;
    g_yangll    UUID;
    g_liujg     UUID;
    g_mafang    UUID;
    g_zhuwb     UUID;

    -- ===== 预订 ID =====
    b1  UUID; b2  UUID; b3  UUID; b4  UUID; b5  UUID;
    b6  UUID; b7  UUID; b8  UUID; b9  UUID; b10 UUID;
    b11 UUID; b12 UUID; b13 UUID; b14 UUID; b15 UUID;
    bx1 UUID; bx2 UUID;

    -- ===== 入住记录 ID =====
    c1  UUID; c2  UUID; c3  UUID; c4  UUID; c5  UUID;
    c6  UUID; c7  UUID; c8  UUID; cx1 UUID; cx2 UUID;

    -- 通用密码哈希 (明文: hotel2024)
    v_pwd CONSTANT VARCHAR(255) := '$2b$12$LJ3m4ys3Lk0TSwHCpNqrOeY0XMqPz6GyREW8ZBfPZ7P7vYfODEweG';

    -- 今天
    v_today DATE := CURRENT_DATE;

BEGIN
    -- ============================================================
    -- 1. 房型（10 种）
    -- ============================================================
    INSERT INTO room_types (name, description, base_price, max_occupancy, bed_type, amenities) VALUES
    ('标准大床房', '1.8米大床，25㎡，经济实惠', 388.0, 2, 'king',
     '{"wifi":true,"breakfast":false,"bathtub":false,"tv":true,"ac":true}'::jsonb)
    RETURNING id INTO rt_std_king;

    INSERT INTO room_types (name, description, base_price, max_occupancy, bed_type, amenities) VALUES
    ('标准双床房', '1.5米双床，28㎡，适合朋友出行', 368.0, 2, 'twin',
     '{"wifi":true,"breakfast":false,"bathtub":false,"tv":true,"ac":true}'::jsonb)
    RETURNING id INTO rt_std_twin;

    INSERT INTO room_types (name, description, base_price, max_occupancy, bed_type, amenities) VALUES
    ('豪华大床房', '2.0米大床，35㎡，舒适享受', 588.0, 2, 'king',
     '{"wifi":true,"breakfast":true,"bathtub":false,"tv":true,"ac":true,"minibar":true}'::jsonb)
    RETURNING id INTO rt_dlx_king;

    INSERT INTO room_types (name, description, base_price, max_occupancy, bed_type, amenities) VALUES
    ('豪华双床房', '1.5米双床，38㎡，宽敞明亮', 568.0, 2, 'twin',
     '{"wifi":true,"breakfast":true,"bathtub":false,"tv":true,"ac":true,"minibar":true}'::jsonb)
    RETURNING id INTO rt_dlx_twin;

    INSERT INTO room_types (name, description, base_price, max_occupancy, bed_type, amenities) VALUES
    ('行政大床房', '2.0米大床，50㎡，一室一厅格局', 888.0, 3, 'king',
     '{"wifi":true,"breakfast":true,"bathtub":true,"tv":true,"ac":true,"minibar":true,"sofa":true}'::jsonb)
    RETURNING id INTO rt_exec_king;

    INSERT INTO room_types (name, description, base_price, max_occupancy, bed_type, amenities) VALUES
    ('商务大床房', '2.0米大床，40㎡，配备办公桌椅', 688.0, 2, 'king',
     '{"wifi":true,"breakfast":true,"bathtub":false,"tv":true,"ac":true,"desk":true,"lamp":true}'::jsonb)
    RETURNING id INTO rt_biz_king;

    INSERT INTO room_types (name, description, base_price, max_occupancy, bed_type, amenities) VALUES
    ('商务双床房', '1.5米双床，42㎡，配办公区', 668.0, 2, 'twin',
     '{"wifi":true,"breakfast":true,"bathtub":false,"tv":true,"ac":true,"desk":true,"lamp":true}'::jsonb)
    RETURNING id INTO rt_biz_twin;

    INSERT INTO room_types (name, description, base_price, max_occupancy, bed_type, amenities) VALUES
    ('家庭房', '大床+单人床，52㎡，亲子友好', 788.0, 3, 'king+single',
     '{"wifi":true,"breakfast":true,"bathtub":true,"tv":true,"ac":true,"crib":true,"toys":true}'::jsonb)
    RETURNING id INTO rt_family;

    INSERT INTO room_types (name, description, base_price, max_occupancy, bed_type, amenities) VALUES
    ('无障碍房', '2.0米大床，30㎡，无障碍设计', 388.0, 2, 'king',
     '{"wifi":true,"breakfast":false,"bathtub":false,"tv":true,"ac":true,"accessible":true}'::jsonb)
    RETURNING id INTO rt_accessible;

    INSERT INTO room_types (name, description, base_price, max_occupancy, bed_type, amenities) VALUES
    ('总统套房', '2.2米大床，100㎡，两室两厅，奢华体验', 2888.0, 4, 'king',
     '{"wifi":true,"breakfast":true,"bathtub":true,"tv":true,"ac":true,"minibar":true,"sofa":true,"piano":true,"butler":true}'::jsonb)
    RETURNING id INTO rt_pres;


    -- ============================================================
    -- 2. 房间（30 间）
    -- ============================================================
    -- 1楼: 标准房 (101-108)
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('101', rt_std_king, 1, 'cleaning');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('102', rt_std_king, 1, 'available');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('103', rt_std_king, 1, 'occupied');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('104', rt_std_king, 1, 'available');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('105', rt_std_twin, 1, 'available');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('106', rt_std_twin, 1, 'available');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('107', rt_std_twin, 1, 'maintenance');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('108', rt_std_twin, 1, 'available');

    -- 2楼: 豪华房 (201-208)
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('201', rt_dlx_king, 2, 'occupied');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('202', rt_dlx_king, 2, 'available');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('203', rt_dlx_king, 2, 'available');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('204', rt_dlx_king, 2, 'cleaning');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('205', rt_dlx_twin, 2, 'available');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('206', rt_dlx_twin, 2, 'available');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('207', rt_dlx_twin, 2, 'available');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('208', rt_dlx_twin, 2, 'available');

    -- 3楼: 行政+商务 (301-308)
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('301', rt_exec_king, 3, 'available');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('302', rt_exec_king, 3, 'available');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('303', rt_biz_king, 3, 'occupied');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('304', rt_biz_king, 3, 'available');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('305', rt_biz_king, 3, 'maintenance');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('306', rt_biz_twin, 3, 'available');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('307', rt_biz_twin, 3, 'available');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('308', rt_biz_twin, 3, 'available');

    -- 4楼: 家庭+无障碍 (401-405)
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('401', rt_family, 4, 'available');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('402', rt_family, 4, 'available');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('403', rt_family, 4, 'available');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('404', rt_accessible, 4, 'available');
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('405', rt_accessible, 4, 'maintenance');

    -- 5楼: 总统套房
    INSERT INTO rooms (room_number, room_type_id, floor, status) VALUES ('501', rt_pres, 5, 'available');


    -- ============================================================
    -- 3. 员工（12 人）
    -- ============================================================
    INSERT INTO staffs (username, password_hash, full_name, role) VALUES
    ('admin',     v_pwd, '系统管理员', 'admin')
    RETURNING id INTO s_admin;
    INSERT INTO staffs (username, password_hash, full_name, role) VALUES
    ('wangqiang', v_pwd, '王强', 'front_desk')
    RETURNING id INTO s_wangqiang;
    INSERT INTO staffs (username, password_hash, full_name, role) VALUES
    ('lina',      v_pwd, '李娜', 'front_desk')
    RETURNING id INTO s_lina;
    INSERT INTO staffs (username, password_hash, full_name, role) VALUES
    ('zhangwei',  v_pwd, '张伟', 'front_desk')
    RETURNING id INTO s_zhangwei;
    INSERT INTO staffs (username, password_hash, full_name, role) VALUES
    ('chenjing',  v_pwd, '陈静', 'front_desk')
    RETURNING id INTO s_chenjing;
    INSERT INTO staffs (username, password_hash, full_name, role) VALUES
    ('liuyang',   v_pwd, '刘洋', 'housekeeping')
    RETURNING id INTO s_liuyang;
    INSERT INTO staffs (username, password_hash, full_name, role) VALUES
    ('zhaomin',   v_pwd, '赵敏', 'housekeeping')
    RETURNING id INTO s_zhaomin;
    INSERT INTO staffs (username, password_hash, full_name, role) VALUES
    ('sunjie',    v_pwd, '孙杰', 'housekeeping')
    RETURNING id INTO s_sunjie;
    INSERT INTO staffs (username, password_hash, full_name, role) VALUES
    ('huanglei',  v_pwd, '黄磊', 'housekeeping')
    RETURNING id INTO s_huanglei;
    INSERT INTO staffs (username, password_hash, full_name, role) VALUES
    ('zhouming',  v_pwd, '周明', 'manager')
    RETURNING id INTO s_zhouming;
    INSERT INTO staffs (username, password_hash, full_name, role) VALUES
    ('wuxia',     v_pwd, '吴霞', 'manager')
    RETURNING id INTO s_wuxia;
    INSERT INTO staffs (username, password_hash, full_name, role) VALUES
    ('qianli',    v_pwd, '钱丽', 'finance')
    RETURNING id INTO s_qianli;


    -- ============================================================
    -- 4. 酒店配置（16 项）
    -- ============================================================
    INSERT INTO hotel_config (config_key, config_value, description) VALUES
    ('hotel_name',           '云栖智慧酒店',               '酒店名称'),
    ('hotel_address',        '杭州市西湖区文三路518号',      '酒店地址'),
    ('contact_phone',        '0571-88886666',              '联系电话'),
    ('checkin_time',         '14:00',                      '入住时间'),
    ('checkout_time',        '12:00',                      '退房时间'),
    ('deposit_standard',     '500',                        '标准房型押金(元)'),
    ('deposit_executive',    '1000',                       '行政/商务房型押金(元)'),
    ('deposit_presidential', '5000',                       '总统套房押金(元)'),
    ('breakfast_time',       '07:00-10:00',                '早餐时间'),
    ('breakfast_price',      '48',                         '早餐价格(元/位)'),
    ('wifi_name',            'Yunxi-Hotel',                'WiFi名称'),
    ('wifi_password',        'yunxi2024',                  'WiFi密码'),
    ('cancellation_hours',   '24',                         '免费取消时限(小时)'),
    ('parking_fee_guest',    '0',                          '住客停车费(元)'),
    ('pet_policy',           '仅行政房型接受10kg以下宠物,清洁费200元/晚', '宠物政策'),
    ('smoking_fine',         '500',                        '吸烟罚款(元)');


    -- ============================================================
    -- 5. 宾客（15 人）
    -- ============================================================
    INSERT INTO guests (name, phone, email, id_number, gender) VALUES
    ('张三',   '13800001111', 'zhangsan@email.com',  '330102199001011234', '男')
    RETURNING id INTO g_zhangsan;
    INSERT INTO guests (name, phone, email, id_number, gender) VALUES
    ('李四',   '13800002222', 'lisi@email.com',      '330102199102022345', '男')
    RETURNING id INTO g_lisi;
    INSERT INTO guests (name, phone, email, id_number, gender) VALUES
    ('王五',   '13800003333', 'wangwu@email.com',    '330102199203033456', '男')
    RETURNING id INTO g_wangwu;
    INSERT INTO guests (name, phone, email, id_number, gender) VALUES
    ('赵六',   '13800004444', 'zhaoliu@email.com',   '330102199304044567', '女')
    RETURNING id INTO g_zhaoliu;
    INSERT INTO guests (name, phone, email, id_number, gender) VALUES
    ('孙七',   '13800005555', 'sunqi@email.com',     '330102199405055678', '女')
    RETURNING id INTO g_sunqi;
    INSERT INTO guests (name, phone, email, id_number, gender) VALUES
    ('周八',   '13800006666', 'zhouba@email.com',    '330102199506066789', '男')
    RETURNING id INTO g_zhouba;
    INSERT INTO guests (name, phone, email, id_number, gender) VALUES
    ('吴九',   '13800007777', 'wujiu@email.com',     '330102199607077890', '女')
    RETURNING id INTO g_wujiu;
    INSERT INTO guests (name, phone, email, id_number, gender) VALUES
    ('郑十',   '13800008888', 'zhengshi@email.com',  '330102199708088901', '男')
    RETURNING id INTO g_zhengshi;
    INSERT INTO guests (name, phone, email, id_number, gender) VALUES
    ('陈小明', '13800009999', 'chenxm@email.com',    '330102199809099012', '男')
    RETURNING id INTO g_chenxm;
    INSERT INTO guests (name, phone, email, id_number, gender) VALUES
    ('林小红', '13800001000', 'linxh@email.com',     '330102199910100123', '女')
    RETURNING id INTO g_linxh;
    INSERT INTO guests (name, phone, email, id_number, gender) VALUES
    ('黄大伟', '13800001100', 'huangdw@email.com',   '330102198801111234', '男')
    RETURNING id INTO g_huangdw;
    INSERT INTO guests (name, phone, email, id_number, gender) VALUES
    ('杨丽丽', '13800001200', 'yangll@email.com',    '330102198902122345', '女')
    RETURNING id INTO g_yangll;
    INSERT INTO guests (name, phone, email, id_number, gender) VALUES
    ('刘建国', '13800001300', 'liujg@email.com',     '330102198703133456', '男')
    RETURNING id INTO g_liujg;
    INSERT INTO guests (name, phone, email, id_number, gender) VALUES
    ('马芳',   '13800001400', 'mafang@email.com',    '330102198904144567', '女')
    RETURNING id INTO g_mafang;
    INSERT INTO guests (name, phone, email, id_number, gender) VALUES
    ('朱文斌', '13800001500', 'zhuwb@email.com',     '330102199005155678', '男')
    RETURNING id INTO g_zhuwb;


    -- ============================================================
    -- 6. 房态历史日志（22 条）
    -- ============================================================
    INSERT INTO room_status (room_id, status, note) SELECT id, 'occupied',   '预订人: 张三'    FROM rooms WHERE room_number='101';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'cleaning',   '退房，待清扫'    FROM rooms WHERE room_number='101';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'occupied',   '入住: 王五'      FROM rooms WHERE room_number='103';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'occupied',   '预订人: 林小红'  FROM rooms WHERE room_number='106';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'cleaning',   '退房，待清扫'    FROM rooms WHERE room_number='106';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'available',  '清扫完成，可入住' FROM rooms WHERE room_number='106';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'maintenance','空调故障，待维修' FROM rooms WHERE room_number='107';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'occupied',   '入住: 孙七'      FROM rooms WHERE room_number='201';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'occupied',   '预订人: 黄大伟'  FROM rooms WHERE room_number='203';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'cleaning',   '退房，待清扫'    FROM rooms WHERE room_number='203';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'available',  '清扫完成，可入住' FROM rooms WHERE room_number='203';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'occupied',   '预订人: 朱文斌'  FROM rooms WHERE room_number='204';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'cleaning',   '退房，待清扫'    FROM rooms WHERE room_number='204';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'occupied',   '入住: 刘建国'    FROM rooms WHERE room_number='303';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'maintenance','卫生间漏水，待维修' FROM rooms WHERE room_number='305';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'maintenance','门锁更换，暂停使用' FROM rooms WHERE room_number='405';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'occupied',   '预订人: 陈小明'  FROM rooms WHERE room_number='206';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'cleaning',   '退房，待清扫'    FROM rooms WHERE room_number='206';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'available',  '清扫完成，可入住' FROM rooms WHERE room_number='206';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'occupied',   '预订人: 杨丽丽'  FROM rooms WHERE room_number='208';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'cleaning',   '退房，待清扫'    FROM rooms WHERE room_number='208';
    INSERT INTO room_status (room_id, status, note) SELECT id, 'available',  '清扫完成，可入住' FROM rooms WHERE room_number='208';


    -- ============================================================
    -- 7. 预订 + 预订明细（17 笔）
    -- ============================================================

    -- --- 历史已完成 (checked_out) ---

    -- b1: 张三 101
    INSERT INTO bookings (guest_id, booking_date, checkin_date, checkout_date, status, total_amount, deposit, created_by)
    VALUES (g_zhangsan,
            v_today - INTERVAL '3 days' + TIME '10:00',
            v_today - INTERVAL '3 days' + TIME '14:00',
            v_today - INTERVAL '2 days' + TIME '12:00',
            'checked_out', 388.0, 500.0, s_wangqiang)
    RETURNING id INTO b1;
    INSERT INTO booking_room_items (booking_id, room_id, price_per_night)
    SELECT b1, id, 388.0 FROM rooms WHERE room_number = '101';

    -- b2: 林小红 106
    INSERT INTO bookings (guest_id, booking_date, checkin_date, checkout_date, status, total_amount, deposit, created_by)
    VALUES (g_linxh,
            v_today - INTERVAL '6 days' + TIME '10:00',
            v_today - INTERVAL '6 days' + TIME '14:00',
            v_today - INTERVAL '5 days' + TIME '12:00',
            'checked_out', 388.0, 500.0, s_lina)
    RETURNING id INTO b2;
    INSERT INTO booking_room_items (booking_id, room_id, price_per_night)
    SELECT b2, id, 388.0 FROM rooms WHERE room_number = '106';

    -- b3: 黄大伟 203
    INSERT INTO bookings (guest_id, booking_date, checkin_date, checkout_date, status, total_amount, deposit, created_by)
    VALUES (g_huangdw,
            v_today - INTERVAL '5 days' + TIME '10:00',
            v_today - INTERVAL '5 days' + TIME '14:00',
            v_today - INTERVAL '4 days' + TIME '12:00',
            'checked_out', 588.0, 1000.0, s_zhangwei)
    RETURNING id INTO b3;
    INSERT INTO booking_room_items (booking_id, room_id, price_per_night)
    SELECT b3, id, 588.0 FROM rooms WHERE room_number = '203';

    -- b4: 朱文斌 204
    INSERT INTO bookings (guest_id, booking_date, checkin_date, checkout_date, status, total_amount, deposit, created_by)
    VALUES (g_zhuwb,
            v_today - INTERVAL '2 days' + TIME '10:00',
            v_today - INTERVAL '2 days' + TIME '14:00',
            v_today - INTERVAL '1 day'  + TIME '12:00',
            'checked_out', 588.0, 1000.0, s_chenjing)
    RETURNING id INTO b4;
    INSERT INTO booking_room_items (booking_id, room_id, price_per_night)
    SELECT b4, id, 588.0 FROM rooms WHERE room_number = '204';

    -- b5: 马芳 205
    INSERT INTO bookings (guest_id, booking_date, checkin_date, checkout_date, status, total_amount, deposit, created_by)
    VALUES (g_mafang,
            v_today - INTERVAL '8 days' + TIME '10:00',
            v_today - INTERVAL '8 days' + TIME '14:00',
            v_today - INTERVAL '7 days' + TIME '12:00',
            'checked_out', 568.0, 500.0, s_wangqiang)
    RETURNING id INTO b5;
    INSERT INTO booking_room_items (booking_id, room_id, price_per_night)
    SELECT b5, id, 568.0 FROM rooms WHERE room_number = '205';

    -- bx1: 陈小明 206
    INSERT INTO bookings (guest_id, booking_date, checkin_date, checkout_date, status, total_amount, deposit, created_by)
    VALUES (g_chenxm,
            v_today - INTERVAL '12 days' + TIME '10:00',
            v_today - INTERVAL '12 days' + TIME '14:00',
            v_today - INTERVAL '11 days' + TIME '12:00',
            'checked_out', 588.0, 1000.0, s_lina)
    RETURNING id INTO bx1;
    INSERT INTO booking_room_items (booking_id, room_id, price_per_night)
    SELECT bx1, id, 588.0 FROM rooms WHERE room_number = '206';

    -- bx2: 杨丽丽 208
    INSERT INTO bookings (guest_id, booking_date, checkin_date, checkout_date, status, total_amount, deposit, created_by)
    VALUES (g_yangll,
            v_today - INTERVAL '10 days' + TIME '10:00',
            v_today - INTERVAL '10 days' + TIME '14:00',
            v_today - INTERVAL '9 days'  + TIME '12:00',
            'checked_out', 568.0, 500.0, s_zhangwei)
    RETURNING id INTO bx2;
    INSERT INTO booking_room_items (booking_id, room_id, price_per_night)
    SELECT bx2, id, 568.0 FROM rooms WHERE room_number = '208';

    -- --- 当前入住中 (checked_in) ---

    -- b6: 王五 103
    INSERT INTO bookings (guest_id, booking_date, checkin_date, checkout_date, status, total_amount, deposit, created_by)
    VALUES (g_wangwu,
            v_today - INTERVAL '1 day'  + TIME '10:00',
            v_today - INTERVAL '1 day'  + TIME '14:00',
            v_today + INTERVAL '2 days' + TIME '12:00',
            'checked_in', 1164.0, 1000.0, s_lina)
    RETURNING id INTO b6;
    INSERT INTO booking_room_items (booking_id, room_id, price_per_night)
    SELECT b6, id, 388.0 FROM rooms WHERE room_number = '103';

    -- b7: 孙七 201
    INSERT INTO bookings (guest_id, booking_date, checkin_date, checkout_date, status, total_amount, deposit, created_by)
    VALUES (g_sunqi,
            v_today - INTERVAL '1 day'  + TIME '10:00',
            v_today - INTERVAL '1 day'  + TIME '14:00',
            v_today + INTERVAL '1 day'  + TIME '12:00',
            'checked_in', 1176.0, 1000.0, s_zhangwei)
    RETURNING id INTO b7;
    INSERT INTO booking_room_items (booking_id, room_id, price_per_night)
    SELECT b7, id, 588.0 FROM rooms WHERE room_number = '201';

    -- b8: 刘建国 303
    INSERT INTO bookings (guest_id, booking_date, checkin_date, checkout_date, status, total_amount, deposit, created_by)
    VALUES (g_liujg,
            v_today + TIME '10:00',
            v_today + TIME '14:00',
            v_today + INTERVAL '2 days' + TIME '12:00',
            'checked_in', 1376.0, 1000.0, s_chenjing)
    RETURNING id INTO b8;
    INSERT INTO booking_room_items (booking_id, room_id, price_per_night)
    SELECT b8, id, 688.0 FROM rooms WHERE room_number = '303';

    -- --- 已取消 (cancelled) ---

    -- b9: 赵六 102
    INSERT INTO bookings (guest_id, booking_date, checkin_date, checkout_date, status, total_amount, deposit, created_by)
    VALUES (g_zhaoliu,
            v_today - INTERVAL '1 day' + TIME '10:00',
            v_today - INTERVAL '1 day' + TIME '14:00',
            v_today + TIME '12:00',
            'cancelled', 0, 0, s_wangqiang)
    RETURNING id INTO b9;
    INSERT INTO booking_room_items (booking_id, room_id, price_per_night)
    SELECT b9, id, 388.0 FROM rooms WHERE room_number = '102';

    -- --- 未来预订 (booked) ---

    -- b10: 李四 104
    INSERT INTO bookings (guest_id, booking_date, checkin_date, checkout_date, status, total_amount, deposit, created_by)
    VALUES (g_lisi,
            v_today + TIME '10:00',
            v_today + INTERVAL '1 day'  + TIME '14:00',
            v_today + INTERVAL '3 days' + TIME '12:00',
            'booked', 776.0, 500.0, s_lina)
    RETURNING id INTO b10;
    INSERT INTO booking_room_items (booking_id, room_id, price_per_night)
    SELECT b10, id, 388.0 FROM rooms WHERE room_number = '104';

    -- b11: 周八 105
    INSERT INTO bookings (guest_id, booking_date, checkin_date, checkout_date, status, total_amount, deposit, created_by)
    VALUES (g_zhouba,
            v_today + TIME '10:00',
            v_today + INTERVAL '2 days' + TIME '14:00',
            v_today + INTERVAL '4 days' + TIME '12:00',
            'booked', 736.0, 500.0, s_zhangwei)
    RETURNING id INTO b11;
    INSERT INTO booking_room_items (booking_id, room_id, price_per_night)
    SELECT b11, id, 368.0 FROM rooms WHERE room_number = '105';

    -- b12: 吴九 202
    INSERT INTO bookings (guest_id, booking_date, checkin_date, checkout_date, status, total_amount, deposit, created_by)
    VALUES (g_wujiu,
            v_today + TIME '10:00',
            v_today + INTERVAL '3 days' + TIME '14:00',
            v_today + INTERVAL '5 days' + TIME '12:00',
            'booked', 1176.0, 1000.0, s_chenjing)
    RETURNING id INTO b12;
    INSERT INTO booking_room_items (booking_id, room_id, price_per_night)
    SELECT b12, id, 588.0 FROM rooms WHERE room_number = '202';

    -- b13: 郑十 301
    INSERT INTO bookings (guest_id, booking_date, checkin_date, checkout_date, status, total_amount, deposit, created_by)
    VALUES (g_zhengshi,
            v_today + TIME '10:00',
            v_today + INTERVAL '5 days' + TIME '14:00',
            v_today + INTERVAL '7 days' + TIME '12:00',
            'booked', 1776.0, 1000.0, s_wangqiang)
    RETURNING id INTO b13;
    INSERT INTO booking_room_items (booking_id, room_id, price_per_night)
    SELECT b13, id, 888.0 FROM rooms WHERE room_number = '301';

    -- b14: 杨丽丽 302
    INSERT INTO bookings (guest_id, booking_date, checkin_date, checkout_date, status, total_amount, deposit, created_by)
    VALUES (g_yangll,
            v_today + TIME '10:00',
            v_today + INTERVAL '6 days' + TIME '14:00',
            v_today + INTERVAL '8 days' + TIME '12:00',
            'booked', 1776.0, 1000.0, s_lina)
    RETURNING id INTO b14;
    INSERT INTO booking_room_items (booking_id, room_id, price_per_night)
    SELECT b14, id, 888.0 FROM rooms WHERE room_number = '302';

    -- b15: 陈小明 108
    INSERT INTO bookings (guest_id, booking_date, checkin_date, checkout_date, status, total_amount, deposit, created_by)
    VALUES (g_chenxm,
            v_today + TIME '10:00',
            v_today + INTERVAL '1 day'  + TIME '14:00',
            v_today + INTERVAL '2 days' + TIME '12:00',
            'booked', 368.0, 500.0, s_zhangwei)
    RETURNING id INTO b15;
    INSERT INTO booking_room_items (booking_id, room_id, price_per_night)
    SELECT b15, id, 368.0 FROM rooms WHERE room_number = '108';


    -- ============================================================
    -- 8. 入住记录 + 入住明细（10 条）
    -- ============================================================

    -- --- 历史已退房 ---
    INSERT INTO checkin_records (booking_id, guest_id, checkin_time, expected_checkout_time,
                                  actual_checkout_time, status, guest_count, created_by)
    VALUES (b1, g_zhangsan,
            v_today - INTERVAL '3 days' + TIME '14:00',
            v_today - INTERVAL '2 days' + TIME '12:00',
            v_today - INTERVAL '2 days' + TIME '11:00',
            'checked_out', 1, s_wangqiang)
    RETURNING id INTO c1;
    INSERT INTO checkin_room_items (checkin_id, room_id, price_per_night)
    SELECT c1, id, 388.0 FROM rooms WHERE room_number = '101';

    INSERT INTO checkin_records (booking_id, guest_id, checkin_time, expected_checkout_time,
                                  actual_checkout_time, status, guest_count, created_by)
    VALUES (b2, g_linxh,
            v_today - INTERVAL '6 days' + TIME '14:00',
            v_today - INTERVAL '5 days' + TIME '12:00',
            v_today - INTERVAL '5 days' + TIME '10:00',
            'checked_out', 2, s_lina)
    RETURNING id INTO c2;
    INSERT INTO checkin_room_items (checkin_id, room_id, price_per_night)
    SELECT c2, id, 388.0 FROM rooms WHERE room_number = '106';

    INSERT INTO checkin_records (booking_id, guest_id, checkin_time, expected_checkout_time,
                                  actual_checkout_time, status, guest_count, created_by)
    VALUES (b3, g_huangdw,
            v_today - INTERVAL '5 days' + TIME '14:00',
            v_today - INTERVAL '4 days' + TIME '12:00',
            v_today - INTERVAL '4 days' + TIME '12:00',
            'checked_out', 1, s_zhangwei)
    RETURNING id INTO c3;
    INSERT INTO checkin_room_items (checkin_id, room_id, price_per_night)
    SELECT c3, id, 588.0 FROM rooms WHERE room_number = '203';

    INSERT INTO checkin_records (booking_id, guest_id, checkin_time, expected_checkout_time,
                                  actual_checkout_time, status, guest_count, created_by)
    VALUES (b4, g_zhuwb,
            v_today - INTERVAL '2 days' + TIME '14:00',
            v_today - INTERVAL '1 day'  + TIME '12:00',
            v_today - INTERVAL '1 day'  + TIME '09:00',
            'checked_out', 2, s_chenjing)
    RETURNING id INTO c4;
    INSERT INTO checkin_room_items (checkin_id, room_id, price_per_night)
    SELECT c4, id, 588.0 FROM rooms WHERE room_number = '204';

    INSERT INTO checkin_records (booking_id, guest_id, checkin_time, expected_checkout_time,
                                  actual_checkout_time, status, guest_count, created_by)
    VALUES (b5, g_mafang,
            v_today - INTERVAL '8 days' + TIME '14:00',
            v_today - INTERVAL '7 days' + TIME '12:00',
            v_today - INTERVAL '7 days' + TIME '11:00',
            'checked_out', 1, s_wangqiang)
    RETURNING id INTO c5;
    INSERT INTO checkin_room_items (checkin_id, room_id, price_per_night)
    SELECT c5, id, 568.0 FROM rooms WHERE room_number = '205';

    INSERT INTO checkin_records (booking_id, guest_id, checkin_time, expected_checkout_time,
                                  actual_checkout_time, status, guest_count, created_by)
    VALUES (bx1, g_chenxm,
            v_today - INTERVAL '12 days' + TIME '14:00',
            v_today - INTERVAL '11 days' + TIME '12:00',
            v_today - INTERVAL '11 days' + TIME '11:00',
            'checked_out', 1, s_lina)
    RETURNING id INTO cx1;
    INSERT INTO checkin_room_items (checkin_id, room_id, price_per_night)
    SELECT cx1, id, 588.0 FROM rooms WHERE room_number = '206';

    INSERT INTO checkin_records (booking_id, guest_id, checkin_time, expected_checkout_time,
                                  actual_checkout_time, status, guest_count, created_by)
    VALUES (bx2, g_yangll,
            v_today - INTERVAL '10 days' + TIME '14:00',
            v_today - INTERVAL '9 days'  + TIME '12:00',
            v_today - INTERVAL '9 days'  + TIME '12:00',
            'checked_out', 2, s_zhangwei)
    RETURNING id INTO cx2;
    INSERT INTO checkin_room_items (checkin_id, room_id, price_per_night)
    SELECT cx2, id, 568.0 FROM rooms WHERE room_number = '208';

    -- --- 当前入住中 ---
    INSERT INTO checkin_records (booking_id, guest_id, checkin_time, expected_checkout_time,
                                  status, guest_count, created_by)
    VALUES (b6, g_wangwu,
            v_today - INTERVAL '1 day' + TIME '14:00',
            v_today + INTERVAL '2 days' + TIME '12:00',
            'checked_in', 1, s_lina)
    RETURNING id INTO c6;
    INSERT INTO checkin_room_items (checkin_id, room_id, price_per_night)
    SELECT c6, id, 388.0 FROM rooms WHERE room_number = '103';

    INSERT INTO checkin_records (booking_id, guest_id, checkin_time, expected_checkout_time,
                                  status, guest_count, created_by)
    VALUES (b7, g_sunqi,
            v_today - INTERVAL '1 day' + TIME '14:00',
            v_today + INTERVAL '1 day' + TIME '12:00',
            'checked_in', 2, s_zhangwei)
    RETURNING id INTO c7;
    INSERT INTO checkin_room_items (checkin_id, room_id, price_per_night)
    SELECT c7, id, 588.0 FROM rooms WHERE room_number = '201';

    INSERT INTO checkin_records (booking_id, guest_id, checkin_time, expected_checkout_time,
                                  status, guest_count, created_by)
    VALUES (b8, g_liujg,
            v_today + TIME '14:00',
            v_today + INTERVAL '2 days' + TIME '12:00',
            'checked_in', 3, s_chenjing)
    RETURNING id INTO c8;
    INSERT INTO checkin_room_items (checkin_id, room_id, price_per_night)
    SELECT c8, id, 688.0 FROM rooms WHERE room_number = '303';


    -- ============================================================
    -- 9. 支付记录（不可变，17 条）
    -- ============================================================
    -- 张三 101 (房费 + 押金)
    INSERT INTO payments (booking_id, checkin_id, guest_id, amount, payment_type, payment_method, status, created_by)
    VALUES (b1, c1, g_zhangsan, 388.0, 'room_charge', 'wechat', 'completed', s_wangqiang);
    INSERT INTO payments (booking_id, checkin_id, guest_id, amount, payment_type, payment_method, status, created_by)
    VALUES (b1, c1, g_zhangsan, 500.0, 'deposit',     'wechat', 'completed', s_wangqiang);

    -- 林小红 106
    INSERT INTO payments (booking_id, checkin_id, guest_id, amount, payment_type, payment_method, status, created_by)
    VALUES (b2, c2, g_linxh,   388.0, 'room_charge', 'alipay', 'completed', s_lina);
    INSERT INTO payments (booking_id, checkin_id, guest_id, amount, payment_type, payment_method, status, created_by)
    VALUES (b2, c2, g_linxh,   500.0, 'deposit',     'alipay', 'completed', s_lina);

    -- 黄大伟 203
    INSERT INTO payments (booking_id, checkin_id, guest_id, amount, payment_type, payment_method, status, created_by)
    VALUES (b3, c3, g_huangdw, 588.0, 'room_charge', 'bank_card', 'completed', s_zhangwei);
    INSERT INTO payments (booking_id, checkin_id, guest_id, amount, payment_type, payment_method, status, created_by)
    VALUES (b3, c3, g_huangdw, 1000.0,'deposit',     'bank_card', 'completed', s_zhangwei);

    -- 朱文斌 204
    INSERT INTO payments (booking_id, checkin_id, guest_id, amount, payment_type, payment_method, status, created_by)
    VALUES (b4, c4, g_zhuwb,   588.0, 'room_charge', 'wechat', 'completed', s_chenjing);
    INSERT INTO payments (booking_id, checkin_id, guest_id, amount, payment_type, payment_method, status, created_by)
    VALUES (b4, c4, g_zhuwb,   1000.0,'deposit',     'wechat', 'completed', s_chenjing);

    -- 马芳 205
    INSERT INTO payments (booking_id, checkin_id, guest_id, amount, payment_type, payment_method, status, created_by)
    VALUES (b5, c5, g_mafang,  568.0, 'room_charge', 'cash',   'completed', s_wangqiang);
    INSERT INTO payments (booking_id, checkin_id, guest_id, amount, payment_type, payment_method, status, created_by)
    VALUES (b5, c5, g_mafang,  500.0, 'deposit',     'cash',   'completed', s_wangqiang);

    -- 陈小明 206
    INSERT INTO payments (booking_id, checkin_id, guest_id, amount, payment_type, payment_method, status, created_by)
    VALUES (bx1, cx1, g_chenxm, 588.0, 'room_charge', 'wechat', 'completed', s_lina);
    INSERT INTO payments (booking_id, checkin_id, guest_id, amount, payment_type, payment_method, status, created_by)
    VALUES (bx1, cx1, g_chenxm, 1000.0,'deposit',     'wechat', 'completed', s_lina);

    -- 杨丽丽 208
    INSERT INTO payments (booking_id, checkin_id, guest_id, amount, payment_type, payment_method, status, created_by)
    VALUES (bx2, cx2, g_yangll, 568.0, 'room_charge', 'alipay', 'completed', s_zhangwei);
    INSERT INTO payments (booking_id, checkin_id, guest_id, amount, payment_type, payment_method, status, created_by)
    VALUES (bx2, cx2, g_yangll, 500.0, 'deposit',     'alipay', 'completed', s_zhangwei);

    -- 当前入住中的押金
    INSERT INTO payments (booking_id, checkin_id, guest_id, amount, payment_type, payment_method, status, created_by)
    VALUES (b6, c6, g_wangwu,  1000.0,'deposit', 'wechat',    'completed', s_lina);
    INSERT INTO payments (booking_id, checkin_id, guest_id, amount, payment_type, payment_method, status, created_by)
    VALUES (b7, c7, g_sunqi,   1000.0,'deposit', 'alipay',    'completed', s_zhangwei);
    INSERT INTO payments (booking_id, checkin_id, guest_id, amount, payment_type, payment_method, status, created_by)
    VALUES (b8, c8, g_liujg,   1000.0,'deposit', 'bank_card', 'completed', s_chenjing);


    -- ============================================================
    -- 10. 客房服务（12 条）
    -- ============================================================
    INSERT INTO housekeeping (room_id, task_type, status, assigned_to, scheduled_time, completed_time, note, created_by)
    SELECT id, 'cleaning', 'in_progress', s_liuyang,  v_today,                    NULL,                           '退房后深度清洁',              s_zhouming FROM rooms WHERE room_number='101'
    UNION ALL
    SELECT id, 'cleaning', 'completed',   s_liuyang,  v_today - INTERVAL '5 days', v_today - INTERVAL '5 days' + TIME '10:00', '退房清洁已完成',    s_zhouming FROM rooms WHERE room_number='106'
    UNION ALL
    SELECT id, 'cleaning', 'completed',   s_zhaomin,  v_today - INTERVAL '4 days', v_today - INTERVAL '4 days' + TIME '09:00', '退房清洁已完成',    s_zhouming FROM rooms WHERE room_number='203'
    UNION ALL
    SELECT id, 'cleaning', 'pending',     NULL,       v_today,                    NULL,                           '退房后需清洁',                s_zhouming FROM rooms WHERE room_number='204'
    UNION ALL
    SELECT id, 'maintenance','in_progress',s_sunjie, v_today - INTERVAL '1 day',  NULL,                           '空调不制冷，需维修',          s_wuxia    FROM rooms WHERE room_number='107'
    UNION ALL
    SELECT id, 'maintenance','pending',    NULL,      v_today + INTERVAL '1 day',  NULL,                           '卫生间漏水维修',              s_wuxia    FROM rooms WHERE room_number='305'
    UNION ALL
    SELECT id, 'maintenance','pending',    NULL,      v_today + INTERVAL '2 days', NULL,                           '电子门锁更换',                s_wuxia    FROM rooms WHERE room_number='405'
    UNION ALL
    SELECT id, 'inspection', 'pending',    NULL,      v_today,                    NULL,                           '住客反映热水不稳定，需巡检',  s_zhouming FROM rooms WHERE room_number='201'
    UNION ALL
    SELECT id, 'inspection', 'pending',    NULL,      v_today,                    NULL,                           '定期消防设施检查',            s_zhouming FROM rooms WHERE room_number='303'
    UNION ALL
    SELECT id, 'inspection', 'completed',  s_huanglei,v_today - INTERVAL '3 days', v_today - INTERVAL '3 days' + TIME '09:00', '空房例行检查完成',  s_zhouming FROM rooms WHERE room_number='301'
    UNION ALL
    SELECT id, 'inspection', 'completed',  s_huanglei,v_today - INTERVAL '3 days', v_today - INTERVAL '3 days' + TIME '09:00', '空房例行检查完成',  s_zhouming FROM rooms WHERE room_number='302'
    UNION ALL
    SELECT id, 'inspection', 'completed',  s_zhaomin, v_today - INTERVAL '2 days', v_today - INTERVAL '2 days' + TIME '09:00', '总统套房定期保养检查', s_zhouming FROM rooms WHERE room_number='501';

END $$;


-- ============================================================
-- 验证数据
-- ============================================================
SELECT 'room_types'       AS tab, count(*) FROM room_types
UNION ALL SELECT 'rooms',            count(*) FROM rooms
UNION ALL SELECT 'staffs',           count(*) FROM staffs
UNION ALL SELECT 'hotel_config',     count(*) FROM hotel_config
UNION ALL SELECT 'guests',           count(*) FROM guests
UNION ALL SELECT 'room_status',      count(*) FROM room_status
UNION ALL SELECT 'bookings',         count(*) FROM bookings
UNION ALL SELECT 'booking_room_items',count(*)FROM booking_room_items
UNION ALL SELECT 'checkin_records',  count(*) FROM checkin_records
UNION ALL SELECT 'checkin_room_items',count(*)FROM checkin_room_items
UNION ALL SELECT 'payments',         count(*) FROM payments
UNION ALL SELECT 'housekeeping',     count(*) FROM housekeeping;
