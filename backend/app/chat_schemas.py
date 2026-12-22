
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):

    message: str = Field(
        min_length=1,
        max_length=4000,
        examples=[
            "Order something spicy under 300 rupees"
        ],
    )

    conversation_id: str | None = Field(
        default=None,
        max_length=36,
    )


class ToolExecutionTrace(BaseModel):

    tool_name: str

    arguments: dict

    success: bool

    execution_time_milliseconds: float


class ChatResponse(BaseModel):

    conversation_id: str

    message: str

    tool_executions: list[ToolExecutionTrace]

    requires_confirmation: bool

    input_tokens: int = 0

    output_tokens: int = 0

    total_tokens: int = 0

    response_time_milliseconds: float
