from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.models.schemas import (
    ChatRequest,
    ChatResponse,
    ConversationHistory,
    MemoryResetResponse,
    CatalogResponse,
    AggregatedEvalsResponse,
    HumanReviewLog
)
from app.services.chat_service import ChatService
from app.memory import get_memory_backend
from app.tools.catalog import load_catalog

router = APIRouter()

@router.post(
    "/chat/{user_id}",
    response_model=ChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Send a chat message to the sales assistant"
)
def chat(user_id: str, request: ChatRequest, db: Session = Depends(get_db)):
    try:
        service = ChatService(db)
        return service.handle_chat(
            user_id=user_id,
            message=request.message,
            session_id=request.session_id
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred during chat execution: {str(e)}"
        )

@router.get(
    "/chat/{user_id}/history",
    response_model=ConversationHistory,
    summary="Get complete conversation history for a user"
)
def get_history(user_id: str, db: Session = Depends(get_db)):
    try:
        memory = get_memory_backend(db)
        history = memory.get_history(user_id)
        return ConversationHistory(user_id=user_id, history=history)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve conversation history: {str(e)}"
        )

@router.delete(
    "/chat/{user_id}/memory",
    response_model=MemoryResetResponse,
    summary="Wipe all memory and history for a user (GDPR reset)"
)
def delete_memory(user_id: str, db: Session = Depends(get_db)):
    try:
        memory = get_memory_backend(db)
        memory.delete_all_memory(user_id)
        return MemoryResetResponse(message="User memory and history have been successfully cleared.")
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to clear user memory: {str(e)}"
        )

@router.get(
    "/catalog",
    response_model=CatalogResponse,
    summary="Retrieve the SaaS products/pricing catalog"
)
def get_catalog():
    catalog_data = load_catalog()
    return CatalogResponse(plans=catalog_data.get("plans", []))

@router.get(
    "/health",
    summary="Service health check"
)
def health_check():
    return {"status": "healthy"}

@router.get(
    "/chat/{user_id}/evals",
    response_model=AggregatedEvalsResponse,
    summary="Retrieve aggregated self-evaluation metrics for a user"
)
def get_aggregated_evals(user_id: str, db: Session = Depends(get_db)):
    try:
        memory = get_memory_backend(db)
        metrics = memory.get_aggregated_evals(user_id)
        return AggregatedEvalsResponse(**metrics)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compute evaluation analytics: {str(e)}"
        )

@router.get(
    "/human-review",
    response_model=List[HumanReviewLog],
    summary="Retrieve escalated conversations for human review queue"
)
def get_human_review_queue(db: Session = Depends(get_db)):
    try:
        memory = get_memory_backend(db)
        return memory.get_human_review_queue()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve human review logs: {str(e)}"
        )
