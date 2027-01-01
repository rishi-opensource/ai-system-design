# 03 · Generation, Citations, Memory & API

Great retrieval still fails if prompts are unversioned, answers hallucinate citations, or conversations live only in browser state.

---

## 1. Versioned Prompts & Grounded Generation

Source: [`prompts/`](../prompts/) · [`app/generation/prompts.py`](../app/generation/prompts.py) · [`app/generation/generator.py`](../app/generation/generator.py) · [`app/generation/citations.py`](../app/generation/citations.py)

Every prompt is a **versioned YAML file** (e.g., `rag_answer.v1.yaml` → `rag_answer.v4.yaml`, `router.v3.yaml`, `sql.v2.yaml`). Switch with `RAG_PROMPT_VERSION=v4` or `latest`.

```mermaid
flowchart LR
    Docs[Top-k Passages] --> Fmt["Fence & Number<br/>[1] source — section"]
    Hist[Summary + Recent Turns<br/>within token budget] --> P[YAML Prompt Template<br/>prompts/rag_answer.v4.yaml]
    Fmt --> P
    Q[Question] --> P
    P --> LLM[Gemini LLM<br/>Structured Output]
    LLM --> Cit[Citation Verifier<br/>app/generation/citations.py]
    Cit -->|weak context| IDK["I don't know based on the documents."]
    Cit -->|verified| Ans[Answer + Checked Sources]
```

**Structured answer rules:**
1. Model returns schema with `answer` + cited chunk IDs + supporting quotes.
2. [`app/generation/citations.py`](../app/generation/citations.py) verifies every cited index actually exists in retrieved passages.
3. If the reranker score falls below `MIN_RELEVANCE`, DocuMind refuses instead of guessing.

Compare prompt versions on the same questions with [`scripts/compare_prompts.py`](../scripts/compare_prompts.py).

---

## 2. Server-Side Memory & Context Engineering

Source: [`app/memory/store.py`](../app/memory/store.py) · [`app/memory/context.py`](../app/memory/context.py) · [`app/memory/conversation.py`](../app/memory/conversation.py)

Memory wraps **around** the LangGraph execution — the graph itself stays stateless:

```mermaid
sequenceDiagram
    participant C as Client (UI / CLI)
    participant A as FastAPI (/chat)
    participant M as ConversationMemory
    participant G as LangGraph

    C->>A: POST /chat {session_id, message}
    A->>M: load(session_id)
    M-->>A: summary + latest messages (≤ token budget)
    A->>G: invoke({question, history})
    G-->>A: {answer, documents, route}
    A->>M: save_turn(session_id, user, assistant)
    opt history exceeds threshold
        M->>M: summarize older turns → store summary
    end
    A-->>C: ChatResponse (or SSE stream)
```

| Storage Backend | Setting | Use Case |
|---|---|---|
| SQLite *(default)* | `SESSION_STORE=sqlite` | Local dev, single server |
| Redis | `SESSION_STORE=redis` | Fast shared ephemeral/TTL state (`uv sync --extra redis`) |
| Postgres | `SESSION_STORE=postgres` | Durable multi-instance production (`uv sync --extra postgres`) |

**Context window assembly** ([`app/memory/context.py`](../app/memory/context.py)):
1. System prompt (immutable prefix → maximizes prompt cache hits).
2. Running summary of older turns (long-term memory).
3. Most recent raw turns that fit inside the token budget (short-term memory).
4. Retrieved passages + current question.

---

## 3. FastAPI Backend & Thin Streamlit Client

Source: [`app/api/main.py`](../app/api/main.py) · [`app/api/services.py`](../app/api/services.py) · [`app/api/errors.py`](../app/api/errors.py) · [`ui/client.py`](../ui/client.py)

```mermaid
flowchart LR
    UI[Streamlit UI<br/>ui/streamlit_app.py] -->|ui/client.py| API[FastAPI]
    CLI[External Clients] --> API
    subgraph Endpoints["app/api/routes/"]
        API --> E1[POST /chat · /chat/stream SSE]
        API --> E2[POST /documents · GET /jobs/:id]
        API --> E3[GET/POST/DELETE /sessions]
        API --> E4[POST /auth/token · /feedback]
        API --> E5[GET /info · /usage · /health · /metrics]
    end
```

**Unified error shape** ([`app/api/errors.py`](../app/api/errors.py)):

```json
{
  "error": {
    "code": "llm_rate_limited",
    "message": "The language model is busy. Retry shortly.",
    "request_id": "req_8f2a..."
  }
}
```

| Upstream Error | HTTP Status | Error Code |
|---|---|---|
| Invalid schema | `422` | `invalid_request` |
| Unauthenticated / bad JWT | `401` | `not_authenticated` |
| Forbidden tenant / role | `403` | `forbidden` |
| Gemini `429` rate limit | `429` | `llm_rate_limited` |
| Gemini `401` / `403` key rejected | `502` | `llm_auth_failed` |
| Gemini `5xx` / network timeout | `503` | `llm_unavailable` |
| Unhandled bug | `500` | `internal_error` *(no stack trace leaked)* |

**Next →** [04 · Agents, Multimodal RAG & Multi-Tenant Security](04-agents-multimodal-and-multi-tenancy.md)
