import os
from typing import List, Tuple
from google import genai
from google.genai import types
from app.tools.catalog import search_catalog
from app.tools.memory import get_user_memory
from app.tools.human import flag_for_human
from app.models.schemas import ChatMessage

def get_genai_client() -> genai.Client:
    """Helper to initialize the GenAI Client with either GEMINI_API_KEY or GOOGLE_API_KEY."""
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if api_key:
        return genai.Client(api_key=api_key)
    else:
        return genai.Client()

def run_agent_loop(
    user_id: str,
    session_id: str,
    message: str,
    history: List[ChatMessage]
) -> Tuple[str, List[str]]:
    """
    Executes the conversational agent loop.
    Uses native Google GenAI tool calling to retrieve catalog and user context.

    Returns:
        A tuple of (response_text, list_of_tools_called)
    """
    client = get_genai_client()

    history_contents = []
    for msg in history:
        role = "user" if msg.role == "user" else "model"
        history_contents.append(
            types.Content(
                role=role,
                parts=[types.Part.from_text(text=msg.message)]
            )
        )

    system_instruction = (
        f"You are a SaaS sales assistant. You are currently talking to user_id: '{user_id}'. "
        "Always use tools when product information or user history is needed. "
        "Never invent pricing. Let tools do the work."
    )

    chat = client.chats.create(
        model="gemini-1.5-flash",
        history=history_contents,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=[search_catalog, get_user_memory, flag_for_human],
            temperature=0.0,  
        )
    )

    history_before = len(chat.get_history())

    response = chat.send_message(message)

    new_messages = chat.get_history()[history_before:]
    tools_called = []
    for msg in new_messages:
        if msg.parts:
            for part in msg.parts:
                if hasattr(part, "function_call") and part.function_call:
                    tools_called.append(part.function_call.name)

    tools_called = list(set(tools_called))

    return response.text, tools_called
