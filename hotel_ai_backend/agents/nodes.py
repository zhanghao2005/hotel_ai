"""
Agent 节点层 — 前台工作台

节点拓扑：
  classify_intent → (query | extract_params) → confirmation → execute_action → audit_log

安全原则：
  1. QUERY 与 ACTION 严格分离
  2. 所有写操作必须二次确认
  3. 操作全程记录审计日志
"""
import json
import logging

from agents.state import HotelAgentState
from agents.llm import call_llm
from agents.prompts import (
    INTENT_CLASSIFY_PROMPT,
    GUEST_EXTRACT_PROMPT,
    CONFIRMATION_MESSAGES,
)
from agents.permissions import check_permission
from agents.result_formatter import format_result, format_batch_result
from core.security import (
    sanitize_user_input,
    is_strict_confirmation,
    is_cancellation,
    contains_new_business_params,
)

logger = logging.getLogger(__name__)

_QUERY_KEYWORDS = {"哪些", "什么", "怎么", "多少", "能不能", "可以吗", "请问", "有没有", "如何", "为什么", "哪里", "几个", "介绍", "说明", "查", "看", "显示", "列出"}


# ============================================================
# 工具函数
# ============================================================
def _format_history(history: list[dict]) -> str:
    if not history:
        return "（无历史）"
    lines = []
    for msg in history[-6:]:
        role = "用户" if msg.get("role") == "user" else "系统"
        content = msg.get("content", "")[:200]
        lines.append(f"{role}: {content}")
    return "\n".join(lines)


def _extract_guest_info(user_input: str, history: list[dict] | None = None) -> dict:
    history_str = _format_history(history or [])
    safe_input = sanitize_user_input(user_input)
    prompt = GUEST_EXTRACT_PROMPT.format(user_input=safe_input, history=history_str)
    raw = call_llm(prompt).strip()
    logger.debug("提取宾客信息 raw=%s", raw)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("宾客信息解析失败: %s", raw)
        return {"user_name": "", "room_number": "", "phone": "", "room_type": "",
                "guests": [], "room_count": 0, "room_numbers": []}
    data.setdefault("guests", [])
    data.setdefault("room_count", 0)
    data.setdefault("room_numbers", [])
    data.setdefault("room_type", "")
    return data


def _is_batch_operation(info: dict) -> bool:
    guests = info.get("guests", [])
    room_numbers = info.get("room_numbers", [])
    return len(guests) > 1 or len(room_numbers) > 1


def _has_query_keywords(user_input: str) -> bool:
    return any(kw in user_input for kw in _QUERY_KEYWORDS)


# ============================================================
# 确认消息构建
# ============================================================
def _build_confirmation_message(action, user_name, room_number, is_batch=False,
                                 guests=None, room_numbers=None, room_type="",
                                 new_status=""):
    if is_batch:
        # 构建 guest → room 一一对应映射
        if guests and room_numbers and len(guests) == len(room_numbers):
            mapping_lines = "\n".join(
                f"  • {g['name']} → {rn} 号房间"
                for g, rn in zip(guests, room_numbers)
            )
            action_cn = {"booking": "预订", "checkin": "入住", "checkout": "退房"}.get(action, action)
            return f"即将为以下宾客办理{action_cn}：\n{mapping_lines}\n确认操作？"

        if action == "checkout" and room_numbers:
            room_list = "\n".join(f"  • {rn}" for rn in room_numbers)
            msg = CONFIRMATION_MESSAGES.get("checkout_batch", "").format(
                count=len(room_numbers), room_list=room_list)
        elif action == "checkin" and guests:
            guest_list = "\n".join(f"  • {g['name']}" for g in guests)
            msg = CONFIRMATION_MESSAGES.get("checkin_batch", "").format(
                count=len(guests), guest_list=guest_list)
        elif action == "booking" and guests:
            guest_list = "\n".join(f"  • {g['name']}" for g in guests)
            msg = CONFIRMATION_MESSAGES.get("booking_batch", "").format(
                count=len(guests), guest_list=guest_list, room_type=room_type)
        else:
            msg = f"确认执行批量{action}操作？"
        return msg

    template = CONFIRMATION_MESSAGES.get(action, "确认执行{action}操作？")
    msg = template.format(
        user_name=user_name or "宾客",
        room_number=room_number or "指定房间",
        new_status=new_status,
    )
    return msg


def _build_confirmation_card(action, user_name, room_number, guests, room_numbers, room_type, new_status=""):
    """构建结构化确认卡片数据。批量操作时显示 guest → room 一一对应。"""
    action_cn = {"booking": "预订", "checkin": "入住", "checkout": "退房",
                 "cancel": "取消预订", "room_status": "房态变更"}.get(action, action)

    card = {
        "action": action,
        "title": f"确认{action_cn}操作",
        "fields": [],
    }

    # 批量模式：显示 guest → room 映射
    if guests and room_numbers and len(guests) == len(room_numbers):
        for g, rn in zip(guests, room_numbers):
            card["fields"].append({"label": g.get("name", "?"), "value": f"{rn} 号房间"})
        if room_type:
            card["fields"].append({"label": "房型", "value": room_type})
        return card

    if user_name:
        card["fields"].append({"label": "宾客", "value": user_name})
    if room_number:
        card["fields"].append({"label": "房间号", "value": room_number})
    if room_type:
        card["fields"].append({"label": "房型", "value": room_type})
    if guests:
        names = ", ".join(g["name"] for g in guests)
        card["fields"].append({"label": f"宾客 ({len(guests)}人)", "value": names})
    if room_numbers:
        card["fields"].append({"label": "房间号", "value": ", ".join(room_numbers)})
    if new_status:
        card["fields"].append({"label": "新状态", "value": new_status})
    return card


# ============================================================
# IntentAgent — 意图分类
# ============================================================
class IntentAgent:
    @staticmethod
    def classify(user_input: str, history: list[dict]) -> tuple[str, str]:
        history_str = _format_history(history)
        prompt = INTENT_CLASSIFY_PROMPT.format(user_input=user_input, history=history_str)
        raw = call_llm(prompt).strip().lower()
        valid = {"booking", "checkin", "checkout", "query", "cancel", "room_status"}
        intent = raw if raw in valid else "query"

        if intent != "query" and _has_query_keywords(user_input):
            logger.warning("安全网触发：LLM 分类=%s 但输入含查询关键词 → 纠正为 query", intent)
            intent = "query"

        intent_type = "QUERY" if intent == "query" else "ACTION"
        logger.info("意图分类: intent=%s intent_type=%s", intent, intent_type)
        return intent, intent_type

    def intent_node(self, state: HotelAgentState) -> dict:
        user_input = state["user_input"]
        history = state.get("history", [])
        waiting = state.get("waiting_confirmation", False)
        staff_id = state.get("staff_id", "")
        staff_name = state.get("staff_name", "")

        logger.info("▶ classify_intent_node waiting=%s input=%.50s pending_action=%s pending_params=%s",
                    waiting, user_input, state.get("pending_action", ""),
                    {k: v for k, v in state.get("pending_params", {}).items() if v})

        # 处理等待确认状态
        if waiting:
            if is_cancellation(user_input):
                logger.info("用户取消 pending_action=%s", state.get("pending_action"))
                return {
                    "intent": "query",
                    "intent_type": "QUERY",
                    "operation_status": "idle",
                    "waiting_confirmation": False,
                    "pending_action": "",
                    "pending_params": {},
                    "guests": [],
                    "room_assignments": [],
                    "batch_operation": False,
                    "confirmed": False,
                    "confirmation_card": {},
                    "result": "已取消操作。",
                    "messages": [{"role": "agent", "content": f"{staff_name}取消了操作"}],
                }

            if is_strict_confirmation(user_input):
                logger.info("用户确认(严格) pending_action=%s", state.get("pending_action"))
                return {
                    "intent": state.get("pending_action", "query"),
                    "intent_type": "ACTION",
                    "operation_status": "executing",
                    "waiting_confirmation": True,
                    "pending_action": state.get("pending_action", ""),
                    "pending_params": state.get("pending_params", {}),
                    "guests": state.get("guests", []),
                    "room_assignments": state.get("room_assignments", []),
                    "batch_operation": state.get("batch_operation", False),
                    "confirmed": True,
                    "confirmation_card": state.get("confirmation_card", {}),
                    "messages": [{"role": "agent", "content": f"{staff_name}确认了操作"}],
                }

            # 未确认也未取消 → 继续等待
            return {**state, "operation_status": "awaiting_confirm",
                    "result": "请确认或取消操作。",
                    "confirmed": False}

        # 正常意图分类
        sanitized = sanitize_user_input(user_input)
        intent, intent_type = self.classify(sanitized, history)
        return {
            "intent": intent,
            "intent_type": intent_type,
            "operation_status": "idle" if intent_type == "QUERY" else "extracting",
            "waiting_confirmation": False,
            "pending_action": "",
            "pending_params": {},
            "guests": [],
            "room_assignments": [],
            "batch_operation": False,
            "confirmed": False,
            "confirmation_card": {},
            "staff_id": staff_id,
            "staff_name": staff_name,
            "messages": [{"role": "agent", "content": f"意图分类: {intent} ({intent_type})"}],
        }


# ============================================================
# QueryAgent — 只读查询
# ============================================================
class QueryAgent:
    def __init__(self, query_tool):
        self.query_tool = query_tool

    def query_node(self, state: HotelAgentState) -> dict:
        logger.info("▶ execute_query_node question=%.50s", state["user_input"])

        if not check_permission("query_tool", is_confirmed=True):
            return {"result": "系统错误：查询权限异常。", "operation_status": "failed"}

        result = self.query_tool.execute(question=state["user_input"])
        return {
            "result": result.message,
            "operation_status": "success" if result.success else "failed",
        }


# ============================================================
# ConfirmationAgent — 参数提取 + 确认门控 + 执行路由 + 审计
# ============================================================
class ConfirmationAgent:
    def __init__(self, booking_tool=None, checkin_tool=None, checkout_tool=None,
                 cancel_tool=None, room_status_tool=None):
        self.booking_tool = booking_tool
        self.checkin_tool = checkin_tool
        self.checkout_tool = checkout_tool
        self.cancel_tool = cancel_tool
        self.room_status_tool = room_status_tool

    # ---- 参数提取节点 ----
    def extract_params_node(self, state: HotelAgentState) -> dict:
        intent = state.get("intent", "")
        user_input = state.get("user_input", "")
        history = state.get("history", [])

        logger.info("▶ extract_params_node intent=%s confirmed=%s", intent, state.get("confirmed"))

        # 防御：已确认的操作，保留已有参数（避免从"确认"等短词中提取空信息）
        if state.get("confirmed", False):
            logger.info("◀ extract_params_node 已确认，跳过参数提取，保留 pending_params")
            return {
                "pending_action": state.get("pending_action", intent),
                "pending_params": state.get("pending_params", {}),
                "guests": state.get("guests", []),
                "room_assignments": state.get("room_assignments", []),
                "batch_operation": state.get("batch_operation", False),
                "operation_status": "executing",
                "confirmed": True,
            }

        info = _extract_guest_info(user_input, history)
        user_name = info.get("user_name", "")
        room_number = info.get("room_number", "")
        phone = info.get("phone", "")
        guests = info.get("guests", [])
        room_numbers = info.get("room_numbers", [])
        room_type = info.get("room_type", "")
        is_batch = _is_batch_operation(info)

        # —— 房间号合法性校验 ——
        invalid_rooms = self._validate_room_numbers(
            room_number, room_numbers, intent
        )
        if invalid_rooms:
            logger.warning("extract_params_node 无效房间号: %s", invalid_rooms)
            return {
                "intent": intent,
                "intent_type": "ACTION",
                "operation_status": "failed",
                "waiting_confirmation": False,
                "pending_action": "",
                "pending_params": {},
                "confirmed": False,
                "result": f"以下房间号不存在：{', '.join(invalid_rooms)}。请检查输入后重试。",
                "messages": [{"role": "agent", "content": f"房间号校验失败: {invalid_rooms}"}],
            }

        pending_params = {
            "user_name": user_name,
            "room_number": room_number,
            "phone": phone,
            "room_type": room_type,
            "guests": guests,
            "room_numbers": room_numbers,
        }

        logger.info("◀ extract_params_node user_name=%s room=%s guests=%d room_numbers=%d batch=%s",
                    user_name, room_number, len(guests), len(room_numbers), is_batch)

        return {
            "pending_action": intent,
            "pending_params": pending_params,
            "guests": guests,
            "room_assignments": [],
            "batch_operation": is_batch,
            "operation_status": "awaiting_confirm",
            "confirmed": False,
        }

    # ---- 房间号校验 ----
    def _validate_room_numbers(self, single_room: str, room_list: list[str],
                               intent: str) -> list[str]:
        """校验提取的房间号是否在数据库中存在。返回无效房间号列表。"""
        all_rooms = []
        if single_room:
            all_rooms.append(single_room)
        all_rooms.extend(room_list)

        if not all_rooms:
            return []  # 未指定房间号则不校验

        try:
            from tools.base import ToolContext
            from crud.room import RoomRepository

            with ToolContext() as db:
                repo = RoomRepository(db)
                invalid = []
                for rn in all_rooms:
                    room = repo.get_by_number(rn)
                    if not room:
                        invalid.append(rn)
                return invalid
        except Exception:
            logger.exception("房间号校验异常，跳过校验")
            return []  # 校验失败不阻塞流程

    # ---- 确认节点 ----
    def confirmation_node(self, state: HotelAgentState) -> dict:
        intent = state.get("intent", "")
        confirmed = state.get("confirmed", False)
        pending_params = state.get("pending_params", {})

        logger.info("▶ confirmation_node intent=%s confirmed=%s", intent, confirmed)

        # 已确认 → 放行
        if confirmed:
            return {
                "confirmed": True,
                "operation_status": "executing",
                "pending_params": pending_params,
                "guests": state.get("guests", []),
                "batch_operation": state.get("batch_operation", False),
            }

        # 未确认 → 生成确认卡片
        user_name = pending_params.get("user_name", "")
        room_number = pending_params.get("room_number", "")
        guests = state.get("guests", [])
        room_numbers = pending_params.get("room_numbers", [])
        room_type = pending_params.get("room_type", "")
        is_batch = state.get("batch_operation", False)

        confirm_msg = _build_confirmation_message(
            intent, user_name, room_number,
            is_batch=is_batch, guests=guests,
            room_numbers=room_numbers, room_type=room_type,
        )
        confirm_card = _build_confirmation_card(
            intent, user_name, room_number,
            guests=guests, room_numbers=room_numbers, room_type=room_type,
        )

        return {
            "waiting_confirmation": True,
            "pending_action": intent,
            "pending_params": pending_params,
            "operation_status": "awaiting_confirm",
            "confirmed": False,
            "confirmation_card": confirm_card,
            "result": confirm_msg,
        }

    # ---- 执行节点 ----
    def execute_action_node(self, state: HotelAgentState) -> dict:
        intent = state.get("intent", "")
        pending_params = state.get("pending_params", {})
        staff_id = state.get("staff_id", "")
        staff_name = state.get("staff_name", "")

        logger.info("▶ execute_action_node intent=%s staff=%s confirmed=%s params=%s",
                    intent, staff_name, state.get("confirmed"),
                    {k: v for k, v in pending_params.items() if v})

        if not state.get("confirmed", False):
            return {"result": "操作被拒绝：未经过确认。", "operation_status": "failed"}

        if not check_permission(f"{intent}_tool", is_confirmed=state.get("confirmed", False)):
            return {"result": f"操作被拒绝：{intent} 操作需要二次确认。", "operation_status": "failed"}

        tool_map = {
            "booking": self.booking_tool,
            "checkin": self.checkin_tool,
            "checkout": self.checkout_tool,
            "cancel": self.cancel_tool,
            "room_status": self.room_status_tool,
        }
        tool = tool_map.get(intent)
        if not tool:
            return {"result": f"不支持的操作: {intent}", "operation_status": "failed"}

        try:
            if intent == "booking":
                tool_result = self._execute_booking(pending_params, state)
            elif intent == "checkin":
                tool_result = self._execute_checkin(pending_params, state)
            elif intent == "checkout":
                tool_result = self._execute_checkout(pending_params, state)
            elif intent == "cancel":
                tool_result = self._execute_cancel(pending_params, state)
            elif intent == "room_status":
                tool_result = self._execute_room_status(pending_params, state)
            else:
                tool_result = {"success": False, "message": f"未知操作: {intent}"}
        except Exception as e:
            logger.exception("execute_action_node 异常")
            return {
                "result": f"执行失败: {e}",
                "operation_status": "failed",
                "tool_data": {"error": str(e)},
                "result_card": {"status": "failed", "message": str(e)},
            }

        if not tool_result.get("success"):
            return {
                "result": tool_result.get("message", "操作失败"),
                "operation_status": "failed",
                "tool_data": tool_result.get("data") or {},
                "result_card": {"status": "failed", "message": tool_result.get("message", "")},
            }

        data = tool_result.get("data", {})
        result_card = self._build_result_card(intent, data)

        # 推送房间状态更新到 WebSocket
        self._push_room_updates(intent, data)

        # 使用 format_result / format_batch_result 生成详细自然语言
        if state.get("batch_operation"):
            result_msg = format_batch_result(data)
        else:
            result_msg = format_result(data)

        return {
            "result": result_msg,
            "operation_status": "success",
            "tool_data": data,
            "result_card": result_card,
            "waiting_confirmation": False,
            "pending_action": "",
            "pending_params": {},
            "guests": [],
            "batch_operation": False,
        }

    # ---- 审计日志节点 ----
    def audit_log_node(self, state: HotelAgentState) -> dict:
        intent = state.get("intent", "")
        operation_status = state.get("operation_status", "")
        staff_id = state.get("staff_id", "")
        staff_name = state.get("staff_name", "")
        tool_data = state.get("tool_data", {})

        logger.info("▶ audit_log_node intent=%s status=%s staff=%s", intent, operation_status, staff_name)

        if not staff_id:
            return {}

        try:
            from tools.base import ToolContext
            from services.audit_service import AuditService

            with ToolContext() as db:
                svc = AuditService(db)
                target_type = self._get_target_type(intent, tool_data)
                target_id = self._get_target_id(intent, tool_data)
                svc.log(
                    staff_id=staff_id, staff_name=staff_name, action=intent,
                    target_type=target_type, target_id=target_id,
                    detail=tool_data, status=operation_status,
                )
        except Exception:
            logger.exception("审计日志写入失败")

        return {}

    # ---- 内部执行方法 ----
    def _execute_booking(self, params, state):
        if state.get("batch_operation") and params.get("guests"):
            guests = params["guests"]
            if len(guests) <= 1:
                return self._tool_result(self.booking_tool.execute(
                    guest_name=params.get("user_name", ""),
                    guest_phone=params.get("phone", ""),
                    room_number=params.get("room_number", ""),
                ))
            return self._tool_result(self.booking_tool.execute_batch(
                guests=guests,
                room_type=params.get("room_type") or None,
                room_numbers=params.get("room_numbers") or None,
            ))
        return self._tool_result(self.booking_tool.execute(
            guest_name=params.get("user_name", ""),
            guest_phone=params.get("phone", ""),
            room_number=params.get("room_number", ""),
        ))

    def _execute_checkin(self, params, state):
        if state.get("batch_operation") and params.get("guests"):
            guests = params["guests"]
            if len(guests) <= 1:
                return self._tool_result(self.checkin_tool.execute(
                    guest_name=params.get("user_name", ""),
                    guest_phone=params.get("phone", ""),
                    room_number=params.get("room_number", ""),
                ))
            return self._tool_result(self.checkin_tool.execute_batch(
                guests=guests,
                room_numbers=params.get("room_numbers") or None,
            ))
        return self._tool_result(self.checkin_tool.execute(
            guest_name=params.get("user_name", ""),
            guest_phone=params.get("phone", ""),
            room_number=params.get("room_number", ""),
        ))

    def _execute_checkout(self, params, state):
        if state.get("batch_operation") and params.get("room_numbers"):
            room_numbers = params["room_numbers"]
            if len(room_numbers) <= 1:
                return self._tool_result(self.checkout_tool.execute(
                    guest_name=params.get("user_name", ""),
                    room_number=room_numbers[0] if room_numbers else params.get("room_number", ""),
                ))
            return self._tool_result(self.checkout_tool.execute_batch(
                room_numbers=room_numbers,
            ))
        return self._tool_result(self.checkout_tool.execute(
            guest_name=params.get("user_name", ""),
            room_number=params.get("room_number", ""),
        ))

    def _execute_cancel(self, params, state):
        if self.cancel_tool:
            return self._tool_result(self.cancel_tool.execute(
                guest_name=params.get("user_name", ""),
                room_number=params.get("room_number", ""),
            ))
        return {"success": False, "message": "取消预订功能暂未开放"}

    def _execute_room_status(self, params, state):
        if self.room_status_tool:
            return self._tool_result(self.room_status_tool.execute(
                room_number=params.get("room_number", ""),
                new_status=params.get("new_status", ""),
            ))
        return {"success": False, "message": "房态变更功能暂未开放"}

    def _tool_result(self, tr) -> dict:
        if hasattr(tr, 'success'):
            return {"success": tr.success, "message": tr.message, "data": tr.data}
        return tr

    def _push_room_updates(self, intent, data):
        """操作成功后推送房间状态变更到 WebSocket。"""
        try:
            from api.ws import notify_room_change_sync
            from services.room_service import RoomService
            from tools.base import ToolContext

            room_numbers = self._extract_room_numbers(intent, data)
            if not room_numbers:
                return

            with ToolContext() as db:
                svc = RoomService(db)
                for rn in room_numbers:
                    try:
                        room_data = svc.get_room_detail(rn)
                        notify_room_change_sync(room_data)
                    except Exception:
                        pass
        except Exception:
            logger.exception("房间更新推送失败")

    def _extract_room_numbers(self, intent, data):
        """从 tool data 中提取受影响的房间号列表。"""
        room_numbers = []
        if intent == "booking":
            room_numbers.append(data.get("room_number", ""))
            for b in data.get("bookings", []):
                rn = b.get("room_number", "")
                if rn and rn not in room_numbers:
                    room_numbers.append(rn)
        elif intent in ("checkin", "checkout"):
            room_numbers.append(data.get("room_number", ""))
            for item in data.get("checkins", data.get("checkouts", [])):
                rn = item.get("room_number", "")
                if rn and rn not in room_numbers:
                    room_numbers.append(rn)
        elif intent == "cancel":
            room_numbers.append(data.get("room_number", ""))
        elif intent == "room_status":
            room_numbers.append(data.get("room_number", ""))
        return [rn for rn in room_numbers if rn]

    def _get_target_type(self, intent, data):
        mapping = {"booking": "booking", "checkin": "checkin", "checkout": "checkin",
                   "cancel": "booking", "room_status": "room"}
        return mapping.get(intent, "")

    def _get_target_id(self, intent, data):
        if not data:
            return ""
        if intent == "booking":
            return data.get("booking_id", "")
        if intent == "checkin":
            return data.get("checkin_id", "")
        if intent == "checkout":
            return data.get("checkin_id", "")
        return ""

    def _build_result_card(self, intent, data):
        card = {"action": intent, "status": "success", "fields": []}
        if intent == "booking":
            card["title"] = "预订成功"
            card["fields"] = [
                {"label": "宾客", "value": data.get("guest_name", "")},
                {"label": "房间号", "value": data.get("room_number", "")},
                {"label": "房型", "value": data.get("room_type", "")},
            ]
            if data.get("checkin_date"):
                card["fields"].append({"label": "入住日期", "value": data.get("checkin_date")})
            if data.get("checkout_date"):
                card["fields"].append({"label": "退房日期", "value": data.get("checkout_date")})
            if data.get("price"):
                card["fields"].append({"label": "房价/晚", "value": f"¥{data.get('price')}"})
            card["fields"].append({"label": "状态", "value": data.get("status", "booked")})
        elif intent == "checkin":
            card["title"] = "入住成功"
            card["fields"] = [
                {"label": "宾客", "value": data.get("guest_name", "")},
                {"label": "房间号", "value": data.get("room_number", "")},
                {"label": "房型", "value": data.get("room_type", "")},
                {"label": "状态", "value": "已入住"},
            ]
        elif intent == "checkout":
            card["title"] = "退房成功"
            card["fields"] = [
                {"label": "宾客", "value": data.get("guest_name", "")},
                {"label": "房间号", "value": data.get("room_number", "")},
                {"label": "房型", "value": data.get("room_type", "")},
                {"label": "状态", "value": "已退房"},
            ]
        elif intent == "cancel":
            card["title"] = "已取消预订"
            card["fields"] = [
                {"label": "宾客", "value": data.get("guest_name", "")},
                {"label": "房间号", "value": data.get("room_number", "")},
            ]
        elif intent == "room_status":
            card["title"] = "房态已变更"
            card["fields"] = [
                {"label": "房间号", "value": data.get("room_number", "")},
                {"label": "新状态", "value": data.get("new_status", "")},
            ]
        return card
