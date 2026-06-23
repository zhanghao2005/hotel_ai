"""
Agent 路由入口 — 前台工作台

企业级实践：
  - 从会话历史中恢复等待确认状态
  - 幂等性保证
  - 批量操作支持
"""
import logging
import threading
import time

from agents.graph import build_graph
from agents.nodes import IntentAgent, QueryAgent, ConfirmationAgent
from tools.booking_tool import BookingTool
from tools.checkin_tool import CheckinTool
from tools.checkout_tool import CheckoutTool
from tools.cancel_booking_tool import CancelBookingTool
from tools.room_status_tool import RoomStatusTool
from tools.query_tool import QueryTool
from db.redis import load_session

logger = logging.getLogger(__name__)

_IDEMPOTENCY_CACHE: dict[str, tuple[float, dict]] = {}
_IDEMPOTENCY_LOCK = threading.Lock()
_IDEMPOTENCY_TTL = 300

# 图实例（单例）
_graph = build_graph(
    intent_agent=IntentAgent(),
    query_agent=QueryAgent(QueryTool()),
    booking_agent=None,
    checkin_agent=None,
    checkout_agent=None,
    confirmation_agent=ConfirmationAgent(
        booking_tool=BookingTool(),
        checkin_tool=CheckinTool(),
        checkout_tool=CheckoutTool(),
        cancel_tool=CancelBookingTool(),
        room_status_tool=RoomStatusTool(),
    ),
)


def _load_history(session_id: str) -> list[dict]:
    """加载会话历史（保留元数据字段以支持确认流程恢复）。

    返回的每个 assistant message 包含完整元数据：
      intent, intent_type, operation_status, needs_confirmation,
      pending_params, confirmation_card, result_card
    """
    raw = load_session(session_id)
    history = []
    for round_ in raw:
        user_msg = round_.get("user")
        ai_msg = round_.get("ai")
        if user_msg:
            history.append({"role": "user", "content": user_msg.get("content", "")})
        if ai_msg:
            # 保留元数据字段供 _detect_pending_confirmation 使用
            history.append({
                "role": "assistant",
                "content": ai_msg.get("content", ""),
                "intent": ai_msg.get("intent", ""),
                "intent_type": ai_msg.get("intent_type", ""),
                "operation_status": ai_msg.get("operation_status", ""),
                "needs_confirmation": ai_msg.get("needs_confirmation", False),
                "pending_params": ai_msg.get("pending_params", {}),
                "confirmation_card": ai_msg.get("confirmation_card", {}),
                "result_card": ai_msg.get("result_card", {}),
            })
    return history


def _detect_pending_confirmation(history: list[dict]) -> tuple[bool, str, dict]:
    """检测待确认操作（基于原始 round 元数据，不依赖中文关键词匹配）。

    返回：(waiting, pending_action, pending_params)

    与旧版的关键区别：
      - 从 raw round 的 intent 字段提取 pending_action（而非在中文文本中搜英文关键词）
      - 从 raw round 的 pending_params 字段提取参数（而非返回空 dict）
      - 检测依据是 operation_status=="awaiting_confirm" + needs_confirmation==True
    """
    if not history:
        return False, "", {}

    # 从历史中查找最后一个 AI 轮次的元数据
    # history 可能是扁平化的 (role+content) 或包含元数据的
    last_ai_round = None
    for msg in reversed(history):
        # 原始 round 格式：{"role": "assistant", "content": "...", "intent": "...", ...}
        if msg.get("role") == "assistant":
            last_ai_round = msg
            break

    if not last_ai_round:
        # 回退：检查扁平化 history 中是否包含确认请求
        return _detect_from_flat_history(history)

    # 优先使用元数据检测
    intent = last_ai_round.get("intent", "")
    operation_status = last_ai_round.get("operation_status", "")
    needs_confirmation = last_ai_round.get("needs_confirmation", False)
    pending_params = last_ai_round.get("pending_params", {})

    if needs_confirmation and operation_status == "awaiting_confirm" and intent:
        logger.info("_detect_pending: 从元数据恢复 intent=%s params_keys=%s",
                    intent, list(pending_params.keys()) if pending_params else "[]")
        return True, intent, pending_params

    # 回退：检查内容中是否包含确认请求
    return _detect_from_flat_history(history)


def _detect_from_flat_history(history: list[dict]) -> tuple[bool, str, dict]:
    """回退方案：从扁平化的文本内容中检测确认请求。

    保留此函数以兼容无元数据的旧历史记录。
    新增中文关键词匹配：入住、退房、预订、取消、变更。
    """
    if not history:
        return False, "", {}

    last_ai_msg = None
    for msg in reversed(history):
        if msg.get("role") == "assistant":
            last_ai_msg = msg.get("content", "")
            break
    if not last_ai_msg:
        return False, "", {}

    is_confirmation_request = (
        "确认" in last_ai_msg
        and ("请回复" in last_ai_msg or "确认操作" in last_ai_msg or "确认？" in last_ai_msg)
    )
    if not is_confirmation_request:
        return False, "", {}

    last_user_msg = None
    for msg in reversed(history):
        if msg.get("role") == "user":
            last_user_msg = msg.get("content", "")
            break
    if last_user_msg:
        confirm_kw = {"确认", "是的", "可以", "好的", "行", "没问题", "嗯", "对", "好", "是", "确定", "同意", "ok", "yes", "y"}
        cancel_kw = {"取消", "不要", "不行", "算了", "不用了", "不", "否", "别", "no", "n"}
        user_lower = last_user_msg.strip().lower()
        if any(kw in user_lower for kw in confirm_kw) or any(kw in user_lower for kw in cancel_kw):
            return False, "", {}

    # 英文关键词匹配
    pending_action = ""
    for action in ("booking", "checkin", "checkout", "cancel", "room_status"):
        if action in last_ai_msg.lower():
            pending_action = action
            break

    # 中文关键词匹配（新增 — 修复英文关键词无法匹配中文确认消息的问题）
    # 注意顺序："取消"必须在"预订"之前检测，否则"取消...预订"会被错误匹配为 booking
    if not pending_action:
        cn_action_map = [
            ("取消", "cancel"),
            ("退房", "checkout"),
            ("入住", "checkin"),
            ("预订", "booking"),
            ("变更", "room_status"),
        ]
        for cn_word, en_action in cn_action_map:
            if cn_word in last_ai_msg:
                pending_action = en_action
                logger.info("_detect_from_flat: 中文关键词匹配 cn=%s → action=%s", cn_word, en_action)
                break

    return True, pending_action, {}


def _get_pending_params_from_session(session_id: str) -> dict:
    try:
        raw = load_session(session_id)
        if not raw:
            return {}
        for round_ in reversed(raw):
            ai_msg = round_.get("ai")
            if ai_msg and ai_msg.get("pending_params"):
                return ai_msg["pending_params"]
    except Exception:
        logger.exception("恢复 pending_params 失败")
    return {}


def _cleanup_expired_idempotency_keys():
    now = time.time()
    with _IDEMPOTENCY_LOCK:
        expired = [k for k, (ts, _) in _IDEMPOTENCY_CACHE.items() if now - ts > _IDEMPOTENCY_TTL]
        for k in expired:
            del _IDEMPOTENCY_CACHE[k]


def route_intent(
    user_input: str,
    staff_id: str = "",
    staff_name: str = "",
    session_id: str = "",
    history: list[dict] | None = None,
    idempotency_key: str | None = None,
) -> dict:
    if idempotency_key:
        _cleanup_expired_idempotency_keys()
        with _IDEMPOTENCY_LOCK:
            if idempotency_key in _IDEMPOTENCY_CACHE:
                ts, cached = _IDEMPOTENCY_CACHE[idempotency_key]
                logger.info("幂等命中 key=%.16s...", idempotency_key)
                return cached

    logger.info("=== LangGraph start session=%s staff=%s ===",
                session_id[:8] if session_id else "new", staff_name)
    start = time.time()

    if history is None:
        history = _load_history(session_id) if session_id else []
    elif not history and session_id:
        history = _load_history(session_id)

    waiting, pending_action, pending_params = _detect_pending_confirmation(history)
    logger.info("=== _detect_pending: waiting=%s action=%s params_keys=%s history_len=%d",
                waiting, pending_action, list(pending_params.keys()) if pending_params else "[]", len(history))

    if waiting and session_id:
        stored_params = _get_pending_params_from_session(session_id)
        if stored_params:
            pending_params = stored_params
            logger.info("=== _get_pending_params_from_session: recovered params_keys=%s",
                        list(pending_params.keys()))

    stored_guests = pending_params.get("guests", [])
    stored_room_numbers = pending_params.get("room_numbers", [])
    is_batch = len(stored_guests) > 1 or len(stored_room_numbers) > 1

    try:
        result = _graph.invoke({
            "session_id": session_id,
            "user_input": user_input,
            "staff_id": staff_id,
            "staff_name": staff_name,
            "intent": "",
            "intent_type": "",
            "operation_status": "idle",
            "waiting_confirmation": waiting,
            "pending_action": pending_action,
            "pending_params": pending_params,
            "confirmed": False,
            "confirmation_card": {},
            "guests": stored_guests,
            "room_assignments": [],
            "batch_operation": is_batch,
            "result": "",
            "result_card": {},
            "tool_data": {},
            "history": history,
            "messages": [],
        })
    except Exception:
        logger.exception("LangGraph 执行异常")
        raise

    elapsed = (time.time() - start) * 1000
    logger.info(
        "=== LangGraph end intent=%s status=%s waiting=%s elapsed=%.0fms ===",
        result.get("intent"), result.get("operation_status"),
        result.get("waiting_confirmation"), elapsed,
    )

    needs_confirmation = (
        result.get("waiting_confirmation", False) and not result.get("confirmed", False)
    )

    response = {
        "intent": result.get("intent", ""),
        "intent_type": result.get("intent_type", ""),
        "result": result.get("result", ""),
        "session_id": session_id,
        "operation_status": result.get("operation_status", "idle"),
        "needs_confirmation": needs_confirmation,
        "pending_action": result.get("pending_action", ""),
        "batch_operation": result.get("batch_operation", False),
        "confirmation_card": result.get("confirmation_card", {}),
        "result_card": result.get("result_card", {}),
        "tool_data": result.get("tool_data", {}),
        "pending_params": result.get("pending_params", {}),
    }

    if idempotency_key:
        with _IDEMPOTENCY_LOCK:
            _IDEMPOTENCY_CACHE[idempotency_key] = (time.time(), response)

    return response
