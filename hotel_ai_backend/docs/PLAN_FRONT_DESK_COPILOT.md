# Implementation Plan: AI 酒店前台工作台

## 架构依赖关系

```
数据库迁移 (A)
  ↓
基础设施层 (B): 认证 + WebSocket + 审计日志
  ↓
Agent 层 (C): Prompt + 权限 + 状态机 + 工作流
  ↓
API 层 (D): /workspace/* + /staff/* + /audit + WS
  ↓
前端层 (E): 三栏工作台 + 认证页面
  ↓
清理 & 测试 (F)
```

## 风险与缓解

| 风险 | 影响 | 缓解 |
|------|------|------|
| LLM 意图识别准确率下降 | 前台无法正常使用 | 保留安全网关键词机制，增加前台场景测试用例 |
| WebSocket 连接不稳定 | 房态面板数据过时 | 增加轮询降级机制（30s 间隔） |
| 确认机制过于频繁 | 前台操作效率降低 | 智能确认：单一明确指令可配置跳过确认 |
| 重构期间功能不可用 | 开发阻塞 | 每个 Phase 完成后验证核心链路 |

---

## Phase A: 数据库层变更

### A1. 创建 Alembic 迁移

```
新增字段:
  - staffs.phone (String 20, unique)

新增表:
  - verification_codes (验证码)
  - staff_sessions (员工会话)
  - audit_logs (操作审计日志)

变更:
  - conversations 新增 staff_id 字段
```

### A2. 生成新种子数据

```
替换 seed_hotel.sql:
  - 3 个员工账号（admin / front_desk / housekeeping）
  - 3 种房型（行政大床房 / 商务双床房 / 豪华套房）
  - 12 个房间（3层×4间，各房型均匀分布）
  - 2 个已有预订的宾客
  - 1 个已入住的宾客
  - 酒店配置（WiFi / 退房时间 / 押金政策等）
```

---

## Phase B: 后端基础设施

### B1. 员工认证系统
- `core/security.py` 新增：JWT token 生成/验证、验证码生成
- `services/staff_service.py` [NEW]: send_code / verify_code / get_current_staff
- `api/staff.py` [NEW]: /send-code /verify-code /logout /me
- `api/deps.py` 新增：`get_current_staff` 依赖注入

### B2. WebSocket 房态推送
- `api/ws.py` [NEW]: WebSocket endpoint `/ws/rooms`
- RoomService 新增房态变更时广播能力
- Redis pub/sub 作为 WebSocket 后端（多进程支持）

### B3. 操作审计日志
- `models/models.py` 新增 AuditLog 模型
- `crud/audit_log.py` [NEW]
- `services/audit_service.py` [NEW]: log_action() / query_logs()
- 所有 Tool 执行后自动记录审计日志

---

## Phase C: Agent 层重构

### C1. Prompt 重写
- `INTENT_CLASSIFY_PROMPT` → 改为前台指令场景（"给张浩办理入住" / "退掉301" / "查305房态"）
- 新增 `FRONT_DESK_SYSTEM_PROMPT`（替换 chat 的 system prompt）
- 删除所有面向住客的 Prompt 模板
- `CONFIRMATION_MESSAGES` → 改为企业内部确认风格

### C2. 权限层增强
- 新增 `confirm_action()` 显式确认函数
- 新增 `CANCEL_BOOKING` 权限级别
- 权限映射表新增 `cancel_booking_tool` / `room_status_tool`

### C3. AgentState 扩展
- 新增操作状态机字段: `operation_status: "idle" | "extracting" | "awaiting_confirm" | "executing" | "success" | "failed"`
- 新增 `staff_id` / `staff_name` 字段（贯穿整个工作流）
- 新增 `confirmation_card: dict` 字段（结构化确认数据）

### C4. LangGraph 工作流重构
- `intent_node` → 识别前台指令意图（booking / checkin / checkout / query / cancel / room_status）
- `extract_params_node` [NEW] → 从自然语言提取结构化参数
- `confirmation_node` → 生成确认卡片（替代文本确认）
- `execute_node` [NEW] → 统一执行入口，根据 intent 路由到具体 Tool
- `audit_node` [NEW] → 记录审计日志
- 删除旧的 `query_node` / `booking_node` / `checkin_node` / `checkout_node` 独立路由，合并到统一 execute_node

新的图拓扑：
```
START → classify_intent
  ├─ QUERY → query_node → END
  └─ WRITE → extract_params → confirmation
                ├─ 确认 → execute → audit_log → END
                └─ 取消 → audit_log(cancelled) → END
```

### C5. 新增 Tool
- `CancelBookingTool` → 取消预订
- `RoomStatusTool` → 变更房态（清洁/维修标记）

---

## Phase D: API 层重构

### D1. 工作台 API
- 删除 `api/chat.py` → 替换为 `api/workspace.py`
- `POST /workspace/command` → 接收前台自然语言指令
- `POST /workspace/confirm` → 确认待执行操作
- `POST /workspace/cancel` → 取消待执行操作

### D2. 审计日志 API
- `GET /audit` → 审计日志列表（支持分页、按员工/操作类型筛选）
- `GET /audit/{id}` → 审计日志详情

### D3. 数据 API（保留并增强）
- `GET /rooms` → 房间列表（保持不变）
- `GET /bookings` → 预订列表（保持不变）
- `GET /guests` → [NEW] 宾客列表

### D4. WebSocket API
- `WS /ws/rooms` → 房态实时推送

---

## Phase E: 前端重构

### E1. 认证页面
- `pages/LoginPage.jsx` [NEW]: 手机号输入 → 验证码输入 → 登录
- `context/AuthContext.jsx` [NEW]: token 管理 + 自动刷新

### E2. 三栏工作台页面
- `pages/WorkspacePage.jsx` [NEW]: 替代 ChatPage

### E3. 左侧：房态面板
- `components/workspace/RoomPanel.jsx`
- 按楼层分组展示
- 颜色标识状态（绿=可用 / 红=占用 / 黄=清洁 / 灰=维修）
- WebSocket 实时更新
- 点击房间可快速填充指令（如"查301详情"）

### E4. 中间：AI 操作聊天区
- `components/workspace/CommandChat.jsx`
- 展示指令历史和 AI 响应
- `components/workspace/CommandInput.jsx`: 指令输入栏（placeholder: "输入前台指令，如：给张浩办理301入住"）
- `components/workspace/ConfirmDialog.jsx`: 二次确认弹窗（模态框，非内联按钮）
- 快捷指令按钮组

### E5. 右侧：操作结果 + 日志面板
- `components/workspace/ResultPanel.jsx`
- `components/workspace/OperationCard.jsx`: 操作结果卡片（成功=绿色边框 / 失败=红色边框）
- `components/workspace/AuditLogPanel.jsx`: 操作日志时间线

### E6. 状态管理
- `store/workspaceStore.jsx` [NEW]: 替代 chatStore
- 管理: commandHistory / operationState / roomData / auditLogs / staffInfo

### E7. 删除旧文件
- 删除 `pages/ChatPage.jsx`
- 删除 `components/chat/ChatBox.jsx`
- 删除 `components/chat/MessageBubble.jsx`
- 删除 `components/chat/InputBar.jsx`
- 删除 `components/chat/AgentStatus.jsx`
- 删除 `components/layout/Sidebar.jsx`
- 删除 `components/layout/Header.jsx`
- 删除 `hooks/useChat.js`
- 删除 `hooks/useAutoScroll.js`
- 删除 `store/chatStore.jsx`

---

## Phase F: 清理 & 测试 & 文档

### F1. 代码清理
- 删除 `api/chat.py`
- 删除 `schemas/chat.py`
- 删除面向住客的 Prompt 模板
- 清理未使用的导入和依赖

### F2. 测试
- `tests/test_agents/test_intent_classify.py`: 前台指令意图识别
- `tests/test_agents/test_confirm_flow.py`: 确认流程
- `tests/test_tools/test_booking_tool.py`: 预订工具
- `tests/test_tools/test_checkin_tool.py`: 入住工具
- `tests/test_tools/test_checkout_tool.py`: 退房工具
- `tests/test_api/test_workspace.py`: 工作台 API
- `tests/test_api/test_staff_auth.py`: 员工认证

### F3. 文档
- 更新 README（如存在）
- 验证 SPEC 与最终实现一致

---

## 验证检查点

| 检查点 | 验证方式 | Phase |
|--------|---------|-------|
| 数据库迁移成功 | `alembic upgrade head` 无错误 | A |
| 种子数据可加载 | `python seed/seed.py` 成功 | A |
| 员工认证流程通 | curl /send-code → /verify-code → 获取 token | B |
| WebSocket 连接成功 | wscat 连接 /ws/rooms，房态变更时收到推送 | B |
| Agent 意图识别正确 | 10+ 条前台指令测试用例通过 | C |
| 确认门控工作 | 写操作必须确认才执行 | C |
| 审计日志记录 | 操作后 audit_logs 表有记录 | C |
| API 端点响应正确 | curl /workspace/command 返回正确格式 | D |
| 前端登录页可用 | 手机号 → 验证码 → 进入工作台 | E |
| 三栏布局渲染 | 左侧房态 / 中间聊天 / 右侧结果 | E |
| 完整用户旅程 | 登录 → 查房态 → 预订 → 入住 → 退房 | F |
