# 云栖智慧酒店 AI 前台 — 项目架构说明文档

> 版本：1.0.0 | 最后更新：2026-06-20

---

## 1. 项目概述

**AI Hotel Front Desk MVP** 是一套基于大语言模型（LLM）的酒店前台智能助手系统。用户通过自然语言对话即可完成预订、入住、退房和政策咨询，系统通过 LangGraph 多智能体编排自动识别意图、提取关键信息并执行业务操作。

### 1.1 核心能力

| 能力 | 说明 |
|------|------|
| 智能预订 | 自然语言描述需求 → 意图识别 → 信息提取 → 自动预订 |
| 入住办理 | 对话式入住，自动关联预订记录，支持证件登记 |
| 退房结算 | 对话式退房，自动结算、释放房间并记录支付 |
| 政策咨询 | 基于 RAG（检索增强生成）的酒店政策知识问答 |
| 对话持久化 | 会话历史支持跨轮次上下文记忆（PostgreSQL + Redis 双写） |

### 1.2 技术栈总览

| 层级 | 技术选型 | 版本 |
|------|----------|------|
| Web 框架 | FastAPI | 0.115 |
| ASGI 服务器 | Uvicorn | 0.34 |
| ORM | SQLAlchemy | 2.0 |
| 数据校验 | Pydantic v2 | 2.11 |
| 数据库 | PostgreSQL（生产） / SQLite（本地） | — |
| 缓存 / 分布式锁 | Redis | 5.0 |
| AI 编排 | LangGraph | 1.2 |
| LLM 服务 | 阿里云百炼（qwen3-max） | — |
| 嵌入模型 | text-embedding-v4（阿里云 DashScope） | — |
| 数据库迁移 | Alembic | 1.14 |
| 前端框架 | React 18 + Vite 6 | — |
| CSS 框架 | TailwindCSS 3 | — |
| Markdown 渲染 | react-markdown + remark-gfm | — |
| 配置管理 | pydantic-settings | 2.0 |

---

## 2. 系统架构

### 2.1 整体架构

```mermaid
graph TD
    subgraph 客户端
        A[React SPA<br/>:3000]
    end

    subgraph FastAPI 服务层 :8000
        B[HTTP 中间件<br/>日志 / 异常]
        C[rooms_router]
        D[bookings_router]
        E[checkin_router]
        F[chat_router]
    end

    subgraph AI 智能层
        G[LangGraph<br/>意图识别 → 路由 → 节点执行]
        H[DashScope LLM<br/>qwen3-max]
        I[RAG 检索<br/>text-embedding-v4]
    end

    subgraph 业务逻辑层
        J[Services<br/>预订 / 入住 / 退房 / 房间]
        K[Tools<br/>无状态工具执行器]
        L[CRUD Repositories]
    end

    subgraph 基础设施
        M[(PostgreSQL<br/>hotel_ai)]
        N[(Redis<br/>会话 / 分布式锁)]
        O[知识库<br/>hotel_policy.txt]
    end

    A -->|HTTP / REST| B
    B --> C
    B --> D
    B --> E
    B --> F
    F --> G
    G --> H
    G --> K
    K --> J
    J --> L
    L --> M
    F -.-> N
    K -.-> N
    I --> O
```

### 2.2 分层架构

```
┌─────────────────────────────────────────────────┐
│              前端 (React + Vite)                  │
│      ChatPage / RoomCard / BookingCard           │
├─────────────────────────────────────────────────┤
│              API 层 (FastAPI Router)              │
│   /rooms /book /bookings /checkin /checkout /chat│
├─────────────────────────────────────────────────┤
│          Pydantic Schemas (请求/响应校验)          │
├─────────────────────────────────────────────────┤
│         AI Agent 层 (LangGraph + LLM)            │
│   意图节点 → 路由节点 → 业务节点 → 工具执行        │
├─────────────────────────────────────────────────┤
│           Service 层 (业务逻辑编排)                │
│   BookingService / CheckinService / ...          │
├─────────────────────────────────────────────────┤
│           Repository 层 (数据访问)                 │
│   BaseRepository → GuestRepo / RoomRepo / ...    │
├─────────────────────────────────────────────────┤
│          基础设施 (DB / Redis / LLM)              │
│   PostgreSQL / Redis / DashScope                 │
└─────────────────────────────────────────────────┘
```

---

## 3. 目录结构

```
hotel_ai/
├── main.py                 # FastAPI 入口，路由注册，中间件
├── requirements.txt        # Python 依赖
├── alembic.ini             # 数据库迁移配置
├── .env                    # 环境变量（API KEY、数据库 URL 等）
│
├── core/                   # 核心基础设施
│   ├── config.py           # pydantic-settings 配置模型
│   ├── exceptions.py       # 业务异常层次结构
│   ├── lock.py             # 分布式锁（Redis / 本地线程锁降级）
│   └── logging.py          # 日志配置
│
├── db/                     # 数据库连接
│   ├── session.py          # SQLAlchemy 引擎 + SessionLocal
│   └── redis.py            # Redis 连接 + 会话读写
│
├── models/                 # SQLAlchemy ORM 模型（14 张表）
│   ├── __init__.py
│   └── models.py           # Guest / Staff / Room / Booking / ...
│
├── schemas/                # Pydantic 请求/响应模型
│   ├── booking.py          # BookingCreate / BookingOut
│   ├── checkin.py          # CheckinRequest / CheckoutRequest
│   ├── room.py             # RoomOut / RoomTypeOut
│   ├── chat.py             # ChatRequest / ChatResponse
│   └── guest.py            # GuestCreate / GuestOut
│
├── api/                    # FastAPI 路由
│   ├── chat.py             # POST /chat — AI 对话
│   ├── rooms.py            # GET /rooms — 房间列表
│   ├── bookings.py         # POST /book + GET /bookings
│   ├── checkin.py          # POST /checkin + POST /checkout
│   └── deps.py             # 依赖注入工厂
│
├── agents/                 # AI Agent 层（LangGraph）
│   ├── state.py            # HotelAgentState 类型定义
│   ├── graph.py            # 状态图构建（7 节点，5 边）
│   ├── nodes.py            # 节点实现（意图/路由/预订/入住/退房/查询）
│   ├── router.py           # 入口编排（记录加载 + 图调用 + 结果封装）
│   ├── llm.py              # LLM 客户端（OpenAI SDK → DashScope）
│   ├── prompts.py          # 提示词模板（意图分类 / 信息提取）
│   └── rag.py              # RAG 检索增强生成（嵌入 + 余弦相似度）
│
├── tools/                  # 工具执行器（AI Agent 调用）
│   ├── base.py             # ToolResult + ToolContext
│   ├── booking_tool.py     # 预订工具（含分布式锁）
│   ├── checkin_tool.py     # 入住工具
│   ├── checkout_tool.py    # 退房工具
│   └── query_tool.py       # RAG 查询工具
│
├── services/               # 业务服务层
│   ├── booking_service.py  # 预订业务逻辑
│   ├── checkin_service.py  # 入住业务逻辑
│   ├── checkout_service.py # 退房业务逻辑
│   ├── room_service.py     # 房间管理
│   └── guest_service.py    # 宾客管理
│
├── crud/                   # 数据访问仓库
│   ├── base.py             # 泛型基类 BaseRepository[T]
│   ├── booking.py          # BookingRepository
│   ├── checkin.py          # CheckinRepository
│   ├── room.py             # RoomRepository
│   ├── guest.py            # GuestRepository
│   ├── payment.py          # PaymentRepository
│   └── conversation.py     # ConversationRepository
│
├── seed/                   # 种子数据
│   └── data.py             # 房型/房间/员工/宾客/预订 初始化脚本
│
├── knowledge_base/         # 知识库文档
│   └── hotel_policy.txt   # 酒店政策全文（用于 RAG 检索）
│
├── alembic/                # 数据库迁移
│   ├── env.py
│   └── versions/
│
└── frontend/               # 前端 React 应用
    ├── package.json        # React 18 + Vite 6 + TailwindCSS 3
    ├── vite.config.js      # 含 API 代理配置（/api → :8000）
    ├── index.html
    ├── src/
    │   ├── main.jsx
    │   ├── App.jsx
    │   ├── index.css        # Tailwind 入口
    │   ├── pages/
    │   │   └── ChatPage.jsx # 主聊天页面
    │   ├── components/
    │   │   ├── chat/        # ChatBox / InputBar / MessageBubble / AgentStatus
    │   │   ├── layout/      # Header / Sidebar
    │   │   ├── rooms/       # RoomCard
    │   │   └── booking/     # BookingCard
    │   ├── hooks/
    │   │   ├── useChat.js   # 聊天核心逻辑
    │   │   └── useAutoScroll.js
    │   ├── services/
    │   │   └── api.js       # Axios HTTP 客户端
    │   ├── store/
    │   │   └── chatStore.jsx # 前端状态管理
    │   └── utils/
    │       └── constants.js
    └── dist/                # 构建产物
```

---

## 4. AI Agent 流程

### 4.1 LangGraph 状态图

```mermaid
graph TD
    START((START)) --> A[intent_node<br/>意图分类]
    A --> B[router_node<br/>意图路由]
    B -->|booking| C[booking_node<br/>预订处理]
    B -->|checkin| D[checkin_node<br/>入住处理]
    B -->|checkout| E[checkout_node<br/>退房处理]
    B -->|query| F[query_node<br/>知识库查询]
    C --> END((END))
    D --> END
    E --> END
    F --> END
```

### 4.2 请求处理全流程

```
用户输入: "我叫张三，想订房间"
     │
     ▼
┌──────────────────────────────────────┐
│ 1. POST /chat                       │
│    - 加载会话历史 (PG → Redis 降级)   │
│    - 调用 route_intent()            │
└──────────────────────────────────────┘
     │
     ▼
┌──────────────────────────────────────┐
│ 2. intent_node                      │
│    - 组装 INTENT_CLASSIFY_PROMPT    │
│    - 调用 LLM (qwen3-max)           │
│    - 返回: booking                  │
└──────────────────────────────────────┘
     │
     ▼
┌──────────────────────────────────────┐
│ 3. router_node                      │
│    - 校验意图合法性                  │
│    - 路由 → booking_node            │
└──────────────────────────────────────┘
     │
     ▼
┌──────────────────────────────────────┐
│ 4. booking_node                     │
│    - 调用 LLM 提取宾客信息           │
│      {user_name, room_number, phone} │
│    - 调用 BookingTool.execute()     │
└──────────────────────────────────────┘
     │
     ▼
┌──────────────────────────────────────┐
│ 5. BookingTool                      │
│    - 获取分布式锁 (Redis)            │
│    - 调用 BookingService            │
│    - 乐观锁更新房间状态              │
│    - 创建预订记录                    │
└──────────────────────────────────────┘
     │
     ▼
┌──────────────────────────────────────┐
│ 6. 返回 ChatResponse                │
│    - intent: "booking"              │
│    - result: "张三 已成功预订..."    │
│    - 持久化到 PG + Redis            │
└──────────────────────────────────────┘
```

### 4.3 状态定义

```python
class HotelAgentState(TypedDict):
    session_id: str                            # 会话标识
    user_input: str                            # 用户输入
    intent: str                                # 意图 (booking/checkin/checkout/query)
    result: str                                # 最终回复
    history: Annotated[list[dict], add]        # 对话历史 (Reducer: add)
    messages: Annotated[list[dict], add]       # Agent 中间消息 (Reducer: add)
```

### 4.4 RAG 检索流程

```
用户问题
   │
   ▼
load_knowledge()          ← hotel_policy.txt (92 行酒店政策)
   │
   ▼
按行分块 (chunks)
   │
   ▼
TextEmbedding 批量向量化   ← text-embedding-v4 (10条/批)
   │
   ▼
query_embedding ← 查询向量化
   │
   ▼
cosine_similarity 计算 Top-K (K=3)
   │
   ▼
拼接上下文 → LLM 回答
```

---

## 5. 并发控制策略

| 策略 | 实现位置 | 说明 |
|------|----------|------|
| 乐观锁 | Room / Booking / CheckinRecord 的 `version` 字段 | `UPDATE ... WHERE version = :expected` |
| 分布式锁 | `core/lock.py` → Redis `SET NX EX` | 预订时锁定房间号，10s 超时 |
| 本地锁降级 | `core/lock.py` → `threading.Lock` | Redis 不可用时自动降级为本地线程锁 |
| 房态日志追加 | `RoomStatus` 表只追加不修改 | 审计追踪，不可篡改 |

---

## 6. 会话持久化策略

```
每一轮对话完成后:
┌─────────────────────────────────────┐
│ 1. Redis 缓存 (内存，TTL 24h)       │
│    - 快速加载历史                    │
│    - 最多保留 50 轮                  │
│    - 失败时静默降级                  │
├─────────────────────────────────────┤
│ 2. PostgreSQL 持久化 (主存储)        │
│    - conversations 表 JSON 字段      │
│    - upsert 语义                    │
│    - 最多保留 50 轮                  │
└─────────────────────────────────────┘
```

---

## 7. 异常处理体系

```
HotelBaseException (基类，含 message + detail)
├── RoomNotFoundError           → HTTP 400
├── RoomNotAvailableError       → HTTP 400
├── GuestNotFoundError          → HTTP 400
├── BookingNotFoundError        → HTTP 400
├── CheckinNotFoundError        → HTTP 400
├── OptimisticLockError         → HTTP 400
├── DistributedLockError        → HTTP 400
└── IntentNotSupportedError     → HTTP 400

Tool 层: 永不抛异常，返回 ToolResult(success=False)
API 层: 捕获 HotelBaseException → HTTP 400
```

---

## 8. 设计原则

1. **分层解耦**：API → Schema → Agent → Tool → Service → Repository → DB，每层只依赖下一层
2. **Tool 永不抛异常**：所有 Tool.execute() 返回 ToolResult，避免 LangGraph 节点崩溃
3. **Agent 不直接访问数据库**：通过 Tool → Service → Repository 链路
4. **乐观锁 + 分布式锁双保险**：并发预订场景下保证数据一致性
5. **可观测性**：全链路日志（请求 → 意图 → 节点 → 结果 + 耗时）
6. **优雅降级**：Redis 不可用时自动切换本地锁和空历史
