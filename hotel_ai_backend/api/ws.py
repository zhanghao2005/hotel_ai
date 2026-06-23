"""WebSocket 房态实时推送

通过 Redis pub/sub 实现多进程广播：
  1. 房间状态变更时 → 发布到 Redis 频道 "room_status"
  2. WebSocket 端点订阅该频道 → 推送给连接的前端客户端
"""
import asyncio
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from db.redis import get_redis

logger = logging.getLogger(__name__)

router = APIRouter()

CHANNEL = "room_status"


async def broadcast_room_update(rooms_data: list[dict]):
    """由 RoomService 调用，广播房态变更到 Redis。"""
    try:
        r = get_redis()
        if r:
            r.publish(CHANNEL, json.dumps(rooms_data, default=str))
            logger.debug("房态广播: %d 个房间", len(rooms_data))
    except Exception:
        logger.exception("房态广播失败")


async def notify_room_change(room_data: dict):
    """推送单个房间的状态变更（异步版）。"""
    _publish_room_update(room_data)


def notify_room_change_sync(room_data: dict):
    """推送单个房间的状态变更（同步版，可在 Service/Tool 层直接调用）。"""
    _publish_room_update(room_data)


def _publish_room_update(room_data: dict):
    try:
        r = get_redis()
        if r:
            payload = json.dumps({"type": "room_update", "room": room_data}, default=str)
            r.publish(CHANNEL, payload)
            logger.debug("房间变更推送: %s", room_data.get("room_number", ""))
    except Exception:
        logger.exception("房间变更推送失败")


@router.websocket("/ws/rooms")
async def ws_rooms(websocket: WebSocket):
    await websocket.accept()
    logger.info("WebSocket 客户端已连接")

    # 创建 Redis 订阅监听
    import threading
    import queue

    msg_queue: queue.Queue = queue.Queue()
    stop_event = threading.Event()

    def redis_listener():
        r = get_redis()
        if not r:
            return
        pubsub = r.pubsub()
        pubsub.subscribe(CHANNEL)
        logger.info("Redis 订阅已就绪 channel=%s", CHANNEL)
        try:
            while not stop_event.is_set():
                msg = pubsub.get_message(timeout=1.0)
                if msg and msg.get("type") == "message":
                    msg_queue.put(msg["data"])
        finally:
            pubsub.close()

    listener_thread = threading.Thread(target=redis_listener, daemon=True)
    listener_thread.start()

    try:
        while True:
            # 从队列取消息并推送到 WebSocket（非阻塞）
            try:
                data = msg_queue.get_nowait()
                await websocket.send_text(data)
            except queue.Empty:
                pass

            # 检查客户端是否断开
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=0.3)
            except asyncio.TimeoutError:
                pass

    except WebSocketDisconnect:
        logger.info("WebSocket 客户端断开")
    finally:
        stop_event.set()
        listener_thread.join(timeout=2)
