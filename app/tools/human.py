from datetime import datetime, timezone
from app.db.database import SessionLocal
from app.db.models import ConversationModel, HumanEscalationModel

def flag_for_human(user_id: str, reason: str) -> str:
    """
    Escalates the conversation for human reviewer/agent attention.
    Call this tool when the user asks for a human, expresses frustration, or the query is out of scope.

    Args:
        user_id: The unique identifier of the user (e.g. 'user_123').
        reason: The reason for the escalation (e.g. 'user requested human support').
    """
    with SessionLocal() as session:
        latest_msg = (
            session.query(ConversationModel)
            .filter(ConversationModel.user_id == user_id)
            .order_by(ConversationModel.created_at.desc())
            .first()
        )
        
        if not latest_msg:
            return f"Could not escalate. No conversation history exists for user {user_id}."

        existing = (
            session.query(HumanEscalationModel)
            .filter(HumanEscalationModel.conversation_id == latest_msg.id)
            .first()
        )
        
        if not existing:
            escalation = HumanEscalationModel(
                conversation_id=latest_msg.id,
                user_id=user_id,
                session_id=latest_msg.session_id,
                reason=reason,
                created_at=datetime.now(timezone.utc)
            )
            session.add(escalation)
            session.commit()
            
    return f"Conversation flagged for human review. Reason: {reason}"
