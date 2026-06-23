import json
import logging

import redis as redis_lib

from core.config import get_settings

logger = logging.getLogger(__name__)

_redis_client: redis_lib.Redis | None = None
_redis_available: bool | None = None


def get_redis_client() -> redis_lib.Redis:
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_client = redis_lib.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            decode_responses=True,
        )
    return _redis_client


def is_redis_available() -> bool:
    """检查 Redis 是否可用（带缓存，避免每次 ping）。"""
    global _redis_available
    if _redis_available is not None:
        return _redis_available
    try:
        r = get_redis_client()
        r.ping()
        _redis_available = True
    except Exception:
        logger.error("Redis 不可用 — 会话持久化和分布式锁将降级")
        _redis_available = False
    return _redis_available


def get_redis() -> redis_lib.Redis | None:
    """获取 Redis 客户端（可能为 None），供 WebSocket 广播等场景使用。"""
    if is_redis_available():
        return get_redis_client()
    return None


# ============================================================
# 会话管理 (Session)
# ============================================================

SESSION_TTL = 86400  # 24 小时


def save_session(session_id: str, messages: list[dict], ttl: int = SESSION_TTL) -> None:
    """将会话消息写入 Redis，带 TTL 过期。"""
    try:
        r = get_redis_client()
        r.setex(f"session:{session_id}", ttl, json.dumps(messages, ensure_ascii=False))
    except Exception:
        logger.error("Redis 会话保存失败 session_id=%.8s", session_id, exc_info=True)


def load_session(session_id: str) -> list[dict]:
    """从 Redis 读取会话消息。"""
    try:
        r = get_redis_client()
        data = r.get(f"session:{session_id}")
        return json.loads(data) if data else []
    except Exception:
        logger.error("Redis 会话加载失败 session_id=%.8s", session_id, exc_info=True)
        return []


def delete_session(session_id: str) -> None:
    """删除 Redis 中的会话。"""
    try:
        r = get_redis_client()
        r.delete(f"session:{session_id}")
    except Exception:
        logger.error("Redis 会话删除失败 session_id=%.8s", session_id, exc_info=True)
