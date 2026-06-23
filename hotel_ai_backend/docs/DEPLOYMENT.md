# 云栖智慧酒店 AI 前台 — 部署运维文档

> 版本：1.0.0 | 最后更新：2026-06-20

---

## 1. 环境要求

### 1.1 硬件要求

| 资源 | 最低配置 | 推荐配置 |
|------|----------|----------|
| CPU | 2 核 | 4 核 |
| 内存 | 4 GB | 8 GB |
| 磁盘 | 20 GB | 50 GB SSD |

### 1.2 软件依赖

| 软件 | 最低版本 | 用途 |
|------|----------|------|
| Python | 3.10+ | 后端运行环境 |
| Node.js | 18+ | 前端构建 |
| PostgreSQL | 14+ | 主数据库（生产环境） |
| Redis | 6+ | 缓存 / 会话 / 分布式锁 |
| Git | 2.0+ | 版本控制 |

### 1.3 外部服务

| 服务 | 说明 | 获取方式 |
|------|------|----------|
| 阿里云百炼 DashScope | LLM 调用 + 文本嵌入 | [阿里云百炼控制台](https://bailian.console.aliyun.com/) 申请 API Key |

---

## 2. 环境变量配置

项目根目录创建 `.env` 文件（参考下方模板）：

```env
# ===== 阿里云百炼（必填）=====
DASHSCOPE_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_MODEL=qwen3-max
EMBEDDING_MODEL=text-embedding-v4

# ===== 数据库 =====
# 本地开发用 SQLite
DATABASE_URL=sqlite:///./hotel.db
# 生产环境用 PostgreSQL
# DATABASE_URL=postgresql://user:password@host:5432/hotel_ai

# ===== Redis =====
REDIS_HOST=localhost
REDIS_PORT=6379

# ===== 知识库 =====
KNOWLEDGE_PATH=knowledge_base/hotel_policy.txt

# ===== 日志 =====
LOG_LEVEL=INFO

# ===== 应用 =====
APP_TITLE=AI Hotel Front Desk MVP
```

### 2.1 配置说明

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `DASHSCOPE_API_KEY` | — | **必填**，阿里云百炼 API Key |
| `LLM_MODEL` | qwen3-max | 大语言模型，可选 qwen3-plus / qwen3-turbo |
| `EMBEDDING_MODEL` | text-embedding-v4 | 文本嵌入模型 |
| `DATABASE_URL` | postgresql://... | 支持 PostgreSQL 和 SQLite |
| `REDIS_HOST` | localhost | Redis 地址 |
| `REDIS_PORT` | 6379 | Redis 端口 |
| `KNOWLEDGE_PATH` | knowledge_base/hotel_policy.txt | 知识库文件路径 |
| `LOG_LEVEL` | INFO | 日志级别：DEBUG / INFO / WARNING / ERROR |

---

## 3. 本地开发环境部署

### 3.1 后端

```bash
# 1. 克隆项目
git clone <repo-url>
cd hotel_ai

# 2. 创建虚拟环境
python -m venv venv

# 3. 激活虚拟环境
# Windows:
venv\Scripts\activate
# macOS / Linux:
source venv/bin/activate

# 4. 安装依赖
pip install -r requirements.txt

# 5. 配置环境变量（编辑 .env）
# 确保 DASHSCOPE_API_KEY 已设置
# 本地开发建议使用 SQLite：
#   DATABASE_URL=sqlite:///./hotel.db

# 6. 执行数据库迁移
alembic upgrade head

# 7. （可选）初始化种子数据
python -m seed.data

# 8. 启动后端服务
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

启动后访问：
- API 文档 (Swagger)：http://localhost:8000/docs
- API 文档 (ReDoc)：http://localhost:8000/redoc

### 3.2 前端

```bash
cd frontend

# 1. 安装依赖
npm install

# 2. 启动开发服务器
npm run dev
```

启动后访问：http://localhost:3000

> 前端开发服务器已配置代理：`/api/*` → `http://127.0.0.1:8000`

---

## 4. 生产环境部署

### 4.1 数据库准备

```bash
# 1. 创建 PostgreSQL 数据库
sudo -u postgres psql -c "CREATE DATABASE hotel_ai;"
sudo -u postgres psql -c "CREATE USER hotel_admin WITH PASSWORD 'your_password';"
sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE hotel_ai TO hotel_admin;"

# 2. 配置 .env
# DATABASE_URL=postgresql://hotel_admin:your_password@localhost:5432/hotel_ai

# 3. 执行迁移
alembic upgrade head

# 4. 初始化种子数据
python -m seed.data
```

### 4.2 Redis 准备

```bash
# 安装 Redis（Ubuntu/Debian）
sudo apt install redis-server

# 或使用 Docker
docker run -d --name hotel-redis -p 6379:6379 redis:7-alpine
```

### 4.3 后端部署（推荐方案）

方案一：**Docker Compose**（推荐）

```yaml
# docker-compose.yml
version: "3.8"
services:
  app:
    build: .
    ports:
      - "8000:8000"
    env_file:
      - .env
    depends_on:
      - postgres
      - redis
    restart: unless-stopped

  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: hotel_admin
      POSTGRES_PASSWORD: your_password
      POSTGRES_DB: hotel_ai
    volumes:
      - pgdata:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    restart: unless-stopped

  redis:
    image: redis:7-alpine
    volumes:
      - redisdata:/data
    ports:
      - "6379:6379"
    restart: unless-stopped

volumes:
  pgdata:
  redisdata:
```

```dockerfile
# Dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port 8000"]
```

```bash
# 启动所有服务
docker compose up -d

# 查看日志
docker compose logs -f app

# 初始化种子数据
docker compose exec app python -m seed.data
```

方案二：**Systemd + Gunicorn**

```bash
# 安装 gunicorn
pip install gunicorn

# 创建 systemd 服务文件
sudo tee /etc/systemd/system/hotel-ai.service << 'EOF'
[Unit]
Description=Hotel AI Backend
After=network.target postgresql.service redis.service

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/hotel_ai
Environment="PATH=/opt/hotel_ai/venv/bin"
ExecStart=/opt/hotel_ai/venv/bin/gunicorn main:app \
    -k uvicorn.workers.UvicornWorker \
    -w 4 \
    --bind 0.0.0.0:8000 \
    --access-logfile /var/log/hotel-ai/access.log \
    --error-logfile /var/log/hotel-ai/error.log \
    --log-level info
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now hotel-ai
```

方案三：**Nginx 反向代理**

```nginx
server {
    listen 80;
    server_name hotel-api.example.com;

    # API
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### 4.4 前端部署

```bash
cd frontend

# 构建生产版本
npm run build
# 产物在 frontend/dist/

# 部署到 Nginx 或 CDN
```

```nginx
# Nginx 配置前端 + 反向代理后端
server {
    listen 80;
    server_name hotel.example.com;

    # 前端静态文件
    root /var/www/hotel-ai-frontend;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    # API 反向代理
    location /api/ {
        proxy_pass http://127.0.0.1:8000/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

---

## 5. HTTPS 配置（推荐）

```bash
# 使用 Certbot 获取免费 SSL 证书
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d hotel.example.com -d hotel-api.example.com

# 自动续期
sudo certbot renew --dry-run
```

---

## 6. 运维指南

### 6.1 日志

日志格式：`HH:MM:SS | LEVEL  | module_name | message`

```bash
# 查看实时日志
docker compose logs -f app

# 或
journalctl -u hotel-ai -f
```

关键日志节点：
- HTTP 请求日志：`METHOD /path → status (duration)`
- AI Agent 日志：`=== LangGraph start/end === intent=X elapsed=Xms`
- 节点日志：`▶ booking_node` / `◀ booking_node success=X message=X`
- 业务日志：`预订成功: booking=X guest=X room=X`

调整日志级别：修改 `.env` 中 `LOG_LEVEL=DEBUG` 后重启服务。

### 6.2 监控检查

```bash
# API 健康检查
curl http://localhost:8000/docs

# 测试 AI 对话
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "早餐几点", "session_id": null}'

# 检查 Redis 连接
redis-cli ping

# 检查 PostgreSQL 连接
psql -h localhost -U hotel_admin -d hotel_ai -c "SELECT count(*) FROM rooms;"
```

### 6.3 数据备份

```bash
# PostgreSQL 备份
pg_dump -h localhost -U hotel_admin hotel_ai > backup_$(date +%Y%m%d).sql

# 恢复
psql -h localhost -U hotel_admin hotel_ai < backup_20260620.sql

# 定时备份 (crontab)
# 0 3 * * * pg_dump -h localhost -U hotel_admin hotel_ai > /backup/hotel_ai_$(date +\%Y\%m\%d).sql
```

### 6.4 数据库迁移（生产环境）

```bash
# 查看当前版本
alembic current

# 生成迁移
alembic revision --autogenerate -m "add_xxx_table"

# 检查迁移 SQL（不会真正执行）
alembic upgrade head --sql

# 执行迁移（建议在维护窗口）
alembic upgrade head

# 紧急回滚
alembic downgrade -1
```

### 6.5 Redis 运维

```bash
# 清除所有会话缓存
redis-cli KEYS "session:*" | xargs redis-cli DEL

# 查看会话数量
redis-cli DBSIZE

# 清除过期的分布式锁（异常情况）
redis-cli KEYS "room_lock:*" | xargs redis-cli DEL
```

### 6.6 知识库更新

知识库文件位于 `knowledge_base/hotel_policy.txt`。更新后自动生效——RAG 模块在每次查询时懒加载，检测到未加载时会自动重建向量索引。

如需强制重建：**重启应用**即可。

### 6.7 性能调优

| 参数 | 位置 | 建议值 | 说明 |
|------|------|--------|------|
| Uvicorn Workers | 启动命令 | CPU 核数 × 2 + 1 | `--workers 9` |
| Redis 最大内存 | redis.conf | 256MB | 避免 OOM |
| 会话保留轮数 | chat.py | 50 | 平衡上下文长度和存储 |
| RAG Top-K | rag.py | 3 | 检索返回条数 |
| LLM 模型 | .env | qwen3-max | 精度需求高用 max，延迟敏感用 turbo |

### 6.8 故障排查

| 症状 | 可能原因 | 排查方式 |
|------|----------|----------|
| LLM 调用失败 | DashScope API Key 无效 | 检查 `.env` 中 `DASHSCOPE_API_KEY`，查看日志中 LLM 调用异常 |
| 数据库连接失败 | PostgreSQL 未启动 / 密码错误 | `psql` 测试连接，检查 `DATABASE_URL` |
| Redis 连接失败 | Redis 未启动 | `redis-cli ping`，系统会自动降级到本地锁 |
| 会话历史丢失 | Redis 数据过期 | 检查 `SESSION_TTL`（默认 24h），PG 中有持久化副本 |
| 并发预订冲突 | 乐观锁冲突 | 正常现象，提示用户重试即可 |
| Embedding 失败 | DashScope API 额度耗尽 | 检查 DashScope 控制台余额和配额 |

---

## 7. 安全建议

1. **环境变量**：`.env` 文件已加入 `.gitignore`，切勿提交到版本控制
2. **API Key 轮换**：定期在阿里云百炼控制台重新生成 API Key
3. **数据库密码**：生产环境使用强密码，避免默认密码
4. **HTTPS**：生产环境必须启用 HTTPS 加密传输
5. **防火墙**：仅开放 80/443 端口，数据库和 Redis 不对外暴露
6. **日志脱敏**：当前日志中会打印用户消息前 100 字符和 LLM 响应前 200 字符，注意不包含敏感信息
7. **依赖审计**：定期运行 `pip-audit` 或 `safety check` 检查 Python 依赖漏洞
