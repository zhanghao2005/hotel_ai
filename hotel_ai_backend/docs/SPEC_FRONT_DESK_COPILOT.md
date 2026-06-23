# Spec: AI 酒店前台工作台 (Frontdesk Copilot)

## Objective

将系统从"面向住客的 AI 客服聊天机器人"重构为"酒店前台员工内部 AI 工作台"。

**目标用户**: 酒店前台工作人员
**核心交互**: 前台用自然语言下达业务指令 → AI 理解意图 → 结构化确认 → 执行操作 → 返回结果卡片
**成功标准**: 前台人员可以用自然语言完成预订、入住、退房、查房态等日常操作，效率高于传统 PMS 表单

## Tech Stack

- **后端**: Python 3.11+ / FastAPI 0.115 / SQLAlchemy 2.0 / Pydantic 2.11
- **AI**: LangGraph / OpenAI SDK (阿里云百炼 DashScope / Qwen3-Max)
- **数据库**: PostgreSQL (业务数据) / Redis (会话缓存)
- **前端**: React 18 / Vite 6 / TailwindCSS 3.4
- **迁移**: Alembic

## Commands

```
后端开发: cd hotel_ai && uvicorn main:app --reload --port 8000
前端开发: cd hotel_ai/frontend && npm run dev
数据库迁移: cd hotel_ai && alembic upgrade head
运行测试: cd hotel_ai && python -m pytest tests/ -v
代码检查: cd hotel_ai && ruff check .
类型检查: cd hotel_ai && mypy .
```

## Project Structure (目标结构)

```
hotel_ai/
├── main.py                    # FastAPI 入口
├── requirements.txt
├── alembic.ini
├── alembic/                   # 数据库迁移
├── .env
│
├── core/                      # 核心配置与基础设施
│   ├── config.py              # Settings (pydantic-settings)
│   ├── security.py            # 输入消毒 + 确认检测 + Staff 认证
│   ├── logging.py             # 日志配置
│   ├── lock.py                # 分布式锁
│   └── exceptions.py          # 业务异常
│
├── models/                    # SQLAlchemy ORM 模型
│   ├── models.py              # 所有表定义
│   └── __init__.py
│
├── schemas/                   # Pydantic 请求/响应模型
│   ├── workspace.py           # [NEW] WorkspaceRequest / WorkspaceResponse
│   ├── room.py
│   ├── booking.py
│   ├── checkin.py
│   ├── guest.py
│   └── __init__.py
│
├── api/                       # FastAPI 路由
│   ├── workspace.py           # [NEW] /workspace/command (替代 chat.py)
│   ├── rooms.py               # /rooms
│   ├── bookings.py            # /bookings
│   ├── checkin.py             # /checkin
│   ├── audit.py               # [NEW] /audit 操作日志查询
│   ├── staff.py               # [NEW] /staff 员工认证
│   ├── deps.py                # 依赖注入
│   └── __init__.py
│
├── agents/                    # LangGraph Agent 层
│   ├── graph.py               # 工作流图定义 (重写)
│   ├── state.py               # AgentState (扩展操作状态机)
│   ├── llm.py                 # LLM 调用
│   ├── router.py              # Agent 入口
│   ├── nodes.py               # 节点实现 (重写)
│   ├── prompts.py             # 前台操作 Prompt (重写)
│   ├── permissions.py         # Tool 权限 (增强)
│   ├── rag.py                 # RAG 知识库
│   ├── result_formatter.py    # 结果格式化
│   └── __init__.py
│
├── tools/                     # Tool 层
│   ├── base.py                # ToolResult / ToolContext
│   ├── query_tool.py          # 查询 (READ_ONLY)
│   ├── booking_tool.py        # 预订 (NEEDS_CONFIRM)
│   ├── checkin_tool.py        # 入住 (NEEDS_CONFIRM)
│   ├── checkout_tool.py       # 退房 (NEEDS_CONFIRM)
│   ├── room_status_tool.py    # [NEW] 房态变更 (NEEDS_CONFIRM)
│   ├── cancel_booking_tool.py # [NEW] 取消预订 (NEEDS_CONFIRM)
│   └── __init__.py
│
├── services/                  # 业务逻辑层
│   ├── room_service.py
│   ├── guest_service.py
│   ├── booking_service.py
│   ├── checkin_service.py
│   ├── checkout_service.py
│   ├── audit_service.py       # [NEW] 操作日志服务
│   └── __init__.py
│
├── crud/                      # 数据访问层
│   ├── base.py
│   ├── room.py
│   ├── booking.py
│   ├── checkin.py
│   ├── guest.py
│   ├── payment.py
│   ├── conversation.py
│   ├── audit_log.py           # [NEW]
│   └── __init__.py
│
├── db/                        # 数据库基础设施
│   ├── session.py             # SessionLocal / get_db
│   ├── redis.py               # Redis 客户端
│   └── __init__.py
│
├── frontend/                  # React 前端
│   ├── src/
│   │   ├── pages/
│   │   │   └── WorkspacePage.jsx   # [NEW] 替代 ChatPage
│   │   ├── components/
│   │   │   ├── workspace/          # [NEW]
│   │   │   │   ├── RoomPanel.jsx        # 左侧：房态面板
│   │   │   │   ├── CommandChat.jsx      # 中间：AI 操作聊天区
│   │   │   │   ├── ResultPanel.jsx      # 右侧：订单详情/操作结果
│   │   │   │   ├── ConfirmDialog.jsx    # 二次确认弹窗
│   │   │   │   ├── AuditLogPanel.jsx    # 操作日志面板
│   │   │   │   ├── OperationCard.jsx    # AI 操作结果卡片
│   │   │   │   └── CommandInput.jsx     # 指令输入栏
│   │   │   ├── rooms/RoomCard.jsx
│   │   │   ├── booking/BookingCard.jsx
│   │   │   └── layout/
│   │   │       └── WorkspaceHeader.jsx  # [NEW]
│   │   ├── hooks/
│   │   │   └── useWorkspace.js          # [NEW] 替代 useChat
│   │   ├── services/api.js
│   │   ├── store/workspaceStore.jsx     # [NEW]
│   │   └── main.jsx
│   └── package.json
│
├── tests/                     # [NEW] 测试
│   ├── test_agents/
│   ├── test_tools/
│   ├── test_services/
│   └── test_api/
│
└── docs/
    └── SPEC_FRONT_DESK_COPILOT.md  # 本文件
```

## 核心架构：三层布局 + 五阶段操作状态机

### 前端三栏布局

```
┌──────────────────┬────────────────────────┬──────────────────┐
│   左侧 (w-72)    │     中间 (flex-1)       │  右侧 (w-80)     │
│                  │                        │                  │
│  📊 房态面板      │  💬 AI 操作聊天区       │  📋 操作结果卡片  │
│                  │                        │                  │
│  • 可用 (绿色)   │  "给张浩办理301入住"     │  入住成功         │
│  • 占用 (红色)   │  ─────────────────     │  ┌──────────┐   │
│  • 清洁 (黄色)   │  🤖 检测到入住操作      │  │ 张浩      │   │
│  • 维修 (灰色)   │  ┌──────────────┐      │  │ 301       │   │
│                  │  │ 确认办理入住？ │      │  │ 商务大床房 │   │
│  • 楼层筛选      │  │ [确认] [取消] │      │  └──────────┘   │
│                  │  └──────────────┘      │                  │
│                  │                        │  📜 操作日志      │
│                  │                        │  • 14:30 张三    │
│                  │                        │    办理了302入住  │
└──────────────────┴────────────────────────┴──────────────────┘
```

### 操作状态机 (OperationStateMachine)

```
IDLE
  ↓ (前台输入指令)
EXTRACTING          ← AI 正在从自然语言中提取参数
  ↓
AWAITING_CONFIRM    ← 展示确认卡片，等待前台点击
  ↓ (前台点击"确认")
EXECUTING           ← 执行中 (带 loading 动画)
  ↓
SUCCESS / FAILED    ← 展示结果卡片
  ↓
IDLE                ← 准备接收下一条指令
```

### LangGraph 工作流 (重构后)

```
START
  ↓
classify_intent     ← 一级分类: QUERY / BOOKING / CHECKIN / CHECKOUT / CANCEL / ROOM_STATUS
  ↓
┌─ QUERY ─────────────────→ query_node → END
│  (只读: 查房态/政策/宾客信息)
│
└─ WRITE_ACTION ──→ extract_params_node  ← 从自然语言提取结构化参数
                      ↓
                    confirmation_node     ← 门控: 展示确认卡片
                      ↓
                    ┌─ 确认 → execute_node → audit_log_node → END
                    └─ 取消 → END
```

## 数据模型变更

### 新增: 操作审计日志表 (audit_logs)

```python
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id            UUID PK
    staff_id      UUID FK → staffs.id    # 操作员工
    staff_name    String                  # 冗余: 员工姓名
    action        String                  # booking / checkin / checkout / cancel / room_status
    target_type   String                  # booking / room / guest
    target_id     UUID                    # 目标记录 ID
    detail        JSON                    # 结构化操作详情
    status        String                  # success / failed / cancelled
    ip_address    String                  # 操作 IP
    created_at    DateTime
```

### Staff 模型变更

现有 `staffs` 表已有 `username` / `password_hash` / `full_name` / `role` / `is_active`，需新增 `phone` 字段用于短信验证码登录：

```python
# 在 Staff 模型新增字段
phone = Column(String(20), unique=True, comment="手机号（用于验证码登录）")
```

### 新增: 短信验证码表 (verification_codes)

```python
class VerificationCode(Base):
    __tablename__ = "verification_codes"

    id            UUID PK
    phone         String(20)    # 目标手机号
    code          String(6)     # 6 位数字验证码
    purpose       String(20)    # "login" | "reset_password"
    is_used       Boolean default=False
    expires_at    DateTime      # 有效期 5 分钟
    created_at    DateTime
```

### 新增: Staff 会话表 (staff_sessions)

```python
class StaffSession(Base):
    __tablename__ = "staff_sessions"

    id            UUID PK
    staff_id      UUID FK → staffs.id
    token         String(128) unique       # 会话 token
    is_active     Boolean default=True
    expires_at    DateTime
    created_at    DateTime
```

### 员工认证流程

```
前台输入手机号
  ↓
POST /staff/send-code  { phone }
  ↓
系统生成 6 位验证码，有效期 5 分钟
（开发环境打印到控制台，生产环境对接阿里云短信服务）
  ↓
前台输入验证码
  ↓
POST /staff/verify-code  { phone, code }
  ↓
验证通过 → 创建 StaffSession，返回 token
  ↓
后续请求携带 token (Authorization: Bearer <token>)
```

### 现有表变更

- **Conversation 表**: `session_id` 改为关联 `staff_sessions.id`，新增 `staff_id` 字段
- **Booking / CheckinRecord / Payment 表**: `created_by` 已在引用 `staffs.id`，无需变更
- **RoomStatus 表**: `changed_by` 已在引用 `staffs.id`，无需变更

## API 重构

### 删除的端点
- `POST /chat` → 替换为 `POST /workspace/command`

### 新增端点

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/workspace/command` | 前台指令入口（替代 /chat） |
| POST | `/workspace/confirm` | 确认操作执行 |
| POST | `/workspace/cancel` | 取消待确认操作 |
| POST | `/staff/send-code` | 发送短信验证码 |
| POST | `/staff/verify-code` | 验证码校验 + 登录 |
| POST | `/staff/logout` | 员工登出 |
| GET  | `/staff/me` | 当前员工信息 |
| GET  | `/audit` | 操作日志列表 |
| GET  | `/audit/{id}` | 操作日志详情 |

### WorkspaceRequest / WorkspaceResponse

```python
class WorkspaceRequest(BaseModel):
    command: str                        # 自然语言指令
    staff_id: str                       # 当前员工 ID
    staff_name: str                     # 冗余: 员工姓名
    idempotency_key: str | None = None  # 幂等键


class WorkspaceResponse(BaseModel):
    status: str              # "completed" | "awaiting_confirmation" | "executing" | "failed"
    intent: str              # booking / checkin / checkout / query / cancel / room_status
    message: str             # 人类可读的消息
    confirmation: dict | None   # 确认卡片数据 (当 status="awaiting_confirmation")
    result_card: dict | None    # 操作结果卡片 (当 status="completed")
    tool_data: dict          # 结构化数据
```

## 代码风格

```python
# ✅ 好的范例
class WorkspaceService:
    """处理前台工作台指令。"""

    def __init__(self, db: Session, staff_id: str, staff_name: str):
        self.db = db
        self.staff_id = staff_id
        self.staff_name = staff_name

    def execute_command(self, command: str) -> WorkspaceResponse:
        result = route_intent(
            command,
            staff_id=self.staff_id,
            staff_name=self.staff_name,
        )
        return self._build_response(result)


# ❌ 不好的范例
class WorkspaceService:
    """这个类是用来处理前台工作台的所有指令的，包括预订、入住、退房等等

    使用方法：
        svc = WorkspaceService(db, staff_id, staff_name)
        response = svc.execute_command(command)
    """
    def execute_command(self, command):
        # 先判断是不是预订
        if "预订" in command or "订" in command:
            # 预订逻辑...
            pass
```

### 命名约定
- 文件: `snake_case.py`
- 类: `PascalCase`
- 函数/变量: `snake_case`
- React 组件: `PascalCase.jsx`
- 常量: `UPPER_SNAKE_CASE`

## 测试策略

- **框架**: pytest + pytest-asyncio (后端) / Vitest (前端)
- **测试位置**: `tests/` 目录，镜像源码结构
- **覆盖目标**: 80%+ 对 core / agents / tools / services
- **测试级别**:
  - 单元测试: Tool 层、Service 层、权限检查
  - 集成测试: API 端点、LangGraph 工作流
  - E2E: 关键用户旅程（预订→入住→退房）

## Boundaries

- **Always do:**
  - 所有写操作必须经过确认门控
  - 所有操作记录到 audit_log
  - 输入消毒后再进入 LLM
  - Tool 返回结构化数据，Agent 负责自然语言
  - 幂等性保护（idempotency_key）

- **Ask first:**
  - 数据库 schema 变更
  - 新增依赖
  - 修改 LangGraph 图拓扑
  - 修改 Tool 权限级别

- **Never do:**
  - 提交密钥到代码仓库
  - 跳过确认门控执行写操作
  - 删除 audit_log 记录
  - AI 直接访问数据库（必须通过 Tool → Service → Repository 链路）
  - 在 Prompt 中硬编码酒店政策（应从知识库加载）

## Success Criteria

1. **前台指令理解准确率 ≥ 95%**: "给张浩办301入住" → 正确识别为 checkin + 张浩 + 301
2. **二次确认覆盖率 100%**: 所有写操作（预订/入住/退房/取消/房态变更）必须经过确认
3. **操作审计完整性 100%**: 每次写操作都有 audit_log 记录，含 staff_id / action / target / result
4. **三栏布局可用**: 左侧房态面板实时刷新，中间聊天区正常工作，右侧结果卡片正确渲染
5. **操作卡片准确性 100%**: 成功卡片的房间号/姓名/房型必须与数据库实际写入一致
6. **API 响应时间 P95 < 3s**: 不含 LLM 调用延迟
7. **前端构建零错误**: `npm run build` 成功

## Decisions Log

| # | 问题 | 决策 | 日期 |
|---|------|------|------|
| 1 | 员工认证方式 | 手机号 + 短信验证码（开发环境控制台输出，生产对接阿里云短信） | 2026-06-21 |
| 2 | 房态面板刷新方式 | WebSocket 实时推送 | 2026-06-21 |
| 3 | 前端适配范围 | 仅桌面端（宽屏 ≥1280px） | 2026-06-21 |
| 4 | 多员工并发冲突提示 | 不需要（乐观锁已覆盖，静默重试即可） | 2026-06-21 |
| 5 | 种子数据 | 不使用 seed_hotel.sql，生成新的 seed 脚本 | 2026-06-21 |
