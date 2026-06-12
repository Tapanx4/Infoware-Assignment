from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict

class ChatRequest(BaseModel):
    message: str = Field(..., description="The user's message to the sales assistant")
    session_id: Optional[str] = Field(None, description="Optional session UUID. A new one will be generated if not provided.")

class EvalMetrics(BaseModel):
    groundedness: float = Field(..., ge=0.0, le=1.0, description="Groundedness rating of the response")
    relevance: float = Field(..., ge=0.0, le=1.0, description="Relevance rating of the response")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Overall confidence score of the assistant")
    flagged: bool = Field(..., description="Whether this response requires human escalation")
    reasoning: str = Field(..., description="Brief explanation for the given evaluation scores")

class ChatResponse(BaseModel):
    response: str = Field(..., description="The sales assistant's response text")
    eval: EvalMetrics = Field(..., description="Evaluation results for the response")
    tools_called: List[str] = Field(default_factory=list, description="List of tools invoked during generation")
    session_id: str = Field(..., description="Session identifier (UUID)")

class ChatMessage(BaseModel):
    role: str = Field(..., description="Role of the sender: 'user' or 'assistant'")
    message: str = Field(..., description="The content of the message")
    created_at: datetime = Field(..., description="Timestamp of the message creation in UTC")

    model_config = ConfigDict(from_attributes=True)

class ConversationHistory(BaseModel):
    user_id: str = Field(..., description="The user identifier")
    history: List[ChatMessage] = Field(..., description="Complete message history across sessions")

class MemoryResetResponse(BaseModel):
    status: str = Field("success", description="Status of the operation")
    message: str = Field(..., description="Message details")

class Plan(BaseModel):
    name: str = Field(..., description="Name of the SaaS plan")
    price: str = Field(..., description="Price string (e.g. $49/mo)")
    features: List[str] = Field(..., description="List of features included in the plan")
    description: Optional[str] = Field(None, description="Short explanation of the plan")

class CatalogResponse(BaseModel):
    plans: List[Plan] = Field(..., description="List of all product/pricing plans")

class AggregatedEvalsResponse(BaseModel):
    average_confidence: float = Field(..., description="Average confidence score across all responses for the user")
    flagged_percentage: float = Field(..., description="Percentage of responses that were flagged for human escalation")
    total_responses: int = Field(..., description="Total number of evaluated responses for the user")
    response_quality_metrics: dict = Field(..., description="Summary of average metrics (groundedness, relevance)")

class HumanReviewLog(BaseModel):
    id: int = Field(..., description="The unique escalation record ID")
    conversation_id: int = Field(..., description="ID of the conversation that was flagged")
    user_id: str = Field(..., description="The user ID")
    session_id: str = Field(..., description="The session ID")
    reason: str = Field(..., description="Reason for escalation")
    created_at: datetime = Field(..., description="Timestamp when the escalation occurred")

    model_config = ConfigDict(from_attributes=True)
