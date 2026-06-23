# 云栖智慧酒店 AI 前台 — API 接口文档

> 版本：1.0.0 | Base URL: `http://localhost:8000`

---

## 1. 通用约定

### 1.1 请求格式

- **Content-Type**: `application/json`
- **字符编码**: UTF-8
- **日期格式**: `YYYY-MM-DD`（字符串形式传递，服务端解析）

### 1.2 响应格式

成功响应直接返回业务数据（JSON），失败响应返回：

```json
{
  "detail": "错误描述信息"
}
```

### 1.3 HTTP 状态码

| 状态码 | 含义 |
|--------|------|
| 200 | 成功 |
| 400 | 业务异常（参数校验失败 / 乐观锁冲突 / 资源不存在等） |
| 422 | Pydantic 请求体校验失败（FastAPI 自动返回） |
| 500 | 服务器内部异常 |

### 1.4 接口总览

| 方法 | 路径 | 标签 | 说明 |
|------|------|------|------|
| POST | `/chat` | AI 对话 | AI 对话入口（核心接口） |
| GET | `/rooms` | 房间 | 获取所有房间列表 |
| POST | `/book` | 预订 | 创建预订（非AI通道） |
| GET | `/bookings` | 预订 | 获取所有预订列表 |
| POST | `/checkin` | 入住/退房 | 办理入住（非AI通道） |
| POST | `/checkout` | 入住/退房 | 办理退房（非AI通道） |

---

## 2. AI 对话

### POST /chat

**描述**：AI 对话核心入口。接收用户自然语言输入，自动识别意图（预订/入住/退房/查询），提取关键信息并执行相应业务操作。支持多轮对话上下文。

**请求体**：

```json
{
  "message": "string, 必填, 1-2000 字符, 用户输入文本",
  "session_id": "string | null, 可选, 会话标识，不传则自动创建新会话"
}
```

**请求示例**：

```json
{
  "message": "我叫张三，手机号13800138000，想订一个标准大床房",
  "session_id": null
}
```

**Pydantic 模型**：

```python
class ChatRequest(BaseModel):
    message: str           # 1-2000 字符
    session_id: str | None # 会话标识，为空则新建会话
```

**响应体**：

```json
{
  "intent": "booking",
  "result": "张三 已成功预订，欢迎入住！",
  "session_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
}
```

**Pydantic 模型**：

```python
class ChatResponse(BaseModel):
    intent: str      # booking | checkin | checkout | query
    result: str      # AI 生成的回复文本
    session_id: str  # 会话标识（用于后续请求保持上下文）
```

**意图说明**：

| intent 值 | 含义 | 触发条件示例 |
|-----------|------|-------------|
| `booking` | 预订房间 | "我想订房"、"帮我预订一个双床房" |
| `checkin` | 办理入住 | "我要入住"、"办理入住，预订人是张三" |
| `checkout` | 办理退房 | "退房"、"帮我结算，房间号101" |
| `query` | 政策咨询 | "早餐几点"、"可以带宠物吗"、"WiFi密码" |

**完整对话示例**：

```
第1轮:
  REQ: {"message": "我想了解一下价格", "session_id": null}
  RES: {"intent": "query", "result": "标准大床房388元/晚...", "session_id": "abc123"}

第2轮（保持上下文）:
  REQ: {"message": "帮我订一个标准大床房", "session_id": "abc123"}
  RES: {"intent": "booking", "result": "请提供您的姓名和手机号"}

第3轮:
  REQ: {"message": "我叫张三，手机号13800138000", "session_id": "abc123"}
  RES: {"intent": "booking", "result": "张三 已成功预订，欢迎入住！"}
```

---

## 3. 房间管理

### GET /rooms

**描述**：获取所有房间列表，包含房间号、房型、楼层、当前状态等信息。

**请求参数**：无

**响应示例**：

```json
[
  {
    "id": "a1b2c3d4-...",
    "room_number": "101",
    "room_type_id": "b2c3d4e5-...",
    "floor": 1,
    "status": "available",
    "version": 0
  },
  {
    "id": "a1b2c3d5-...",
    "room_number": "201",
    "room_type_id": "c3d4e5f6-...",
    "floor": 2,
    "status": "occupied",
    "version": 1
  }
]
```

**房间状态枚举**：

| status | 含义 |
|--------|------|
| `available` | 空闲可用 |
| `occupied` | 已占用 |
| `maintenance` | 维修中 |
| `cleaning` | 清扫中 |

---

## 4. 预订管理

### POST /book

**描述**：通过结构化参数直接创建预订（非 AI 对话通道），适用于后台管理系统。

**请求体**：

```json
{
  "guest_name": "张三",
  "guest_phone": "13800138000",
  "room_number": "101",
  "checkin_date": "2026-06-20",
  "checkout_date": "2026-06-22",
  "special_requests": "需要加婴儿床"
}
```

**字段说明**：

| 字段 | 类型 | 必填 | 约束 |
|------|------|------|------|
| guest_name | string | 是 | 1-50 字符 |
| guest_phone | string | 是 | 6-20 位数字 |
| room_number | string | 是 | 1-10 字符 |
| checkin_date | string | 否 | yyyy-mm-dd 格式 |
| checkout_date | string | 否 | yyyy-mm-dd 格式 |
| special_requests | string | 否 | 最多 500 字符 |

**成功响应** (200)：

```json
{
  "booking_id": "a1b2c3d4-...",
  "guest_name": "张三",
  "room_number": "101",
  "status": "booked"
}
```

**错误响应** (400)：

```json
{
  "detail": "房间 101 当前不可用 (状态: occupied)"
}
```

### GET /bookings

**描述**：获取所有预订记录列表（含宾客和房间关联信息）。

**响应示例**：

```json
[
  {
    "id": "a1b2c3d4-...",
    "guest_id": "b2c3d4e5-...",
    "booking_date": "2026-06-20T14:30:00",
    "checkin_date": "2026-06-20T14:00:00",
    "checkout_date": "2026-06-22T12:00:00",
    "status": "booked",
    "total_amount": 776.0,
    "deposit": 0.0,
    "special_requests": "需要加婴儿床"
  }
]
```

**预订状态流转**：

```
booked → checked_in → checked_out
   ↓
cancelled
```

---

## 5. 入住 / 退房

### POST /checkin

**描述**：办理入住。支持通过 `booking_id`、`guest_name`+`room_number`、或 `guest_phone`+`room_number` 多种方式查找预订记录。

**请求体**：

```json
{
  "booking_id": "a1b2c3d4-...",
  "guest_name": "张三",
  "guest_phone": "13800138000",
  "room_number": "101",
  "id_document_type": "id_card",
  "id_document_number": "330102199001011234",
  "guest_count": 1
}
```

**字段说明**：

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| booking_id | UUID | 否 | 预订记录 ID |
| guest_name | string | 否 | 宾客姓名（用于模糊匹配预订记录） |
| guest_phone | string | 否 | 手机号（用于模糊匹配预订记录） |
| room_number | string | 否 | 房间号（用于模糊匹配预订记录） |
| id_document_type | string | 否 | 证件类型，默认 `id_card` |
| id_document_number | string | 否 | 证件号码 |
| guest_count | int | 否 | 入住人数，默认 1 |

> **查找策略**（按优先级）：booking_id → guest_name+room_number → guest_name → guest_phone+room_number

**成功响应** (200)：

```json
{
  "checkin_id": "a1b2c3d4-...",
  "booking_id": "a1b2c3d4-...",
  "status": "checked_in"
}
```

**错误响应** (400)：

```json
{
  "detail": "未找到有效预订记录"
}
```

### POST /checkout

**描述**：办理退房。释放房间、结算支付、将房间状态变更为 `cleaning`。

**请求体**：

```json
{
  "booking_id": "a1b2c3d4-...",
  "guest_name": "张三",
  "room_number": "101",
  "payment_method": "wechat",
  "amount": 776.0
}
```

**字段说明**：

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| booking_id | UUID | 否 | 预订记录 ID |
| guest_name | string | 否 | 宾客姓名（用于查找入住记录） |
| room_number | string | 否 | 房间号（用于查找入住记录） |
| payment_method | string | 否 | cash / wechat / alipay / bank_card |
| amount | float | 否 | 实收金额 |

**成功响应** (200)：

```json
{
  "checkin_id": "a1b2c3d4-...",
  "status": "checked_out",
  "actual_checkout_time": "2026-06-22T11:30:00"
}
```

**错误响应** (400)：

```json
{
  "detail": "未找到有效入住记录"
}
```

---

## 6. 前后端通信

前端开发服务器运行在 `:3000`，通过 Vite 代理将 `/api/*` 转发到后端 `:8000`：

```javascript
// vite.config.js
server: {
  port: 3000,
  proxy: {
    "/api": {
      target: "http://127.0.0.1:8000",
      changeOrigin: true,
      rewrite: (path) => path.replace(/^\/api/, ""),
    },
  },
}
```

前端调用示例：

```javascript
// services/api.js
import axios from "axios";

const api = axios.create({ baseURL: "/api" });

export async function sendMessage(message, sessionId) {
  const { data } = await api.post("/chat", {
    message,
    session_id: sessionId,
  });
  return data;
}

export async function getRooms() {
  const { data } = await api.get("/rooms");
  return data;
}
```
