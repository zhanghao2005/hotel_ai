class HotelBaseException(Exception):
    def __init__(self, message: str, detail: dict | None = None):
        self.message = message
        self.detail = detail or {}
        super().__init__(message)


class RoomNotAvailableError(HotelBaseException):
    pass


class RoomNotFoundError(HotelBaseException):
    pass


class GuestNotFoundError(HotelBaseException):
    pass


class BookingNotFoundError(HotelBaseException):
    pass


class CheckinNotFoundError(HotelBaseException):
    pass


class OptimisticLockError(HotelBaseException):
    pass


class DistributedLockError(HotelBaseException):
    pass


class IntentNotSupportedError(HotelBaseException):
    pass


# ============================================================
# 批量操作异常
# ============================================================
class BatchOperationError(HotelBaseException):
    """批量操作失败 — 包含失败详情列表，上游可据此生成精确的自然语言反馈。"""

    def __init__(self, message: str, failed_items: list[dict] | None = None):
        detail = {"failed_items": failed_items or []}
        super().__init__(message, detail)


class MultiRoomLockError(DistributedLockError):
    """多房间锁定失败 — 携带被占用房间列表。"""

    def __init__(self, locked_rooms: list[str]):
        self.locked_rooms = locked_rooms
        super().__init__(
            f"以下房间已被占用或正在操作中：{', '.join(locked_rooms)}",
            {"locked_rooms": locked_rooms},
        )
