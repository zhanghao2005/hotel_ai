import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import HTTPException

from core.config import get_settings
from core.logging import setup_logging
from db.redis import is_redis_available

setup_logging()
logger = logging.getLogger(__name__)

settings = get_settings()

app = FastAPI(title=settings.APP_TITLE)

# ---- CORS 中间件 ----
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应限制为具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
from api.rooms import router as rooms_router
from api.bookings import router as bookings_router
from api.checkin import router as checkin_router
from api.chat import router as chat_router
from api.staff import router as staff_router
from api.ws import router as ws_router
from api.audit import router as audit_router
from api.workspace import router as workspace_router
from api.guests import router as guests_router

app.include_router(rooms_router)
app.include_router(bookings_router)
app.include_router(checkin_router)
app.include_router(chat_router)
app.include_router(staff_router)
app.include_router(ws_router)
app.include_router(audit_router)
app.include_router(workspace_router)
app.include_router(guests_router)


# ---- 健康检查端点 ----
@app.get("/health")
def health_check():
    """K8s / Docker 健康检查端点。"""
    db_ok = True
    try:
        from db.session import SessionLocal
        db = SessionLocal()
        db.execute("SELECT 1")
        db.close()
    except Exception:
        db_ok = False
        logger.warning("数据库健康检查失败")

    redis_ok = is_redis_available()

    status_code = 200 if (db_ok) else 503
    return JSONResponse(
        status_code=status_code,
        content={
            "status": "healthy" if db_ok else "degraded",
            "database": "ok" if db_ok else "unavailable",
            "redis": "ok" if redis_ok else "unavailable",
        },
    )


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    duration = (time.time() - start) * 1000
    logger.info(
        "%s %s → %s (%.0fms)",
        request.method, request.url.path, response.status_code, duration,
    )
    return response


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )
