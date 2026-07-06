FROM python:3.11-slim

WORKDIR /app

# 安装依赖
COPY hotel_ai_backend/requirements.txt .
RUN pip install --no-cache-dir -i https://mirrors.aliyun.com/pypi/simple/ -r requirements.txt

# 复制后端代码
COPY hotel_ai_backend/ .

# 持久化数据目录（SQLite）
RUN mkdir -p /app/data

EXPOSE 8000

CMD ["sh", "-c", "\
    alembic upgrade head && \
    python -m seed.data && \
    uvicorn main:app --host 0.0.0.0 --port 8000 \
    "]
