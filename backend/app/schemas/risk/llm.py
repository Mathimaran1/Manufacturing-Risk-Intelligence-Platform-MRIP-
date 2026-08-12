from pydantic import BaseModel
from typing import Optional, List


class ChatMessage(BaseModel):
    role: str  # "user" or "assistant"
    content: str


class LLMQueryRequest(BaseModel):
    question: str
    sales_order_id: Optional[str] = None
    mode: Optional[str] = "universal"
    chat_history: Optional[List[ChatMessage]] = None


class LLMQueryResponse(BaseModel):
    answer: str
    sales_order_id: Optional[str] = None
    risk_level: Optional[str] = None
    root_cause: Optional[str] = None
    revenue_at_risk: Optional[float] = None
    delay_days: Optional[int] = None
