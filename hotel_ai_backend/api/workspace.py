"""
前台工作台 API — AI 操作指令入口

POST /workspace/command  → 接收自然语言指令，返回结构化响应
POST /workspace/confirm   → 确认待执行操作
POST /workspace/cancel    → 取消待执行操作
"""
import logging
import time
import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from db.session import get_db
from schemas.workspace import WorkspaceRequest, ConfirmRequest, WorkspaceResponse
from agents.router import route_intent
from crud.conversation import ConversationRepository
from db.redis import load_session, save_session
from api.deps import get_current_staff

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/workspace", tags=["前台工作台"])


def _flatten_to_history(raw: list[dict]) -> list[dict]:
    history = []
    for round_ in raw:
        user_msg = round_.get("user")
        ai_msg = round_.get("ai")
        if user_msg:
            history.append({"role": "user", "content": user_msg.get("content", "")})
        if ai_msg:
            history.append({"role": "assistant", "content": ai_msg.get("content", "")})
    return history


def _persist_round(session_id: str, db: Session, user_input: str, result: dict) -> None:
    new_round = {
        "id": str(int(time.time() * 1000)),
        "user": {"role": "user", "content": user_input},
        "ai": {
            "role": "ai",
            "content": result.get("result", ""),
            "intent": result.get("intent", ""),
            "intent_type": result.get("intent_type", ""),
            "operation_status": result.get("operation_status", ""),
            "needs_confirmation": result.get("needs_confirmation", False),
            "pending_params": result.get("pending_params", {}),
            "confirmation_card": result.get("confirmation_card", {}),
            "result_card": result.get("result_card", {}),
        },
        "timestamp": int(time.time() * 1000),
    }

    try:
        raw = load_session(session_id)
        raw.append(new_round)
        if len(raw) > 50:
            raw = raw[-50:]
        save_session(session_id, raw)
    except Exception:
        pass

    try:
        repo = ConversationRepository(db)
        conv = repo.get_by_session_id(session_id)
        staff_id = result.get("staff_id", "")
        if conv:
            messages = list(conv.messages) if conv.messages else []
            messages.append(new_round)
            if len(messages) > 50:
                messages = messages[-50:]
            repo.upsert(session_id=session_id, messages=messages, message_count=len(messages), staff_id=staff_id or None)
        else:
            repo.upsert(session_id=session_id, messages=[new_round], message_count=1, staff_id=staff_id or None)
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("会话持久化失败")


@router.post("/command", response_model=WorkspaceResponse)
def workspace_command(
    body: WorkspaceRequest,
    request: Request,
    db: Session = Depends(get_db),
    staff: dict = Depends(get_current_staff),
):
    # 复用前端传回的 session_id，以保持确认流程的上下文
    session_id = body.session_id or str(uuid.uuid4())

    logger.info("前台指令: %.100s staff=%s session=%s", body.command, staff["staff_name"], session_id[:8])

    result = route_intent(
        body.command,
        staff_id=staff["staff_id"],
        staff_name=staff["staff_name"],
        session_id=session_id,
        idempotency_key=body.idempotency_key,
    )

    _persist_round(session_id, db, body.command, {**result, "staff_id": staff["staff_id"]})

    return WorkspaceResponse(
        intent=result.get("intent", ""),
        intent_type=result.get("intent_type", ""),
        result=result.get("result", ""),
        session_id=session_id,
        operation_status=result.get("operation_status", "idle"),
        needs_confirmation=result.get("needs_confirmation", False),
        pending_action=result.get("pending_action", ""),
        confirmation_card=result.get("confirmation_card", {}),
        result_card=result.get("result_card", {}),
        tool_data=result.get("tool_data") or {},
    )
