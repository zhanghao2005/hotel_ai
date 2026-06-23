from typing import Annotated
from typing_extensions import TypedDict
from operator import add


class HotelAgentState(TypedDict):
    session_id: str
    user_input: str

    # ---- 员工信息（贯穿全链路） ----
    staff_id: str
    staff_name: str

    # ---- 一级意图：具体操作类型 ----
    intent: str  # "query" | "booking" | "checkin" | "checkout" | "cancel" | "room_status"

    # ---- 二级意图：QUERY 还是 ACTION ----
    intent_type: str  # "QUERY" | "ACTION"

    # ---- 操作状态机 ----
    operation_status: str  # "idle" | "extracting" | "awaiting_confirm" | "executing" | "success" | "failed"

    # ---- 确认机制 ----
    waiting_confirmation: bool  # 是否处于等待用户确认状态
    pending_action: str         # 待确认的动作
    pending_params: dict        # 已提取的参数，用于确认后执行

    # ---- 本轮确认结果 ----
    confirmed: bool

    # ---- 确认卡片（结构化展示） ----
    confirmation_card: dict

    # ---- 批量操作支持 ----
    guests: list[dict]             # 宾客列表
    room_assignments: list[dict]   # 房间分配
    batch_operation: bool          # 是否为批量操作

    # ---- 执行结果 ----
    result: str
    tool_data: dict
    result_card: dict  # 结构化结果卡片

    # ---- 持久化字段 ----
    history: Annotated[list[dict], add]
    messages: Annotated[list[dict], add]
