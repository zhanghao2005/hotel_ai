# AI Hotel Front Desk MVP — 智能酒店前台助手

基于大语言模型（LLM）的酒店前台智能工作台。前台员工用自然语言下达指令，AI 自动识别意图、提取关键信息并执行业务操作，支持**预订、入住、退房、房态查询、政策咨询**等日常前台工作。

## 技术栈

| 层级 | 技术 | 版本 |
|------|------|------|
| Web 框架 | FastAPI | 0.115 |
| ASGI 服务器 | Uvicorn | 0.34 |
| ORM | SQLAlchemy | 2.0 |
| 数据校验 | Pydantic v2 | 2.11 |
| AI 编排 | LangGraph | 1.2 |
| LLM 服务 | 阿里云百炼 (Qwen3-Max) | — |
| 嵌入模型 | text-embedding-v4 | — |
| 数据库 | PostgreSQL（生产）/ SQLite（本地） | — |
| 缓存 | Redis | 5.0 |
| 数据库迁移 | Alembic | 1.14 |
| 前端框架 | React 18 + Vite 6 | — |
| CSS 框架 | TailwindCSS 3 | — |

## 快速开始

### 环境要求

- Python 3.11+
- Node.js 18+
- PostgreSQL 14+（生产）或使用 SQLite（本地开发）
- Redis（可选，本地开发可不装，自动降级）

### 1. 克隆项目

```bash
git clone https://github.com/zhanghao2005/hotel_ai.git
cd hotel_ai
```

### 2. 后端搭建

```bash
cd hotel_ai_backend

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env，填入你的阿里云百炼 API Key 和数据库连接信息

# 数据库迁移
alembic upgrade head

# 启动后端
uvicorn main:app --reload --port 8000
```

### 3. 前端搭建

```bash
cd hotel_ai_frontend

# 安装依赖
npm install

# 启动开发服务器
npm run dev
```

前端运行在 `http://localhost:3000`，后端运行在 `http://localhost:8000`。

API 文档自动生成在 `http://localhost:8000/docs`。

### 4. 环境变量说明

在 `hotel_ai_backend/.env` 中配置：

```env
# 阿里云百炼 API
DASHSCOPE_API_KEY=你的API_KEY
DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_MODEL=qwen3-max
EMBEDDING_MODEL=text-embedding-v4

# 数据库（二选一）
DATABASE_URL=sqlite:///./hotel.db                                    # 本地开发
DATABASE_URL=postgresql://user:password@localhost:5432/hotel_ai      # 生产

# Redis（可选）
REDIS_HOST=localhost
REDIS_PORT=6379
```

## 项目结构

```
hotel_ai/
├── hotel_ai_backend/
│   ├── main.py                 # FastAPI 入口
│   ├── requirements.txt        # Python 依赖
│   ├── alembic.ini             # 数据库迁移配置
│   ├── core/                   # 配置、安全、日志、分布式锁
│   ├── db/                     # PostgreSQL / Redis 连接
│   ├── models/                 # SQLAlchemy ORM 模型
│   ├── schemas/                # Pydantic 请求/响应模型
│   ├── api/                    # FastAPI 路由
│   ├── agents/                 # LangGraph AI Agent 层
│   ├── tools/                  # 工具执行器
│   ├── services/               # 业务逻辑层
│   ├── crud/                   # 数据访问层
│   ├── seed/                   # 种子数据
│   └── knowledge_base/         # 酒店政策知识库
├── hotel_ai_frontend/
│   ├── src/
│   │   ├── pages/              # 页面组件
│   │   ├── components/         # UI 组件（工作台/房态/预订）
│   │   ├── hooks/              # 自定义 Hooks
│   │   ├── services/           # API 客户端
│   │   └── store/              # 状态管理
│   ├── package.json
│   └── vite.config.js
└── seed_hotel.sql              # 数据库初始化 SQL
```

## 核心功能

### 智能指令识别

前台用自然语言输入指令，AI 自动分类意图：

- **查询**: "301房间什么状态？" → 查询房态
- **预订**: "帮张三订一间商务大床房" → 提取参数 → 确认 → 预订
- **入住**: "给张浩办理301入住" → 确认 → 执行入住
- **退房**: "302退房" → 确认 → 结算退房
- **取消**: "取消张三的预订" → 确认 → 取消

### 二次确认机制

所有写操作（预订/入住/退房/取消）必须经过二次确认，防止误操作。

### 操作审计日志

每次写操作自动记录审计日志，包含操作员工、操作类型、目标记录、操作结果，确保可追溯。

## 架构设计

```
React 前端 (Vite + TailwindCSS)
        │
     HTTP / WebSocket
        │
   FastAPI 路由层
        │
   LangGraph Agent 层
   (意图识别 → 路由 → 参数提取 → 确认 → 执行)
        │
   Service 业务层 → CRUD 数据层
        │
   PostgreSQL + Redis
```

详细架构说明见 `hotel_ai_backend/docs/ARCHITECTURE.md`。

## 并发控制

- **乐观锁**: Room / Booking 表的 `version` 字段，并发更新时自动重试
- **分布式锁**: 预订时锁定房间号（Redis SET NX），超时 10 秒
- **降级机制**: Redis 不可用时自动切换本地线程锁

## 异常处理

Tool 执行器永不抛异常，统一返回 `ToolResult(success=False)`。API 层捕获业务异常并转换为 HTTP 400 响应，保证服务稳定。

## 文档

- [项目架构说明](hotel_ai_backend/docs/ARCHITECTURE.md)
- [API 接口文档](hotel_ai_backend/docs/API.md)
- [数据库设计](hotel_ai_backend/docs/DATABASE.md)
- [部署指南](hotel_ai_backend/docs/DEPLOYMENT.md)
- [产品需求规格](hotel_ai_backend/docs/SPEC_FRONT_DESK_COPILOT.md)

## License

MIT
