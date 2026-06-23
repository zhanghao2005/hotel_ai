from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="用户输入",
    )
    session_id: str | None = Field(None, description="会话标识，不传则新建会话")
    idempotency_key: str | None = Field(
        None,
        max_length=64,
        description="幂等键，用于防止重复提交。同一键的重复请求返回缓存结果。",
    )


class ChatResponse(BaseModel):
    intent: str = Field(default="", description="一级意图: query/booking/checkin/checkout")
    intent_type: str = Field(default="", description="二级意图: QUERY/ACTION")
    result: str = Field(default="", description="AI 回复内容")
    session_id: str = Field(default="", description="会话标识")
    needs_confirmation: bool = Field(default=False, description="是否需要用户二次确认（前端应展示确认/取消按钮）")
    pending_action: str = Field(default="", description="待确认的动作类型")
    tool_data: dict = Field(default_factory=dict, description="Tool 返回的结构化业务数据")
