from abc import ABC, abstractmethod
from typing import List, Dict, Any
from app.models.schemas import ChatMessage, EvalMetrics, HumanReviewLog

class BaseMemory(ABC):
    """Abstract Base Class defining the contract for memory/persistence backends."""

    @abstractmethod
    def get_history(self, user_id: str) -> List[ChatMessage]:
        """Retrieve the complete conversation history for a user across all sessions."""
        pass

    @abstractmethod
    def add_message(self, user_id: str, session_id: str, role: str, message: str) -> int:
        """
        Store a message (from user or assistant) in the database.
        Returns the ID of the created conversation record.
        """
        pass

    @abstractmethod
    def get_recent_context(self, user_id: str, limit: int = 10) -> str:
        """
        Retrieve recent conversation context for the user to be injected into LLM tools.
        Returns a formatted string representing the past interactions.
        """
        pass

    @abstractmethod
    def delete_all_memory(self, user_id: str):
        """Wipe all conversations, evaluations, and human review logs associated with a user."""
        pass

    @abstractmethod
    def get_aggregated_evals(self, user_id: str) -> Dict[str, Any]:
        """Retrieve aggregated metrics of self-evaluation scores for a specific user."""
        pass

    @abstractmethod
    def get_human_review_queue(self) -> List[HumanReviewLog]:
        """Fetch all escalated chat messages flagged for human review."""
        pass

    @abstractmethod
    def add_evaluation(self, conversation_id: int, eval_data: EvalMetrics):
        """Persist self-evaluation metrics for a specific conversation response."""
        pass

    @abstractmethod
    def add_escalation(self, conversation_id: int, user_id: str, session_id: str, reason: str):
        """Escalate a low confidence or flagged response to the human review table."""
        pass
