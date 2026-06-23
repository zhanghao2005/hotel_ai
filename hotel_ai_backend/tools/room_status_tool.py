import logging

from tools.base import ToolResult, ToolContext
from crud.room import RoomRepository

logger = logging.getLogger(__name__)

VALID_STATUSES = {"available", "occupied", "maintenance", "cleaning"}


class RoomStatusTool:
    """房态变更工具"""

    def execute(self, room_number: str = "", new_status: str = "",
                note: str = "", changed_by: str | None = None) -> ToolResult:
        if not room_number:
            return ToolResult.fail(error="MISSING_ROOM", message="请指定房间号")
        if new_status not in VALID_STATUSES:
            return ToolResult.fail(
                error="INVALID_STATUS",
                message=f"无效的房间状态: {new_status}，可选值: {', '.join(VALID_STATUSES)}",
            )

        try:
            with ToolContext() as db:
                repo = RoomRepository(db)
                room = repo.get_by_number(room_number)
                if not room:
                    return ToolResult.fail(error="ROOM_NOT_FOUND", message=f"房间 {room_number} 不存在")

                old_status = room.status
                ok = repo.optimistic_update_status(
                    room.id, room.version, new_status,
                    changed_by=changed_by, note=note or f"前台操作: {old_status} → {new_status}",
                )
                if not ok:
                    return ToolResult.fail(
                        error="LOCK_CONFLICT",
                        message=f"房间 {room_number} 状态变更冲突，请稍后重试",
                    )

                db.commit()

                logger.info("房态变更成功: room=%s %s → %s", room_number, old_status, new_status)
                return ToolResult.ok(
                    message=f"房间 {room_number} 状态已变更为 {new_status}",
                    data={
                        "action": "room_status",
                        "room_number": room_number,
                        "old_status": old_status,
                        "new_status": new_status,
                    },
                )

        except Exception as e:
            logger.exception("RoomStatusTool 执行异常")
            return ToolResult.fail(error=type(e).__name__, message=str(e))
