import os
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Set testing environment variables before importing app
os.environ["MEMORY_BACKEND"] = "sqlite"
os.environ["DATABASE_URL"] = "sqlite:///./test_sales_assistant.db"

from app.main import app
from app.db.database import Base, get_db
from app.models.schemas import EvalMetrics

# Set up test database
engine = create_engine("sqlite:///./test_sales_assistant.db", connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

# Override the database dependency in FastAPI
app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_db():
    # Create tables before each test
    Base.metadata.create_all(bind=engine)
    yield
    # Drop tables after each test
    Base.metadata.drop_all(bind=engine)

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}

def test_get_catalog():
    response = client.get("/catalog")
    assert response.status_code == 200
    data = response.json()
    assert "plans" in data
    assert len(data["plans"]) >= 3
    # Check starter plan details
    starter = next(p for p in data["plans"] if p["name"] == "Starter")
    assert starter["price"] == "$49/mo"
    assert "5 users" in starter["features"]

@patch("app.services.chat_service.run_agent_loop")
@patch("app.services.chat_service.evaluate_response")
def test_chat_workflow_and_persistence(mock_eval, mock_agent):
    # Setup mocks
    mock_agent.return_value = ("Pricing for Enterprise is $499/mo, including SSO.", ["search_catalog", "get_user_memory"])
    mock_eval.return_value = EvalMetrics(
        groundedness=0.95,
        relevance=0.98,
        confidence=0.90,
        flagged=False,
        reasoning="Response matches catalog and answers query"
    )

    user_id = "test_user_789"
    
    # 1. Send first message (creates session automatically)
    payload = {"message": "Show me the pricing for enterprise"}
    response = client.post(f"/chat/{user_id}", json=payload)
    assert response.status_code == 200
    
    data = response.json()
    assert data["response"] == "Pricing for Enterprise is $499/mo, including SSO."
    assert data["eval"]["confidence"] == 0.90
    assert data["eval"]["flagged"] is False
    assert "search_catalog" in data["tools_called"]
    assert "get_user_memory" in data["tools_called"]
    session_id = data["session_id"]
    assert session_id is not None

    # 2. Check conversation history
    history_resp = client.get(f"/chat/{user_id}/history")
    assert history_resp.status_code == 200
    history_data = history_resp.json()
    assert history_data["user_id"] == user_id
    assert len(history_data["history"]) == 2
    assert history_data["history"][0]["role"] == "user"
    assert history_data["history"][0]["message"] == "Show me the pricing for enterprise"
    assert history_data["history"][1]["role"] == "assistant"
    assert history_data["history"][1]["message"] == "Pricing for Enterprise is $499/mo, including SSO."

    # 3. Check evaluations analytics
    evals_resp = client.get(f"/chat/{user_id}/evals")
    assert evals_resp.status_code == 200
    evals_data = evals_resp.json()
    assert evals_data["total_responses"] == 1
    assert evals_data["average_confidence"] == 0.90
    assert evals_data["flagged_percentage"] == 0.0

@patch("app.services.chat_service.run_agent_loop")
@patch("app.services.chat_service.evaluate_response")
def test_human_escalation_and_review_endpoint(mock_eval, mock_agent):
    # Setup mocks with low confidence to trigger escalation
    mock_agent.return_value = ("I cannot answer this pricing inquiry.", ["flag_for_human"])
    mock_eval.return_value = EvalMetrics(
        groundedness=0.20,
        relevance=0.30,
        confidence=0.25, # < 0.60
        flagged=False, # will be set to True by chat service
        reasoning="Low relevance and confidence score"
    )

    user_id = "test_frustrated_user"
    payload = {"message": "I need custom discount pricing now!"}
    
    response = client.post(f"/chat/{user_id}", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["eval"]["flagged"] is True  # Coerced to True
    assert "flag_for_human" in data["tools_called"]

    # Check human review queue
    review_resp = client.get("/human-review")
    assert review_resp.status_code == 200
    review_data = review_resp.json()
    assert len(review_data) == 1
    assert review_data[0]["user_id"] == user_id
    assert review_data[0]["reason"] == "Low relevance and confidence score"

@patch("app.services.chat_service.run_agent_loop")
@patch("app.services.chat_service.evaluate_response")
def test_gdpr_memory_reset(mock_eval, mock_agent):
    mock_agent.return_value = ("Response", [])
    mock_eval.return_value = EvalMetrics(groundedness=1.0, relevance=1.0, confidence=1.0, flagged=False, reasoning="")

    user_id = "gdpr_user"
    
    # Send message to populate
    client.post(f"/chat/{user_id}", json={"message": "hello"})
    
    # Verify history exists
    hist = client.get(f"/chat/{user_id}/history").json()
    assert len(hist["history"]) > 0

    # Delete memory
    del_resp = client.delete(f"/chat/{user_id}/memory")
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "success"

    # Verify history is empty
    hist_empty = client.get(f"/chat/{user_id}/history").json()
    assert len(hist_empty["history"]) == 0

def test_catalog_search_tool():
    from app.tools.catalog import search_catalog

    # Exact plan name search
    res = search_catalog("Tell me about the Starter plan")
    assert "Plan: Starter" in res
    assert "$49/mo" in res
    assert "5 users" in res

    # General pricing search
    res_general = search_catalog("How much do you cost?")
    assert "Here is the full product catalog" in res_general
    assert "Starter" in res_general
    assert "Growth" in res_general
    assert "Enterprise" in res_general

    # Fuzzy/close match on features
    res_fuzzy = search_catalog("do you support sso?")
    assert "Plan: Enterprise" in res_fuzzy
    assert "SSO" in res_fuzzy
