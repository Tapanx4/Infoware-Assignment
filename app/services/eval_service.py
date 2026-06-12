import os
from google import genai
from google.genai import types
from app.models.schemas import EvalMetrics
from app.tools.catalog import search_catalog
from app.tools.memory import get_user_memory

def get_genai_client() -> genai.Client:
    """Helper to initialize the GenAI Client with either GEMINI_API_KEY or GOOGLE_API_KEY."""
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if api_key:
        return genai.Client(api_key=api_key)
    else:
        return genai.Client()

def evaluate_response(
    user_id: str,
    query: str,
    response_text: str
) -> EvalMetrics:
    """
    Evaluates the assistant's response against the retrieved user history and catalog context.
    Uses Gemini structured JSON outputs via Pydantic schema validation.
    """
    client = get_genai_client()

    user_context = get_user_memory(user_id)
    catalog_context = search_catalog(query)

    prompt = f"""
    Evaluate the following Assistant Response against the User Query and the Retrieved Context.

    User Query: "{query}"

    Retrieved Context:
    --- USER CONTEXT ---
    {user_context}
    --- CATALOG CONTEXT ---
    {catalog_context}

    Assistant Response:
    "{response_text}"
    """

    system_instruction = (
        "You are an independent AI quality auditor. Evaluate the sales response strictly. "
        "Calculate 'groundedness' based on whether the details in the response are present in the catalog context or user history. "
        "Calculate 'relevance' based on how directly the response addresses the user query. "
        "Calculate 'confidence' as an overall score. "
        "Set 'flagged' to true if the response contains incorrect pricing, is not grounded, "
        "or if the assistant indicates that human help is needed."
    )

    try:
        response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=EvalMetrics,
                temperature=0.0,
            )
        )
        eval_metrics = EvalMetrics.model_validate_json(response.text)
        return eval_metrics
    except Exception as e:
        return EvalMetrics(
            groundedness=0.5,
            relevance=0.5,
            confidence=0.5,
            flagged=True,
            reasoning=f"Evaluation failed due to error: {str(e)}. Defaulted to flagged."
        )
