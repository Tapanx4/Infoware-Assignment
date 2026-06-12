import uuid
from typing import Optional
from sqlalchemy.orm import Session
from app.memory import get_memory_backend
from app.agents.agent_loop import run_agent_loop
from app.services.eval_service import evaluate_response
from app.models.schemas import ChatResponse, EvalMetrics
from app.tools.human import flag_for_human

class ChatService:
    """Coordinates message storage, agent loop execution, evaluation scoring, and escalations."""

    def __init__(self, db_session: Session):
        self.db = db_session
        self.memory = get_memory_backend(db_session)

    def handle_chat(
        self,
        user_id: str,
        message: str,
        session_id: Optional[str] = None
    ) -> ChatResponse:
        if not session_id:
            session_id = str(uuid.uuid4())

        history = self.memory.get_history(user_id)

        self.memory.add_message(user_id, session_id, "user", message)

        response_text, tools_called = run_agent_loop(user_id, session_id, message, history)
        assistant_msg_id = self.memory.add_message(user_id, session_id, "assistant", response_text)

        eval_metrics = evaluate_response(user_id, message, response_text)

        if eval_metrics.confidence < 0.60 or eval_metrics.flagged or "flag_for_human" in tools_called:
            eval_metrics.flagged = True
            
            reason = eval_metrics.reasoning or "Confidence below threshold"
            self.memory.add_escalation(
                conversation_id=assistant_msg_id,
                user_id=user_id,
                session_id=session_id,
                reason=reason
            )
            
            if "flag_for_human" not in tools_called:
                tools_called.append("flag_for_human")

        self.memory.add_evaluation(assistant_msg_id, eval_metrics)

        return ChatResponse(
            response=response_text,
            eval=eval_metrics,
            tools_called=tools_called,
            session_id=session_id
        )
