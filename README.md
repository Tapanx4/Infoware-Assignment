# Persistent Sales Assistant Agent

A production-ready conversational API for a B2B SaaS company. The agent remembers user context across multiple sessions, uses real tools to answer questions from a product catalog, performs structured self-evaluation on every response, and escalates conversations to human reviewers if confidence scores fall below threshold.

---

## 🏗️ System Architecture

The workflow below details how a message flows from a client request, through database persistence, tool calling, and structured self-evaluation:

```mermaid
graph TD
    User([User Client]) -->|1. POST /chat/{user_id}| API[FastAPI Routes routes.py]
    API -->|2. Execute Chat Request| ChatService[Chat Service chat_service.py]
    
    subgraph Persistence Layer
        ChatService -->|3. Fetch user history| BaseMemory[Memory Abstraction BaseMemory]
        BaseMemory -->|4. Read/Write| DB[(SQLite Database)]
        ChatService -->|5. Persist user message| BaseMemory
    end

    subgraph Agent Loop & Tool Use
        ChatService -->|6. Initialize Chat Session| AgentLoop[Agent Loop agent_loop.py]
        AgentLoop -->|7. Call native tools| Tools[Tools Layer]
        Tools -->|8. search_catalog| Catalog[search_catalog catalog.py]
        Tools -->|9. get_user_memory| BaseMemory
        Tools -->|10. flag_for_human| Human[flag_for_human human.py]
    end

    AgentLoop -->|11. Return response text & tool logs| ChatService
    
    subgraph Self-Evaluation & Escalation
        ChatService -->|12. Score response| EvalService[Eval Service eval_service.py]
        EvalService -->|13. Structured JSON evaluation| Gemini[Gemini API structured output]
        ChatService -->|14. Determine if confidence < 0.60| Escalation[Escalation Logic]
        Escalation -->|15. Log escalation if flagged| BaseMemory
        ChatService -->|16. Persist evaluation| BaseMemory
    end

    ChatService -->|17. Return ChatResponse| API
    API -->|18. Return final response JSON| User
```

---

## 💾 Memory Design Decisions

### Why SQLite & SQLAlchemy?
For the initial version, memory is stored in a local **SQLite database** managed via **SQLAlchemy ORM**.
- **Pros**: Zero-configuration setup, file-based, fast, and supports transaction-safe operations out-of-the-box.
- **Portability**: All queries run through an abstract repository layer (`BaseMemory`). Switching database engines (e.g. from SQLite to PostgreSQL/MySQL) only requires changing the connection string in a single file (`app/db/database.py`).

### How It Scales
As conversation volume and concurrent users grow, a single file-based SQLite database will face write-locking bottlenecks. At scale, we would swap out the backend to:
1. **Relational Database (PostgreSQL)**: To handle high concurrent read/write transactions, connection pooling, and replication.
2. **Vector DB (e.g. pgvector, Qdrant, Pinecone)**: Instead of querying plain text logs for `get_user_memory`, we would generate vector embeddings of user preferences and perform semantic similarity searches to retrieve the most relevant facts.
3. **Dedicated Semantic Memory (e.g. Mem0)**: An entity-relationship memory graph that continuously updates user attributes, company context, and preferences while ignoring filler chat messages.
4. **Redis Cache**: To cache session states and active contexts for fast access during real-time streaming chats.

---

## 📈 Self-Evaluation Design

### Scoring Methodology
Self-evaluation is triggered automatically after every assistant response using a separate Gemini API invocation. We configure Gemini's structured output mode by passing a strict Pydantic schema (`EvalMetrics`) to ensure clean JSON syntax.
- **Groundedness**: Measures whether the response is fully derived from the catalog context or user memory without hallucinating specs or pricing.
- **Relevance**: Measures how directly the response answers the user's intent.
- **Confidence**: Overall score based on alignment.
- **Deterministic Escalation**: If `confidence < 0.60` or the auditor sets `flagged` to `true`, the chat service automatically overrides the flag, calls `flag_for_human(...)`, and registers the conversation in the human review queue.

### Limitations
1. **Double Inference Cost & Latency**: Running an evaluation call for every response doubles the API cost and introduces additional latency.
2. **Self-Correction Bias**: LLMs acting as their own judges can sometimes suffer from confirmation bias, rating low-quality responses higher than they are.

### Scaling & Production Alternatives
- **Dedicated Small Evaluator Model**: Run a smaller fine-tuned model (like Llama-3-8B-Instruct) specifically trained on grading criteria, or use open-source frameworks like **Ragas** / **TruLens**.
- **Deterministic Validations**: Parse numbers and key terms (like plan pricing) using regular expressions or JSON schemas to check they match catalog database values exactly, bypassing the LLM.

---

## 🚀 Deployment to Railway

The backend is fully optimized for **Railway** deployment. It dynamically configures its listening port using the `PORT` environment variable.

### Deployment Instructions
1. Create a new project on Railway.
2. Link your GitHub repository.
3. Add the following variables under the **Variables** tab:
   - `GEMINI_API_KEY`: Your Gemini API key.
   - `MEMORY_BACKEND`: `sqlite` (defaults to sqlite).
   - `DATABASE_URL`: `sqlite:///./sales_assistant.db` (or a PostgreSQL connection string for scaling).
4. Deploy!

---

## 🧪 Demonstration & Verification

Below are two sequential `curl` commands demonstrating persistent cross-session memory and context continuity:

### 1. Call 1: Discuss pricing of the Enterprise plan (sets context)
```bash
curl -X POST "https://YOUR-RAILWAY-APP-URL.up.railway.app/chat/user_sales_101" \
     -H "Content-Type: application/json" \
     -d '{"message": "What is the price of your Enterprise plan?"}'
```
*Expected Response*: The agent calls `search_catalog` and responds that the Enterprise plan is $499/mo, including SSO and audit logs. The conversation history is persisted.

### 2. Call 2: Inquire about features of that plan (uses context)
```bash
curl -X POST "https://YOUR-RAILWAY-APP-URL.up.railway.app/chat/user_sales_101" \
     -H "Content-Type: application/json" \
     -d '{"message": "Does that include SSO?"}'
```
*Expected Response*: The agent automatically calls `get_user_memory` to fetch the context of the previous turn. It recognizes that "that" refers to the Enterprise plan and answers "Yes, the Enterprise plan includes SSO..." instead of hallucinating or asking for clarification.

---

## 🛠️ Local Development

### 1. Install dependencies
```bash
py -m pip install -r requirements.txt
```

### 2. Setup environment keys
Create a `.env` file in the root folder:
```env
GEMINI_API_KEY=your_gemini_api_key
```

### 3. Run the application
```bash
py -m uvicorn app.main:app --reload
```

### 4. Run automated tests
```bash
py -m pytest
```
