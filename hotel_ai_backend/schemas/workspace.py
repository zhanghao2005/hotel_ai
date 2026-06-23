from pydantic import BaseModel, Field


class WorkspaceRequest(BaseModel):
    command: str = Field(..., min_length=1, max_length=2000, description="自然语言指令")
    session_id: str | None = Field(None, max_length=64, description="会话标识（后续请求传回以保持上下文）")
    idempotency_key: str | None = Field(None, max_length=64, description="幂等键")


class ConfirmRequest(BaseModel):
    session_id: str = Field(..., description="会话标识")
    action: str = Field(..., description="待确认的操作类型")


class WorkspaceResponse(BaseModel):
    intent: str = Field(default="", description="意图: query/booking/checkin/checkout/cancel/room_status")
    intent_type: str = Field(default="", description="QUERY/ACTION")
    result: str = Field(default="", description="AI 回复")
    session_id: str = Field(default="", description="会话标识")
    operation_status: str = Field(default="idle", description="idle/extracting/awaiting_confirm/executing/success/failed")
    needs_confirmation: bool = Field(default=False, description="是否需要二次确认")
    pending_action: str = Field(default="", description="待确认的动作")
    confirmation_card: dict = Field(default_factory=dict, description="确认卡片")
    result_card: dict = Field(default_factory=dict, description="结果卡片")
    tool_data: dict = Field(default_factory=dict, description="结构化业务数据")
