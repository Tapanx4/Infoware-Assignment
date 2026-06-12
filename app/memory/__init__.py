import os
from sqlalchemy.orm import Session
from app.memory.base import BaseMemory
from app.memory.sqlite_memory import SQLiteMemory

def get_memory_backend(db_session: Session = None) -> BaseMemory:
    """
    Factory function to retrieve the active memory backend.
    Reads from MEMORY_BACKEND environment variable. Defaults to 'sqlite'.
    """
    backend_type = os.getenv("MEMORY_BACKEND", "sqlite").lower()

    if backend_type == "sqlite":
        return SQLiteMemory(db_session)
    else:
        return SQLiteMemory(db_session)
