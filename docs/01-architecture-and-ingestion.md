# 01 · Architecture & Ingestion Pipeline

DocuMind is a production-oriented **RAG (Retrieval-Augmented Generation)** system built on **Google Gemini (`gemini-2.5-flash` / `models/gemini-embedding-001`)**, **LangGraph**, **FastAPI**, **Streamlit**, **Chroma/Qdrant**, **Redis/RQ**, and **OpenTelemetry/Prometheus**.

---

## 1. End-to-End System Architecture

```mermaid
flowchart TB
    User([User / Browser]) --> UI[Streamlit UI<br/>ui/streamlit_app.py]
    UI -->|HTTP / SSE| API[FastAPI Server<br/>app/api/main.py]

    subgraph Core["Application Layer (app/)"]
        API --> Auth[Auth & RBAC<br/>app/auth/]
        API --> Mem[Memory / Sessions<br/>app/memory/]
        API --> Graph[LangGraph Orchestrator<br/>app/graph/builder.py]
        Graph --> Guards[Input / Output Guards<br/>app/guardrails/]
        Graph --> Cache[Exact / Semantic Cache<br/>app/cache/]
        Graph --> Ret[Hybrid Retriever + Rerank<br/>app/retrieval/]
        Graph --> Tools[SQL & Web Tools<br/>app/tools/]
        Graph --> Gen[Prompt + Gemini LLM<br/>app/generation/]
    end

    subgraph Async["Ingestion Pipeline"]
        API -->|upload job| Q[(Redis Queue<br/>app/workers/)]
        Q --> W[RQ Worker<br/>app/workers/tasks.py]
        W --> Ing[Loaders → Chunker → Index<br/>app/ingestion/]
    end

    Ret --> VDB[(Chroma / Qdrant<br/>app/providers/vectorstore.py)]
    Ing --> VDB
    Mem --> DB[(SQLite / Redis / Postgres)]
    Gen --> LLM([Google Gemini API])
    Core --> Obs[Logs · Metrics · Traces<br/>app/observability/]
```

---

## 2. Core Design Patterns

| Pattern | Implementation | Why |
|---|---|---|
| **Single config source** | [`app/config.py`](../app/config.py) | Pydantic `Settings` reads `.env` once; `SecretStr` masks API keys |
| **Provider factories** | [`app/providers/`](../app/providers/) | `get_llm()`, `get_embeddings()`, `get_vector_store()` isolate vendors |
| **Injectable graph nodes** | [`app/graph/nodes.py`](../app/graph/nodes.py) | `make_*_node(dep)` enables 100% offline unit tests with fakes |
| **Thin UI client** | [`ui/client.py`](../ui/client.py) | Streamlit talks only HTTP/SSE to FastAPI — one backend, many clients |

```python
# app/providers/llm.py — single place that instantiates Gemini
def get_llm(settings: Settings, model: str | None = None) -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=model or settings.llm_model,
        temperature=settings.temperature,
        google_api_key=settings.google_api_key,
        max_retries=2,
        max_output_tokens=settings.max_answer_tokens or None,
    )
```

---

## 3. LangGraph Execution Flow

Source: [`app/graph/builder.py`](../app/graph/builder.py) · [`app/graph/state.py`](../app/graph/state.py)

```mermaid
flowchart LR
    S((START)) --> GI[guard_input]
    GI -->|blocked| GO
    GI -->|safe| CL[cache_lookup]
    CL -->|hit| END((END))
    CL -->|miss| R{route}
    R -->|chat| C[chat]
    R -->|database| DB[database<br/>text-to-SQL]
    R -->|web| W[web_search]
    R -->|documents| T[transform]
    T --> Ret[retrieve]
    Ret --> Rk[rerank]
    Rk --> G{grade}
    G -->|good| Gen[generate]
    G -->|retry| Ry[retry]
    Ry --> Ret
    G -->|fallback| W
    DB --> Gen
    W --> Gen
    C --> GO[guard_output]
    Gen --> GO
    GO --> CS[cache_store]
    CS --> END
```

Every feature (guards, cache, grading, web, SQL) is **optional** — `build_graph()` adds nodes only when enabled in [`app/config.py`](../app/config.py).

---

## 4. Document Ingestion Pipeline

Source: [`app/ingestion/loaders.py`](../app/ingestion/loaders.py) · [`app/ingestion/pipeline.py`](../app/ingestion/pipeline.py) · [`app/ingestion/index.py`](../app/ingestion/index.py)

```mermaid
flowchart LR
    F[Input File<br/>PDF · DOCX · HTML · CSV · MD · TXT] --> L[Loader Registry<br/>LOADERS]
    L --> D[Clean Markdown Text<br/>+ Tables + Image Captions]
    D --> C[Chunker<br/>fixed / recursive / markdown]
    C --> X[Contextual Prefix<br/>off / headers / llm]
    X --> H[Deterministic Hash ID<br/>sha256]
    H --> E[Gemini Embeddings<br/>models/gemini-embedding-001]
    E --> V[(Chroma / Qdrant)]
```

### Loader Registry Pattern

| Extension | Loader Strategy | Key Metadata |
|---|---|---|
| `.pdf` | Page-by-page + layout tables (`pdfplumber`) + optional image vision captions | `source`, `page`, `content_type` |
| `.docx` | Walks body in reading order; headings → `#`, tables → Markdown | `source`, `title`, `file_type` |
| `.html` / `.htm` | Strips nav/scripts/footer (`BeautifulSoup`), keeps semantic tags | `source`, `title` |
| `.csv` | One `Document` per row (`column: value` lines) | `source`, `row` |
| `.md` / `.txt` | Raw UTF-8 text preserving headings | `source` |

> **Key idea:** All loaders normalize structure into **Markdown headings & tables**, so one structure-aware chunker works across PDF, DOCX, HTML, and Markdown.

### Idempotent Chunk IDs

```python
# app/ingestion/pipeline.py — re-ingesting the same file overwrites instead of duplicating
key = "|".join([
    str(meta.get("source")),
    str(meta.get("page", "")),
    str(meta.get("start_index")),
    chunk.page_content,
])
chunk_id = hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]
```

---

## 5. Key Repository References

- Config & defaults: [`app/config.py`](../app/config.py) · [`.env.example`](../.env.example)
- Providers: [`app/providers/llm.py`](../app/providers/llm.py) · [`app/providers/embeddings.py`](../app/providers/embeddings.py) · [`app/providers/vectorstore.py`](../app/providers/vectorstore.py)
- Ingestion: [`app/ingestion/loaders.py`](../app/ingestion/loaders.py) · [`app/ingestion/metadata.py`](../app/ingestion/metadata.py) · [`app/ingestion/pipeline.py`](../app/ingestion/pipeline.py)
- Graph wiring: [`app/graph/builder.py`](../app/graph/builder.py) · [`app/graph/nodes.py`](../app/graph/nodes.py)
- Entry points: [`app/cli.py`](../app/cli.py) · [`app/api/main.py`](../app/api/main.py) · [`ui/streamlit_app.py`](../ui/streamlit_app.py)

**Next →** [02 · Chunking, Embeddings, Vector DBs & Retrieval](02-chunking-embeddings-and-retrieval.md)
