# Tasks: AI 酒店前台工作台

## 依赖关系

```
A1 → A2
      ↓
B1 → B2 → B3
      ↓
C1 → C2 → C3 → C4 → C5
                      ↓
                D1 → D2 → D3 → D4
                      ↓
                E1 → E2 → E3 → E4 → E5 → E6
                      ↓
                F1 → F2 → F3
```

---

## Phase A: 数据库层变更

### A1. 创建 Alembic 迁移

- [ ] Task: 新增 staffs.phone 字段 + 新建 verification_codes / staff_sessions / audit_logs 表
  - Acceptance: `alembic upgrade head` 成功执行，所有新字段和表存在
  - Verify: `alembic upgrade head && alembic check`
  - Files: `models/models.py`, `alembic/versions/`

### A2. 生成新种子数据

- [ ] Task: 编写 seed.py，生成 3 个员工 / 3 种房型 / 12 个房间 / 酒店配置
  - Acceptance: `python seed/seed.py` 成功插入所有数据
  - Verify: 查询数据库确认记录数正确
  - Files: `seed/seed.py`

---

## Phase B: 后端基础设施

### B1. 员工认证系统

- [ ] Task: 实现手机号验证码登录流程（send-code / verify-code / JWT token / 认证中间件）
  - Acceptance: 完整认证流程可用（发送验证码 → 校验 → 获取 token → 访问受保护接口）
  - Verify: `pytest tests/test_api/test_staff_auth.py -v`
  - Files: `core/security.py`, `services/staff_service.py`, `api/staff.py`, `api/deps.py`, `schemas/staff.py`

### B2. WebSocket 房态推送

- [ ] Task: 实现 WebSocket 端点 /ws/rooms，通过 Redis pub/sub 广播房态变更
  - Acceptance: 客户端连接 WebSocket 后，房态变更时收到推送消息
  - Verify: 使用 wscat 或浏览器连接，确认收到实时推送
  - Files: `api/ws.py`, `services/room_service.py`, `main.py`

### B3. 操作审计日志

- [ ] Task: 实现 AuditService + AuditLog CRUD + 所有 Tool 执行后自动记录
  - Acceptance: 每次 Tool 执行后 audit_logs 表有对应记录
  - Verify: 执行一次预订操作后查询 audit_logs 表
  - Files: `crud/audit_log.py`, `services/audit_service.py`, `tools/base.py`

---

## Phase C: Agent 层重构

### C1. Prompt 重写

- [ ] Task: 重写所有 Prompt 模板：意图分类 / 宾客提取 / 确认消息 → 前台操作场景
  - Acceptance: 10 条前台指令测试全部返回正确意图（"给张浩办理301入住" → checkin）
  - Verify: `pytest tests/test_agents/test_intent_classify.py -v`
  - Files: `agents/prompts.py`

### C2. 权限层增强

- [ ] Task: 新增 CANCEL_BOOKING / ROOM_STATUS 权限级别 + confirm_action() 函数
  - Acceptance: 危险 Tool 未经确认调用时返回拒绝
  - Verify: 单元测试验证各权限级别行为
  - Files: `agents/permissions.py`

### C3. AgentState 扩展

- [ ] Task: AgentState 新增 operation_status / staff_id / staff_name / confirmation_card 字段
  - Acceptance: 新字段在 LangGraph 全链路可传递和访问
  - Verify: 在 graph.invoke() 后检查 state 中字段存在
  - Files: `agents/state.py`

### C4. LangGraph 工作流重构

- [ ] Task: 重构图为新的 5 节点拓扑（classify → extract → confirm → execute → audit）
  - Acceptance: 完整指令链路走通（输入 → 意图识别 → 参数提取 → 确认 → 执行 → 审计）
  - Verify: `pytest tests/test_agents/test_confirm_flow.py -v`
  - Files: `agents/graph.py`, `agents/nodes.py`, `agents/router.py`

### C5. 新增 Tool

- [ ] Task: 实现 CancelBookingTool + RoomStatusTool
  - Acceptance: 取消预订正确更新 booking.status；房态变更正确更新 room.status
  - Verify: 单元测试覆盖成功和失败路径
  - Files: `tools/cancel_booking_tool.py`, `tools/room_status_tool.py`

---

## Phase D: API 层重构

### D1. 工作台 API

- [ ] Task: 实现 /workspace/command + /workspace/confirm + /workspace/cancel
  - Acceptance: 完整的前台指令交互可用（发指令 → 收到确认卡片 → 确认 → 执行 → 返回结果卡片）
  - Verify: curl 测试完整链路
  - Files: `api/workspace.py`, `schemas/workspace.py`

### D2. 审计日志 API

- [ ] Task: 实现 GET /audit（分页+筛选）+ GET /audit/{id}
  - Acceptance: 可查询审计日志列表，支持按员工/操作类型筛选
  - Verify: curl 测试查询接口
  - Files: `api/audit.py`

### D3. 宾客列表 API

- [ ] Task: 实现 GET /guests
  - Acceptance: 返回宾客列表
  - Verify: curl 测试
  - Files: `api/guests.py`

### D4. 数据 API 整合注册

- [ ] Task: 在 main.py 注册所有新路由和 WebSocket 端点，删除 chat 路由
  - Acceptance: 所有新端点可访问，旧 /chat 端点已移除
  - Verify: `uvicorn main:app` 后访问 /docs 确认路由列表
  - Files: `main.py`

---

## Phase E: 前端重构

### E1. 认证页面 + AuthContext

- [ ] Task: 实现 LoginPage（手机号 → 验证码 → 登录）+ AuthContext 状态管理
  - Acceptance: 登录成功后进入工作台，token 持久化到 localStorage
  - Verify: 浏览器操作完整登录流程
  - Files: `frontend/src/pages/LoginPage.jsx`, `frontend/src/context/AuthContext.jsx`

### E2. 三栏工作台页面框架

- [ ] Task: 实现 WorkspacePage 三栏布局 + WorkspaceHeader
  - Acceptance: 页面渲染为左(72) / 中(flex-1) / 右(80) 三栏
  - Verify: 浏览器检查布局
  - Files: `frontend/src/pages/WorkspacePage.jsx`, `frontend/src/components/layout/WorkspaceHeader.jsx`

### E3. 左侧：房态面板

- [ ] Task: 实现 RoomPanel（按楼层分组 / 颜色状态 / WebSocket 实时更新 / 点击填充指令）
  - Acceptance: 房态实时更新，点击房间快速填充指令
  - Verify: 浏览器检查 WebSocket 连接和渲染
  - Files: `frontend/src/components/workspace/RoomPanel.jsx`

### E4. 中间：AI 操作聊天区 + 确认弹窗

- [ ] Task: 实现 CommandChat + CommandInput + ConfirmDialog
  - Acceptance: 输入指令 → AI 响应 → 确认弹窗 → 确认后执行 → 显示结果
  - Verify: 浏览器操作完整指令链路
  - Files: `frontend/src/components/workspace/CommandChat.jsx`, `CommandInput.jsx`, `ConfirmDialog.jsx`

### E5. 右侧：操作结果 + 日志面板

- [ ] Task: 实现 ResultPanel + OperationCard + AuditLogPanel
  - Acceptance: 操作结果卡片正确展示，操作日志时间线正确
  - Verify: 浏览器检查渲染效果
  - Files: `frontend/src/components/workspace/ResultPanel.jsx`, `OperationCard.jsx`, `AuditLogPanel.jsx`

### E6. 状态管理 + API 对接

- [ ] Task: 实现 workspaceStore + useWorkspace hook + api.js 更新
  - Acceptance: 前端完整对接所有新 API 端点
  - Verify: 浏览器操作完整用户旅程
  - Files: `frontend/src/store/workspaceStore.jsx`, `frontend/src/hooks/useWorkspace.js`, `frontend/src/services/api.js`

---

## Phase F: 清理 & 测试 & 文档

### F1. 代码清理

- [ ] Task: 删除旧文件（chat 相关前端组件 / api/chat.py / schemas/chat.py / 旧 Prompt）
  - Acceptance: 所有旧代码已删除，项目无引用错误
  - Verify: `python -c "from main import app"` 和 `npm run build` 均成功
  - Files: 所有带删除标记的文件

### F2. 测试编写

- [ ] Task: 编写单元测试和集成测试
  - Acceptance: `pytest tests/ -v` 通过，覆盖率 ≥ 80%（core/agents/tools/services）
  - Verify: `pytest tests/ -v --cov`
  - Files: `tests/` 目录

### F3. 文档更新

- [ ] Task: 更新 CLAUDE.md 或其他项目文档
  - Acceptance: 文档反映新架构
  - Verify: 阅读文档确认准确
  - Files: `CLAUDE.md` (如存在)
