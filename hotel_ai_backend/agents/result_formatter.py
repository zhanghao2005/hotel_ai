"""
结果格式化器 — 将 Tool 返回的结构化数据转换为自然语言。

企业级分层设计：
  - Service 层：在 commit 前从活 ORM 提取数据，保证 guest_name/room_type 100% 准确
  - Tool 层：透传 Service 的结构化 dict + 添加 action 标签
  - Formatter 层：基于真实字段生成自然语言（确定性模板，禁止 LLM 自由发挥）

输出格式（企业标准）：
  预订: "xxx 已成功预订：\n房间号：301\n房型：行政大床房"
  入住: "xxx 已成功入住：\n房间号：301\n房型：行政大床房"
  退房: "xxx 已成功退房：\n房间号：301\n房型：行政大床房"

禁止：
  - 禁止输出 "用户 已成功预订"（必须显示真实姓名）
  - 禁止输出 "指定房间"（必须显示真实房间号）
  - 禁止不显示房型
"""


def _safe(data: dict, key: str, default: str = "—") -> str:
    """安全获取字段，空值时返回占位符。"""
    val = data.get(key)
    if val is None or val == "":
        return default
    return str(val)


# ============================================================
# 单人结果格式化
# ============================================================
def format_booking_result(data: dict) -> str:
    """预订成功格式。

    输出示例:
        师子茹 已成功预订：
        房间号：301
        房型：行政大床房
    """
    guest = _safe(data, "guest_name")
    room = _safe(data, "room_number")
    room_type = _safe(data, "room_type")
    return f"{guest} 已成功预订：\n房间号：{room}\n房型：{room_type}"


def format_checkin_result(data: dict) -> str:
    """入住成功格式。

    输出示例:
        师子茹 已成功入住：
        房间号：301
        房型：行政大床房
    """
    guest = _safe(data, "guest_name")
    room = _safe(data, "room_number")
    room_type = _safe(data, "room_type")
    return f"{guest} 已成功入住：\n房间号：{room}\n房型：{room_type}"


def format_checkout_result(data: dict) -> str:
    """退房成功格式。

    输出示例:
        师子茹 已成功退房：
        房间号：301
        房型：行政大床房
    """
    guest = _safe(data, "guest_name")
    room = _safe(data, "room_number")
    room_type = _safe(data, "room_type")
    return f"{guest} 已成功退房：\n房间号：{room}\n房型：{room_type}"


def format_cancel_result(data: dict) -> str:
    """取消预订格式。

    输出示例:
        师子茹 的预订已取消：
        房间号：301
    """
    guest = _safe(data, "guest_name")
    room = _safe(data, "room_number")
    return f"{guest} 的预订已取消：\n房间号：{room}"


def format_room_status_result(data: dict) -> str:
    """房态变更格式。

    输出示例:
        房间 301 状态已变更：occupied → cleaning
    """
    room = _safe(data, "room_number")
    old_status = _safe(data, "old_status")
    new_status = _safe(data, "new_status")
    return f"房间 {room} 状态已变更：{old_status} → {new_status}"


# ============================================================
# 批量结果格式化
# ============================================================
def format_batch_booking_result(data: dict) -> str:
    """批量预订结果。

    输出示例:
        师子茹 已成功预订：301（行政大床房）

        演技则 已成功预订：302（行政大床房）

        耿治家 已成功预订：303（行政大床房）
    """
    bookings = data.get("bookings", [])
    if not bookings:
        return "批量预订已完成"

    lines = []
    for b in bookings:
        guest = _safe(b, "guest_name")
        room = _safe(b, "room_number")
        room_type = _safe(b, "room_type")
        lines.append(f"{guest} 已成功预订：{room}（{room_type}）")
        lines.append("")

    return "\n".join(lines).rstrip()


def format_batch_checkin_result(data: dict) -> str:
    """批量入住结果。

    输出示例:
        师子茹 已成功入住：301（行政大床房）

        演技则 已成功入住：302（行政大床房）
    """
    checkins = data.get("checkins", [])
    if not checkins:
        return "批量入住已完成"

    lines = []
    for c in checkins:
        guest = _safe(c, "guest_name")
        room = _safe(c, "room_number")
        room_type = _safe(c, "room_type")
        lines.append(f"{guest} 已成功入住：{room}（{room_type}）")
        lines.append("")

    return "\n".join(lines).rstrip()


def format_batch_checkout_result(data: dict) -> str:
    """批量退房结果。

    输出示例:
        师子茹 已成功退房：301（行政大床房）

        演技则 已成功退房：302（行政大床房）
    """
    checkouts = data.get("checkouts", [])
    if not checkouts:
        return "批量退房已完成"

    lines = []
    for c in checkouts:
        guest = _safe(c, "guest_name")
        room = _safe(c, "room_number")
        room_type = _safe(c, "room_type")
        lines.append(f"{guest} 已成功退房：{room}（{room_type}）")
        lines.append("")

    return "\n".join(lines).rstrip()


# ============================================================
# 分发表
# ============================================================
_SINGLE_FORMATTER_MAP = {
    "booking": format_booking_result,
    "checkin": format_checkin_result,
    "checkout": format_checkout_result,
    "cancel": format_cancel_result,
    "room_status": format_room_status_result,
}

_BATCH_FORMATTER_MAP = {
    "booking_batch": format_batch_booking_result,
    "checkin_batch": format_batch_checkin_result,
    "checkout_batch": format_batch_checkout_result,
}


def format_result(data: dict) -> str:
    """根据 action 字段自动选择对应的格式化函数（单人）。"""
    action = data.get("action", "")
    formatter = _SINGLE_FORMATTER_MAP.get(action)
    if formatter:
        return formatter(data)
    return data.get("message", "操作已完成")


def format_batch_result(data: dict) -> str:
    """根据 action 字段自动选择对应的批量格式化函数。"""
    action = data.get("action", "")
    formatter = _BATCH_FORMATTER_MAP.get(action)
    if formatter:
        return formatter(data)
    return format_result(data)
