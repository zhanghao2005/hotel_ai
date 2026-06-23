from sqlalchemy.orm import Session

from models import Conversation
from crud.base import BaseRepository


class ConversationRepository(BaseRepository[Conversation]):
    def __init__(self, db: Session):
        super().__init__(Conversation, db)

    def get_by_session_id(self, session_id: str) -> Conversation | None:
        return (
            self.db.query(Conversation)
            .filter(Conversation.session_id == session_id)
            .order_by(Conversation.updated_at.desc())
            .first()
        )

    def upsert(self, session_id: str, messages: list[dict], message_count: int,
               staff_id: str | None = None) -> Conversation:
        conv = self.get_by_session_id(session_id)
        if conv:
            conv.messages = messages
            conv.message_count = message_count
            if staff_id:
                conv.staff_id = staff_id
        else:
            conv = Conversation(
                id=None,
                session_id=session_id,
                messages=messages,
                message_count=message_count,
                staff_id=staff_id,
            )
            self.db.add(conv)
        self.db.flush()
        return conv
