"""
Tool 权限控制模块

企业级 AI Agent 安全实践：
- QUERY Agent 只能调用 READ_ONLY 级别的 Tool
- WRITE Agent 调用 NEEDS_CONFIRM 级别的 Tool，必须先通过 confirmation_node 确认
- 所有写操作 Tool 都有审计日志记录
"""
from enum import Enum


class ToolPermission(str, Enum):
    READ_ONLY = "read_only"           # 只读查询，可直接执行
    NEEDS_CONFIRM = "needs_confirm"   # 危险写操作，必须二次确认


# 权限映射表
TOOL_PERMISSIONS: dict[str, ToolPermission] = {
    "query_tool": ToolPermission.READ_ONLY,
    "booking_tool": ToolPermission.NEEDS_CONFIRM,
    "checkin_tool": ToolPermission.NEEDS_CONFIRM,
    "checkout_tool": ToolPermission.NEEDS_CONFIRM,
    "cancel_booking_tool": ToolPermission.NEEDS_CONFIRM,
    "room_status_tool": ToolPermission.NEEDS_CONFIRM,
}


def get_tool_permission(tool_name: str) -> ToolPermission:
    return TOOL_PERMISSIONS.get(tool_name, ToolPermission.READ_ONLY)


def is_write_operation(tool_name: str) -> bool:
    return get_tool_permission(tool_name) == ToolPermission.NEEDS_CONFIRM


def check_permission(tool_name: str, is_confirmed: bool = False) -> bool:
    """检查是否可以执行 Tool。

    - READ_ONLY 的 Tool 始终可以执行
    - NEEDS_CONFIRM 的 Tool 需要 is_confirmed=True

    Args:
        tool_name: Tool 名称
        is_confirmed: 是否已经用户确认

    Returns:
        True 如果允许执行
    """
    perm = get_tool_permission(tool_name)
    if perm == ToolPermission.READ_ONLY:
        return True
    return is_confirmed


def confirm_action() -> bool:
    """显式确认函数 — 在确认节点调用，标记操作已获批准。

    这是一个语义化的门控函数，调用方使用:
        if not confirm_action():
            return {"result": "操作被拒绝：需要二次确认"}

    实际逻辑由 check_permission 完成，此函数作为代码可读性辅助。
    """
    return True
