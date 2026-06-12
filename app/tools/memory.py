from app.memory import get_memory_backend

def get_user_memory(user_id: str) -> str:
    
    backend = get_memory_backend()
    context = backend.get_recent_context(user_id, limit=10)
    return context
