# AI System Design: DocuMind

**DocuMind** is a production-oriented **RAG & AI System Design** reference application powered by **Google Gemini (`GOOGLE_API_KEY`)**, **LangGraph**, **FastAPI**, **Streamlit**, **Chroma / Qdrant**, **Redis / RQ**, and **OpenTelemetry / Prometheus**.

> **Stack:** Python 3.11+ · `uv` · Google Gemini (`gemini-2.5-flash`, `gemini-2.5-pro`, `models/gemini-embedding-001`) · LangChain · LangGraph · Chroma · Qdrant · FastAPI · Streamlit · Redis · Postgres · Docker

---

## Documentation (`docs/`)

Visual, diagram-first guides with minimal theory, architecture/sequence flows, code snippets, and direct links into the codebase:

| # | Guide | Key Topics Covered |
|---|---|---|
| 01 | [Architecture & Ingestion Pipeline](docs/01-architecture-and-ingestion.md) | System architecture, LangGraph flow, provider factories, loader registry, idempotent chunk IDs |
| 02 | [Chunking, Embeddings, Vector DBs & Retrieval](docs/02-chunking-embeddings-and-retrieval.md) | Fixed/recursive/markdown chunking, contextual headers, Chroma vs Qdrant, hybrid BM25 + vector (RRF), query transforms, reranking |
| 03 | [Generation, Citations, Memory & API](docs/03-generation-memory-and-api.md) | Versioned YAML prompts, structured citations, server-side memory (SQLite/Redis/Postgres), token budgets, FastAPI & SSE streaming |
| 04 | [Agents, Multimodal RAG & Multi-Tenant Security](docs/04-agents-multimodal-and-multi-tenancy.md) | Corrective RAG vs ReAct agent, read-only SQL & web tools, tables/images/CSV parsing, JWT/API-key auth, fail-closed tenant/group scoping |
| 05 | [Evaluation, Testing & Guardrails](docs/05-evaluation-testing-and-guardrails.md) | Golden dataset & CI quality gate, LLM-as-judge, 3-layer testing (537 unit / integration / live), defence-in-depth & NeMo Guardrails |
| 06 | [Performance, Caching, Cost & Observability](docs/06-performance-cost-and-observability.md) | Exact/semantic answer cache, model routing, token budgets & cost ledger, JSON logs, Prometheus/Grafana, OpenTelemetry, feedback flywheel |
| 07 | [Background Workers & Incremental Indexing](docs/07-workers-and-incremental-indexing.md) | Content-hash incremental indexing, delete/re-index, Redis/RQ async queue, transient vs permanent retry state machine |
| 08 | [Reliability, Docker, Kubernetes & Cloud Deployment](docs/08-reliability-and-deployment.md) | *(Reference)* Retries/timeouts/circuit breakers/fallbacks, multi-stage Dockerfile, K8s/GKE & managed cloud topology |
| 09 | [Capacity Estimation & Case Studies](docs/09-capacity-and-case-studies.md) | Worked QPS/RAM/token estimates + 4 AI system-design case studies (Enterprise RAG, Code Search, Support Bot, Research Assistant) |
| 10 | [Advanced Concepts](docs/10-advanced-concepts.md) | MCP (Model Context Protocol), multi-agent patterns, prompting vs RAG vs fine-tuning, GraphRAG, semantic routing |

---

## High-Level Flow

```mermaid
flowchart LR
    subgraph Ingestion["1 · Ingestion (offline / async workers)"]
        F[PDF · DOCX · HTML · CSV · MD] --> L[Loaders] --> C[Chunker] --> I[Hash Index] --> E[Gemini Embeddings] --> V[(Chroma / Qdrant)]
    end
    subgraph Query["2 · Query (online, per request)"]
        Q[User Question] --> G1[Input Guard] --> CA[Cache] --> R[Route / Agent] --> H[Hybrid Retrieve + Rerank] --> GEN[Gemini + Citations] --> G2[Output Guard] --> A[Answer + Sources]
    end
    V -. scoped similarity .-> H
```

---

## Quick Start

### Prerequisites
- Python **3.11+** and [`uv`](https://docs.astral.sh/uv/)
- A free **Google AI Studio** API key from [aistudio.google.com/apikey](https://aistudio.google.com/apikey)

### 1. Install & Configure
```bash
git clone git@github.com:rishi-opensource/ai-system-design.git
cd ai-system-design
uv sync --extra workers

cp .env.example .env
# Add your key to .env:
#   GOOGLE_API_KEY=AIza...
#   LLM_MODEL=gemini-2.5-flash
#   EMBEDDING_MODEL=models/gemini-embedding-001
```

### 2. Verify Setup & Tests
```bash
uv run python scripts/check_setup.py     # live Gemini smoke test
uv run pytest -q                         # offline unit test suite (no API key needed)
uv run ruff check app ui evals scripts tests
```

### 3. Run DocuMind
```bash
# Ingest sample documents
uv run python -m app.cli ingest

# Option A: CLI chat
uv run python -m app.cli chat

# Option B: FastAPI backend + Streamlit UI (two terminals)
uv run python -m app.cli serve                       # http://localhost:8000/docs
uv run streamlit run ui/streamlit_app.py             # http://localhost:8501
```

### 4. Optional Infrastructure (Docker)
```bash
docker compose up -d qdrant redis postgres           # production stores & worker queue
docker compose up -d prometheus grafana jaeger       # observability stack
```

---

## Repository Layout

```text
.
├── docs/                # Visual AI system-design guides (01–10)
├── app/
│   ├── api/             # FastAPI routes, schemas, errors, services
│   ├── auth/            # Users, API keys, JWT tokens, RBAC scopes
│   ├── cache/           # Exact & semantic answer cache
│   ├── generation/      # Versioned prompts, structured citations, routing, streaming
│   ├── graph/           # LangGraph workflow & ReAct agent
│   ├── guardrails/      # Input/output guards, document screening, NeMo Guardrails
│   ├── ingestion/       # Loaders, chunkers, contextual headers, incremental index
│   ├── memory/          # SQLite/Redis/Postgres sessions, context window, summaries
│   ├── observability/   # JSON logs, Prometheus metrics, OTel tracing, feedback
│   ├── providers/       # Gemini LLM, Gemini embeddings, Chroma/Qdrant factories
│   ├── retrieval/       # Hybrid BM25+vector (RRF), query transforms, reranker, filters
│   ├── tools/           # Read-only SQL database & web search tools
│   ├── usage/           # Pricing, token/cost tracker, per-user daily budget ledger
│   └── workers/         # Redis/RQ background ingestion queue & retry workers
├── evals/               # Golden dataset, metrics, LLM judge, perf/cache/attack evals
├── prompts/             # Versioned YAML prompt templates
├── ui/                  # Thin Streamlit client (talks HTTP/SSE to FastAPI)
├── tests/               # Unit (offline), integration (Docker), and live (Gemini) tests
├── scripts/             # Setup check, chunking/retrieval/prompt experiments, GraphRAG demo
├── observability/       # Prometheus config, alerts, Grafana dashboards
├── sections/            # Original step-by-step lesson notes (01–17)
├── docker-compose.yml   # Local Qdrant, Redis, Postgres, Prometheus, Grafana, Jaeger
├── syllabus.md          # Full course outline
└── pyproject.toml       # Dependencies managed with uv
```

---

## License

See [LICENSE](LICENSE).
