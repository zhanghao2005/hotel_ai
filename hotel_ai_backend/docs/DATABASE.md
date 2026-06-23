# 云栖智慧酒店 AI 前台 — 数据库设计文档

> 版本：1.0.0 | 数据库：PostgreSQL（生产）/ SQLite（本地开发） | ORM：SQLAlchemy 2.0

---

## 1. ER 图

```mermaid
erDiagram
    Guest ||--o{ Booking : "预订"
    Guest ||--o{ CheckinRecord : "入住"
    Guest ||--o{ Payment : "支付"
    Staff ||--o{ Payment : "操作"
    Staff ||--o{ Booking : "操作"
    Staff ||--o{ CheckinRecord : "办理"
    Staff ||--o{ RoomStatus : "变更"
    Staff ||--o{ PaymentRefund : "退款"
    Staff ||--o{ Housekeeping : "指派/创建"
    Staff ||--o{ HotelConfig : "更新"

    RoomType ||--o{ Room : "属于"
    Room ||--o{ RoomStatus : "状态日志"
    Room ||--o{ BookingRoomItem : "预订明细"
    Room ||--o{ CheckinRoomItem : "入住明细"
    Room ||--o{ Housekeeping : "客房服务"

    Booking ||--o{ BookingRoomItem : "包含"
    Booking ||--|| CheckinRecord : "入住登记"
    Booking ||--o{ Payment : "关联支付"

    CheckinRecord ||--o{ CheckinRoomItem : "包含"
    CheckinRecord ||--o{ Payment : "关联支付"

    Payment ||--o{ PaymentRefund : "退款记录"
```

---

## 2. 表结构详细说明

### 2.1 宾客表 `guests`

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | UUID | PK, DEFAULT gen_random_uuid() | 主键 |
| name | VARCHAR(50) | NOT NULL | 姓名 |
| phone | VARCHAR(20) | UNIQUE, NOT NULL, INDEX | 手机号（唯一标识） |
| email | VARCHAR(100) | UNIQUE | 邮箱 |
| id_number | VARCHAR(18) | UNIQUE | 身份证号 |
| gender | VARCHAR(10) | — | 性别 |
| created_at | TIMESTAMP | DEFAULT now() | 创建时间 |
| updated_at | TIMESTAMP | DEFAULT now(), ON UPDATE | 更新时间 |

**索引**：`phone` (UNIQUE B-tree)

---

### 2.2 员工表 `staffs`

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | UUID | PK | 主键 |
| username | VARCHAR(50) | UNIQUE, NOT NULL | 登录名 |
| password_hash | VARCHAR(255) | NOT NULL | 密码哈希（bcrypt） |
| full_name | VARCHAR(50) | NOT NULL | 真实姓名 |
| role | VARCHAR(20) | NOT NULL, DEFAULT 'front_desk' | 角色 |
| is_active | BOOLEAN | DEFAULT TRUE | 是否在职 |
| created_at | TIMESTAMP | DEFAULT now() | 创建时间 |
| updated_at | TIMESTAMP | DEFAULT now(), ON UPDATE | 更新时间 |

**角色枚举**：`admin` / `front_desk` / `housekeeping` / `manager`

---

### 2.3 房型表 `room_types`

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | UUID | PK | 主键 |
| name | VARCHAR(50) | UNIQUE, NOT NULL | 房型名称 |
| description | TEXT | — | 描述 |
| base_price | FLOAT | NOT NULL | 基础房价（元/晚） |
| max_occupancy | INTEGER | DEFAULT 2 | 最大入住人数 |
| bed_type | VARCHAR(30) | — | 床型 |
| amenities | JSON | — | 设施列表 |
| created_at | TIMESTAMP | DEFAULT now() | 创建时间 |
| updated_at | TIMESTAMP | DEFAULT now(), ON UPDATE | 更新时间 |

**种子数据房型**：

| 房型 | 价格（元/晚） | 床型 | 含早餐 |
|------|-------------|------|--------|
| 标准大床房 | 388 | king | 否 |
| 标准双床房 | 368 | twin | 否 |
| 豪华大床房 | 588 | king | 1份 |
| 豪华双床房 | 568 | twin | 1份 |
| 行政大床房 | 888 | king | 2份 |
| 商务大床房 | 688 | king | 2份 |
| 商务双床房 | 668 | twin | 2份 |
| 家庭房 | 788 | king+twin | — |
| 无障碍房 | 388 | single | — |
| 总统套房 | 2888 | king | 4份 |

---

### 2.4 房间表 `rooms`

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | UUID | PK | 主键 |
| room_number | VARCHAR(10) | UNIQUE, NOT NULL, INDEX | 房间号 |
| room_type_id | UUID | FK → room_types.id, NOT NULL | 房型 ID |
| floor | INTEGER | — | 楼层 |
| status | VARCHAR(20) | NOT NULL, DEFAULT 'available' | 房间状态 |
| version | INTEGER | DEFAULT 0 | **乐观锁版本号** |
| created_at | TIMESTAMP | DEFAULT now() | 创建时间 |
| updated_at | TIMESTAMP | DEFAULT now(), ON UPDATE | 更新时间 |

**索引**：`room_number` (UNIQUE), `status`, `floor`

**乐观锁更新示例**：
```sql
UPDATE rooms
SET status = 'occupied', version = version + 1
WHERE id = :room_id AND version = :expected_version;
-- 返回 affected_rows = 0 表示并发冲突
```

---

### 2.5 房态记录表 `room_status`（仅追加，不可修改）

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | UUID | PK | 主键 |
| room_id | UUID | FK → rooms.id, NOT NULL, INDEX | 房间 ID |
| status | VARCHAR(20) | NOT NULL | 状态值 |
| changed_by | UUID | FK → staffs.id | 操作员工 ID |
| note | VARCHAR(200) | — | 备注 |
| created_at | TIMESTAMP | DEFAULT now() | **记录时间（不可修改）** |

**索引**：`room_id`, `created_at`

> 设计原则：每次房间状态变更追加一条记录，不做 UPDATE。形成完整审计轨迹。

---

### 2.6 预订表 `bookings`

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | UUID | PK | 主键 |
| guest_id | UUID | FK → guests.id, NOT NULL, INDEX | 宾客 ID |
| booking_date | TIMESTAMP | DEFAULT now() | 预订时间 |
| checkin_date | TIMESTAMP | NOT NULL | 预计入住时间 |
| checkout_date | TIMESTAMP | NOT NULL | 预计退房时间 |
| status | VARCHAR(20) | NOT NULL, DEFAULT 'booked' | 状态 |
| total_amount | FLOAT | DEFAULT 0.0 | 总金额 |
| deposit | FLOAT | DEFAULT 0.0 | 押金 |
| special_requests | TEXT | — | 特殊要求 |
| created_by | UUID | FK → staffs.id | 操作员工 ID |
| version | INTEGER | DEFAULT 0 | **乐观锁版本号** |
| created_at | TIMESTAMP | DEFAULT now() | 创建时间 |
| updated_at | TIMESTAMP | DEFAULT now(), ON UPDATE | 更新时间 |

**索引**：`guest_id`, `status`, `(checkin_date, checkout_date)` (复合索引)

**状态流转**：`booked` → `checked_in` → `checked_out` / `cancelled`

---

### 2.7 预订房间明细表 `booking_room_items`

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | UUID | PK | 主键 |
| booking_id | UUID | FK → bookings.id, NOT NULL, INDEX | 预订 ID |
| room_id | UUID | FK → rooms.id, NOT NULL | 房间 ID |
| price_per_night | FLOAT | DEFAULT 0.0 | 每晚价格 |

---

### 2.8 入住记录表 `checkin_records`

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | UUID | PK | 主键 |
| booking_id | UUID | FK → bookings.id, **UNIQUE** | 关联预订（1:1） |
| guest_id | UUID | FK → guests.id, NOT NULL, INDEX | 宾客 ID |
| checkin_time | TIMESTAMP | DEFAULT now() | 实际入住时间 |
| expected_checkout_time | TIMESTAMP | NOT NULL | 预计退房时间 |
| actual_checkout_time | TIMESTAMP | — | 实际退房时间 |
| status | VARCHAR(20) | NOT NULL, DEFAULT 'checked_in' | 状态 |
| id_document_type | VARCHAR(20) | DEFAULT 'id_card' | 证件类型 |
| id_document_number | VARCHAR(50) | — | 证件号码 |
| guest_count | INTEGER | DEFAULT 1 | 入住人数 |
| created_by | UUID | FK → staffs.id | 办理员工 ID |
| version | INTEGER | DEFAULT 0 | **乐观锁版本号** |
| created_at | TIMESTAMP | DEFAULT now() | 创建时间 |
| updated_at | TIMESTAMP | DEFAULT now(), ON UPDATE | 更新时间 |

**索引**：`guest_id`

**状态值**：`checked_in` / `checked_out`

---

### 2.9 入住房间明细表 `checkin_room_items`

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | UUID | PK | 主键 |
| checkin_id | UUID | FK → checkin_records.id, NOT NULL, INDEX | 入住 ID |
| room_id | UUID | FK → rooms.id, NOT NULL | 房间 ID |
| room_type | VARCHAR(50) | — | 入住房型名称（快照） |
| price_per_night | FLOAT | DEFAULT 0.0 | 每晚价格（快照） |

> 设计意图：`room_type` 和 `price_per_night` 在入住时做快照，防止后续房型/价格变更影响历史记录。

---

### 2.10 支付记录表 `payments`（不可变）

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | UUID | PK | 主键 |
| booking_id | UUID | FK → bookings.id, INDEX | 关联预订 ID |
| checkin_id | UUID | FK → checkin_records.id | 关联入住 ID |
| guest_id | UUID | FK → guests.id, NOT NULL, INDEX | 宾客 ID |
| amount | FLOAT | NOT NULL | 支付金额 |
| payment_type | VARCHAR(20) | NOT NULL, DEFAULT 'room_charge' | 费用类型 |
| payment_method | VARCHAR(20) | NOT NULL | 支付方式 |
| status | VARCHAR(20) | NOT NULL, DEFAULT 'completed' | 状态 |
| transaction_id | VARCHAR(100) | — | 第三方交易号 |
| paid_at | TIMESTAMP | DEFAULT now() | 支付时间 |
| created_by | UUID | FK → staffs.id | 操作员工 ID |
| created_at | TIMESTAMP | DEFAULT now() | **记录创建时间（不可修改）** |

**索引**：`booking_id`, `guest_id`

**枚举值**：
- `payment_type`: `deposit` / `room_charge` / `other`
- `payment_method`: `cash` / `wechat` / `alipay` / `bank_card`
- `status`: `pending` / `completed` / `failed` / `refunded`

> 设计原则：支付记录仅追加不修改。退款不修改原记录，而是新增 PaymentRefund。

---

### 2.11 退款记录表 `payment_refunds`（不可变）

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | UUID | PK | 主键 |
| payment_id | UUID | FK → payments.id, NOT NULL, INDEX | 原支付记录 ID |
| amount | FLOAT | NOT NULL | 退款金额 |
| reason | VARCHAR(200) | — | 退款原因 |
| refund_method | VARCHAR(20) | NOT NULL | 退款方式 |
| refunded_by | UUID | FK → staffs.id | 退款操作员工 |
| created_at | TIMESTAMP | DEFAULT now() | **退款时间（不可修改）** |

---

### 2.12 客房服务表 `housekeeping`

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | UUID | PK | 主键 |
| room_id | UUID | FK → rooms.id, NOT NULL, INDEX | 房间 ID |
| task_type | VARCHAR(20) | NOT NULL | 任务类型 |
| status | VARCHAR(20) | NOT NULL, DEFAULT 'pending' | 状态 |
| assigned_to | UUID | FK → staffs.id | 指派员工 ID |
| scheduled_time | TIMESTAMP | — | 计划执行时间 |
| completed_time | TIMESTAMP | — | 实际完成时间 |
| note | VARCHAR(200) | — | 备注 |
| created_by | UUID | FK → staffs.id | 创建员工 ID |
| created_at | TIMESTAMP | DEFAULT now() | 创建时间 |
| updated_at | TIMESTAMP | DEFAULT now(), ON UPDATE | 更新时间 |

**索引**：`room_id`, `status`

**枚举值**：
- `task_type`: `cleaning` / `maintenance` / `inspection`
- `status`: `pending` / `in_progress` / `completed`

---

### 2.13 酒店配置表 `hotel_config`

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | UUID | PK | 主键 |
| config_key | VARCHAR(50) | UNIQUE, NOT NULL | 配置键 |
| config_value | TEXT | NOT NULL | 配置值 |
| description | VARCHAR(200) | — | 配置说明 |
| updated_by | UUID | FK → staffs.id | 更新员工 ID |
| created_at | TIMESTAMP | DEFAULT now() | 创建时间 |
| updated_at | TIMESTAMP | DEFAULT now(), ON UPDATE | 更新时间 |

---

### 2.14 会话记录表 `conversations`

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | UUID | PK | 主键 |
| session_id | VARCHAR(64) | NOT NULL, INDEX | 会话标识 |
| messages | JSON | NOT NULL, DEFAULT '[]' | 完整对话 JSON |
| message_count | INTEGER | DEFAULT 0 | 消息轮数 |
| created_at | TIMESTAMP | DEFAULT now() | 创建时间 |
| updated_at | TIMESTAMP | DEFAULT now(), ON UPDATE | 更新时间 |

**索引**：`session_id`

**messages JSON 结构**：

```json
[
  {
    "id": "1718886400000",
    "user": { "role": "user", "content": "我想订房" },
    "ai": { "role": "ai", "content": "请提供您的姓名和手机号", "intent": "booking" },
    "timestamp": 1718886400000
  }
]
```

---

## 3. 索引汇总

| 表 | 索引 | 类型 | 用途 |
|----|------|------|------|
| guests | phone | UNIQUE B-tree | 手机号查重 / 查找 |
| guests | email | UNIQUE B-tree | 邮箱查重 |
| guests | id_number | UNIQUE B-tree | 身份证查重 |
| staffs | username | UNIQUE B-tree | 登录名查重 |
| room_types | name | UNIQUE B-tree | 房型名称查重 |
| rooms | room_number | UNIQUE B-tree | 房间号查找 |
| rooms | ix_rooms_status | B-tree | 按状态筛选 |
| rooms | ix_rooms_floor | B-tree | 按楼层筛选 |
| bookings | ix_bookings_status | B-tree | 按状态筛选 |
| bookings | ix_bookings_dates | 复合 B-tree | 按日期范围查询 |
| room_status | ix_room_status_created | B-tree | 按创建时间排序 |
| payments | ix_payments_booking | B-tree | 按预订查询支付 |
| payments | ix_payments_guest | B-tree | 按宾客查询支付 |
| housekeeping | ix_housekeeping_status | B-tree | 按任务状态筛选 |
| conversations | ix_conversations_session | B-tree | 按会话 ID 查找 |

---

## 4. 数据库迁移

使用 Alembic 管理数据库版本。

### 4.1 初始化

```bash
# 首次使用
alembic init alembic

# 生成迁移脚本（自动检测模型变更）
alembic revision --autogenerate -m "描述"

# 执行迁移
alembic upgrade head

# 回滚
alembic downgrade -1

# 查看迁移历史
alembic history
```

### 4.2 配置

`alembic/env.py` 自动从 `core.config.get_settings()` 读取 `DATABASE_URL`，无需手动配置数据库连接。

### 4.3 本地开发

本地开发可将 `.env` 切换为 SQLite：

```env
DATABASE_URL=sqlite:///./hotel.db
```

SQLite 模式下会自动处理 `check_same_thread=False`。

---

## 5. 数据初始化

运行种子数据脚本创建示例数据：

```bash
python -m seed.data
```

种子数据包含：
- 10 种房型
- 20 间客房（分布在 1-5 层）
- 4 名员工（admin / front_desk / housekeeping / manager）
- 酒店配置项
- 示例宾客、预订、入住记录
- 客房服务任务

种子数据可重复执行（通过检查 `hotel_config` 表行数判断是否已初始化）。

---

## 6. 并发安全设计

| 机制 | 适用表 | 实现方式 |
|------|--------|----------|
| 乐观锁（version 字段） | rooms, bookings, checkin_records | `UPDATE ... WHERE version = :expected`，返回 0 行表示冲突 |
| 不可变追加表 | room_status, payments, payment_refunds | 只 INSERT 不 UPDATE，审计可追溯 |
| 分布式锁 | rooms（预订时） | Redis `SET NX EX`，键名 `room_lock:{room_number}` |

**乐观锁重试策略**（由调用方决定）：在并发冲突时可重试最多 3 次，每次间隔 50ms 递增。
