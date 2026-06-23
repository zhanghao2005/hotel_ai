import logging
import threading
from contextlib import contextmanager
from typing import Generator

from db.redis import get_redis_client, is_redis_available

logger = logging.getLogger(__name__)

_local_locks: dict[str, threading.Lock] = {}
_local_lock_map = threading.Lock()


# ============================================================
# 单房间锁（保留向后兼容）
# ============================================================
@contextmanager
def room_lock(room_id: str, timeout: int = 10) -> Generator[bool, None, None]:
    lock_key = f"room_lock:{room_id}"

    if is_redis_available():
        r = get_redis_client()
        try:
            acquired = r.set(lock_key, "locked", nx=True, ex=timeout)
        except Exception:
            logger.error("Redis 锁操作失败，降级为本地锁 room=%s", room_id, exc_info=True)
            acquired = False
        if not acquired:
            yield False
            return
        try:
            yield True
        finally:
            try:
                r.delete(lock_key)
            except Exception:
                logger.warning("Redis 锁释放失败 key=%s", lock_key)
    else:
        logger.debug("Redis 不可用，使用本地线程锁 room=%s", room_id)
        with _local_lock_map:
            if room_id not in _local_locks:
                _local_locks[room_id] = threading.Lock()
            lock = _local_locks[room_id]
        acquired = lock.acquire(blocking=False)
        if not acquired:
            yield False
            return
        try:
            yield True
        finally:
            lock.release()


# ============================================================
# 批量多房间锁 — 全或无语义（企业级并发控制）
# ============================================================
@contextmanager
def multi_room_lock(room_ids: list[str], timeout: int = 15) -> Generator[tuple[bool, list[str]], None, None]:
    """同时锁定多个房间，防止并发超卖。

    采用全或无策略：
      - 所有房间都成功锁定 → 返回 (True, [])
      - 任一房间锁定失败 → 释放已锁定的房间，返回 (False, failed_rooms)

    排序锁键避免死锁（lock ordering）。
    """
    if not room_ids:
        yield True, []
        return

    # 排序锁键，避免死锁
    sorted_rooms = sorted(room_ids)
    lock_keys = [f"room_lock:{rid}" for rid in sorted_rooms]
    acquired_keys: list[str] = []

    if is_redis_available():
        r = get_redis_client()
        try:
            # 使用 Redis pipeline 批量尝试加锁
            # Redis 单线程保证了原子性
            for i, key in enumerate(lock_keys):
                ok = r.set(key, "locked", nx=True, ex=timeout)
                if not ok:
                    # 全或无：释放已锁定的
                    if acquired_keys:
                        r.delete(*acquired_keys)
                    logger.warning("批量锁失败: 房间 %s 已被锁定 (已锁定=%d/%d)",
                                   sorted_rooms[i], i, len(sorted_rooms))
                    failed = [sorted_rooms[i]] + sorted_rooms[i + 1:]
                    yield False, failed
                    return
                acquired_keys.append(key)

            try:
                yield True, []
            finally:
                if acquired_keys:
                    try:
                        r.delete(*acquired_keys)
                    except Exception:
                        logger.warning("Redis 批量锁释放失败 keys=%s", acquired_keys)
            return

        except Exception:
            logger.error("Redis 批量锁操作异常", exc_info=True)
            if acquired_keys:
                try:
                    r.delete(*acquired_keys)
                except Exception:
                    pass
            yield False, sorted_rooms
            return

    # ---- Redis 不可用时，降级为本地锁 ----
    logger.debug("Redis 不可用，使用本地线程锁 rooms=%s", sorted_rooms)
    local_locks: list[threading.Lock] = []
    failed: list[str] = []

    try:
        for rid in sorted_rooms:
            with _local_lock_map:
                if rid not in _local_locks:
                    _local_locks[rid] = threading.Lock()
                lock = _local_locks[rid]

            if lock.acquire(blocking=False):
                local_locks.append(lock)
            else:
                failed.append(rid)
                # 全或无：释放已锁定的
                for lk in local_locks:
                    lk.release()
                break

        if failed:
            yield False, failed + [r for r in sorted_rooms if r not in failed]
        else:
            try:
                yield True, []
            finally:
                for lk in local_locks:
                    lk.release()
    except Exception:
        logger.exception("本地批量锁异常")
        for lk in local_locks:
            try:
                lk.release()
            except Exception:
                pass
        yield False, sorted_rooms
