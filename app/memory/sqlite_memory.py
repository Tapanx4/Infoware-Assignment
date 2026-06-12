from typing import List, Dict, Any
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.memory.base import BaseMemory
from app.db.database import SessionLocal
from app.db.models import ConversationModel, EvaluationModel, HumanEscalationModel
from app.models.schemas import ChatMessage, EvalMetrics, HumanReviewLog

class SQLiteMemory(BaseMemory):
    """SQLite implementation of the BaseMemory backend using SQLAlchemy."""

    def __init__(self, db_session: Session = None):
        """
        Initialize the SQLiteMemory.
        If a db_session is provided, it is reused. Otherwise, new sessions
        are opened and closed dynamically per operation.
        """
        self.session = db_session

    def _get_session(self) -> Session:
        if self.session is not None:
            return self.session
        return SessionLocal()

    def get_history(self, user_id: str) -> List[ChatMessage]:
        session = self._get_session()
        try:
            records = (
                session.query(ConversationModel)
                .filter(ConversationModel.user_id == user_id)
                .order_by(ConversationModel.created_at.asc())
                .all()
            )
            return [
                ChatMessage(
                    role=r.role,
                    message=r.message,
                    created_at=r.created_at.replace(tzinfo=timezone.utc) if r.created_at.tzinfo is None else r.created_at
                )
                for r in records
            ]
        finally:
            if self.session is None:
                session.close()

    def add_message(self, user_id: str, session_id: str, role: str, message: str) -> int:
        session = self._get_session()
        try:
            record = ConversationModel(
                user_id=user_id,
                session_id=session_id,
                role=role,
                message=message,
                created_at=datetime.now(timezone.utc)
            )
            session.add(record)
            session.commit()
            session.refresh(record)
            return record.id
        except Exception:
            session.rollback()
            raise
        finally:
            if self.session is None:
                session.close()

    def get_recent_context(self, user_id: str, limit: int = 10) -> str:
        session = self._get_session()
        try:
            records = (
                session.query(ConversationModel)
                .filter(ConversationModel.user_id == user_id)
                .order_by(ConversationModel.created_at.desc())
                .limit(limit)
                .all()
            )
            records.reverse()
            
            if not records:
                return "No prior conversation history exists for this user."

            formatted_history = []
            for r in records:
                formatted_history.append(f"{r.role}: {r.message}")
            return "\n".join(formatted_history)
        finally:
            if self.session is None:
                session.close()

    def delete_all_memory(self, user_id: str):
        session = self._get_session()
        try:
            session.query(ConversationModel).filter(ConversationModel.user_id == user_id).delete(synchronize_session=False)
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            if self.session is None:
                session.close()

    def get_aggregated_evals(self, user_id: str) -> Dict[str, Any]:
        session = self._get_session()
        try:
            evals = (
                session.query(EvaluationModel)
                .join(ConversationModel)
                .filter(ConversationModel.user_id == user_id)
                .all()
            )
            
            total = len(evals)
            if total == 0:
                return {
                    "average_confidence": 0.0,
                    "flagged_percentage": 0.0,
                    "total_responses": 0,
                    "response_quality_metrics": {
                        "average_groundedness": 0.0,
                        "average_relevance": 0.0
                    }
                }

            avg_conf = sum(e.confidence for e in evals) / total
            avg_groundedness = sum(e.groundedness for e in evals) / total
            avg_relevance = sum(e.relevance for e in evals) / total
            flagged_count = sum(1 for e in evals if e.flagged)
            flagged_pct = (flagged_count / total) * 100.0

            return {
                "average_confidence": round(avg_conf, 2),
                "flagged_percentage": round(flagged_pct, 2),
                "total_responses": total,
                "response_quality_metrics": {
                    "average_groundedness": round(avg_groundedness, 2),
                    "average_relevance": round(avg_relevance, 2)
                }
            }
        finally:
            if self.session is None:
                session.close()

    def get_human_review_queue(self) -> List[HumanReviewLog]:
        session = self._get_session()
        try:
            records = (
                session.query(HumanEscalationModel)
                .order_by(HumanEscalationModel.created_at.desc())
                .all()
            )
            return [
                HumanReviewLog(
                    id=r.id,
                    conversation_id=r.conversation_id,
                    user_id=r.user_id,
                    session_id=r.session_id,
                    reason=r.reason,
                    created_at=r.created_at.replace(tzinfo=timezone.utc) if r.created_at.tzinfo is None else r.created_at
                )
                for r in records
            ]
        finally:
            if self.session is None:
                session.close()

    def add_evaluation(self, conversation_id: int, eval_data: EvalMetrics):
        session = self._get_session()
        try:
            record = EvaluationModel(
                conversation_id=conversation_id,
                groundedness=eval_data.groundedness,
                relevance=eval_data.relevance,
                confidence=eval_data.confidence,
                flagged=eval_data.flagged,
                reasoning=eval_data.reasoning,
                created_at=datetime.now(timezone.utc)
            )
            session.add(record)
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            if self.session is None:
                session.close()

    def add_escalation(self, conversation_id: int, user_id: str, session_id: str, reason: str):
        session = self._get_session()
        try:
            exists = session.query(HumanEscalationModel).filter(HumanEscalationModel.conversation_id == conversation_id).first()
            if exists:
                return

            record = HumanEscalationModel(
                conversation_id=conversation_id,
                user_id=user_id,
                session_id=session_id,
                reason=reason,
                created_at=datetime.now(timezone.utc)
            )
            session.add(record)
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            if self.session is None:
                session.close()
