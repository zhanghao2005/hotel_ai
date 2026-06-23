"""
AI 对话 API — 企业级双阶段 Agent 入口

流程：
  1. 接收用户请求
  2. 从 PostgreSQL 加载会话历史
  3. 调用 LangGraph Agent（含确认门控）
  4. 持久化对话记录
  5. 返回结果（含 needs_confirmation 标志）
"""
import logging
import time
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from db.session import get_db
from schemas.chat import ChatRequest, ChatResponse
from agents.router import route_intent
from crud.conversation import ConversationRepository
from db.redis import load_session, save_session

logger = logging.getLogger(__name__)

router = APIRouter(tags=["AI 对话"])


def _flatten_to_history(raw: list[dict]) -> list[dict]:
    """将 Round 格式扁平化为 LLM 可用的历史列表。"""
    history = []
    for round_ in raw:
        user_msg = round_.get("user")
        ai_msg = round_.get("ai")
        if user_msg:
            history.append({"role": "user", "content": user_msg.get("content", "")})
        if ai_msg:
            history.append({"role": "assistant", "content": ai_msg.get("content", "")})
    return history


def _load_history_from_pg(session_id: str, db: Session) -> list[dict]:
    """从 PostgreSQL 加载历史，失败返回空列表。"""
    try:
        repo = ConversationRepository(db)
        conv = repo.get_by_session_id(session_id)
        if conv and conv.messages:
            return _flatten_to_history(conv.messages)
    except Exception:
        logger.exception("从 PostgreSQL 加载会话历史失败")
    return []


def _persist_round(session_id: str, db: Session, user_input: str, ai_result: str,
                   intent: str, intent_type: str, needs_confirmation: bool,
                   pending_params: dict | None = None) -> None:
    """将本轮对话持久化到 PostgreSQL 和 Redis。

    pending_params 用于跨轮次恢复批量操作状态（guests/room_numbers/batch_operation）。
    """
    new_round = {
        "id": str(int(time.time() * 1000)),
        "user": {"role": "user", "content": user_input},
        "ai": {
            "role": "ai",
            "content": ai_result,
            "intent": intent,
            "intent_type": intent_type,
            "needs_confirmation": needs_confirmation,
            "pending_params": pending_params or {},
        },
        "timestamp": int(time.time() * 1000),
    }

    # 1) Redis 缓存
    try:
        raw = load_session(session_id)
        raw.append(new_round)
        if len(raw) > 50:
            raw = raw[-50:]
        save_session(session_id, raw)
    except Exception:
        pass

    # 2) PostgreSQL 持久化
    try:
        repo = ConversationRepository(db)
        conv = repo.get_by_session_id(session_id)
        if conv:
            messages = list(conv.messages) if conv.messages else []
            messages.append(new_round)
            if len(messages) > 50:
                messages = messages[-50:]
            repo.upsert(session_id=session_id, messages=messages, message_count=len(messages))
        else:
            repo.upsert(session_id=session_id, messages=[new_round], message_count=1)
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("会话持久化到 PostgreSQL 失败")


@router.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest, db: Session = Depends(get_db)):
    """
    AI 对话接口。

    根据用户输入，自动识别意图并执行相应操作：
    - 查询类问题 → 直接返回结果
    - 危险操作（预订/入住/退房）→ 返回确认问询，用户确认后再执行
    """
    session_id = body.session_id or str(uuid.uuid4())

    # 从 PostgreSQL 加载历史
    history = _load_history_from_pg(session_id, db)

    logger.info("用户消息: %.100s session=%.8s history=%d idempotency=%s",
                body.message, session_id, len(history),
                body.idempotency_key[:8] if body.idempotency_key else "none")
    result = route_intent(
        body.message,
        session_id=session_id,
        history=history,
        idempotency_key=body.idempotency_key,
    )
    logger.info(
        "意图=%s 类型=%s needs_confirmation=%s pending=%s 回复=%s",
        result.get("intent"), result.get("intent_type"),
        result.get("needs_confirmation"), result.get("pending_action"),
        result.get("result", "")[:80],
    )

    # 持久化本轮对话（含 pending_params，用于跨轮次恢复批量状态）
    _persist_round(
        session_id, db, body.message, result["result"],
        result["intent"], result["intent_type"], result["needs_confirmation"],
        pending_params=result.get("pending_params", {}),
    )

    return ChatResponse(
        intent=result.get("intent", ""),
        intent_type=result.get("intent_type", ""),
        result=result.get("result", ""),
        session_id=session_id,
        needs_confirmation=result.get("needs_confirmation", False),
        pending_action=result.get("pending_action", ""),
        tool_data=result.get("tool_data", {}),
    )
