from dataclasses import dataclass, field
from contextlib import contextmanager
from typing import Any

from db.session import SessionLocal


@dataclass
class ToolResult:
    success: bool
    message: str = ""
    data: Any = None
    error: str | None = None

    @classmethod
    def ok(cls, message: str = "", data: Any = None) -> "ToolResult":
        return cls(success=True, message=message, data=data)

    @classmethod
    def fail(cls, error: str, message: str = "") -> "ToolResult":
        return cls(success=False, message=message, error=error)


@contextmanager
def ToolContext():
    """Tool 专用 DB 会话上下文管理器。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
