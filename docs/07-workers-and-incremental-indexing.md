# 07 · Background Workers & Incremental Indexing

Uploading large PDFs inside an HTTP request blocks the API server and wastes embedding tokens on unchanged files. DocuMind decouples ingestion with **content-hash incremental indexing** and **Redis/RQ background workers**.

---

## 1. Async Upload & Worker Architecture

Source: [`app/workers/queue.py`](../app/workers/queue.py) · [`app/workers/jobs.py`](../app/workers/jobs.py) · [`app/workers/tasks.py`](../app/workers/tasks.py) · [`app/workers/__main__.py`](../app/workers/__main__.py)

```mermaid
sequenceDiagram
    participant U as User / UI
    participant API as FastAPI (/documents)
    participant R as Redis (Queue + JobStore)
    participant W as RQ Worker (python -m app.workers)
    participant V as Qdrant Vector Store

    U->>API: POST /documents (files)
    API->>R: Create job_id (status: queued) + enqueue file tasks
    API-->>U: 202 Accepted {job_id}
    W->>R: Pop ingest_file_job(file)
    W->>W: Compute file hash & diff chunks
    W->>V: Upsert changed chunks + delete removed chunks
    W->>R: Update file status (done / skipped / failed)
    U->>API: GET /jobs/{job_id}
    API->>R: Read durable status (survives restarts)
    API-->>U: Job progress
```

| Mode | Setting | When to Use |
|---|---|---|
| **Inline** *(default)* | `INGEST_QUEUE=inline` | Local dev, single process |
| **Redis / RQ** | `INGEST_QUEUE=redis` + `VECTOR_STORE=qdrant` | Production, horizontal worker scaling |

> **Important:** Use `VECTOR_STORE=qdrant` with multiple workers — local Chroma files are **not** safe for concurrent multi-process writes.

---

## 2. Incremental Indexing Flow

Source: [`app/ingestion/index.py`](../app/ingestion/index.py)

```mermaid
flowchart LR
    File[File on disk] --> FH{SHA-256 file hash<br/>matches index?}
    FH -->|same & same chunk config| Skip[Skip file<br/>0 embedding calls]
    FH -->|new or changed| Chunk[Load & chunk]
    Chunk --> Diff[Compare new chunk IDs<br/>vs indexed chunk IDs]
    Diff --> Add[Embed & upsert<br/>ONLY new/changed chunks]
    Diff --> Del[Delete stale/removed<br/>chunk IDs]
    Add --> Save[Update DocumentIndex]
    Del --> Save
```

**Operations supported:**
- **Skip unchanged files:** re-running `ingest` costs zero API calls.
- **Delete one document:** removes both its vectors and index entry.
- **Re-index on chunking change:** detects config drift (`chunk_strategy`, `chunk_size`, `embedding_model`) and rebuilds cleanly.

---

## 3. Transient vs Permanent Failure State Machine

Source: [`app/workers/tasks.py`](../app/workers/tasks.py)

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running: worker picks task
    running --> done: indexed / unchanged
    running --> retry_check: exception raised
    retry_check --> failed: permanent error<br/>(broken PDF, bad format)
    retry_check --> queued: transient error & attempts left<br/>(Gemini 429/5xx, network, Qdrant down)<br/>backoff: 10s → 60s
    retry_check --> failed: transient error & last_attempt
    done --> [*]
    failed --> [*]
```

```python
# app/workers/tasks.py — errors worth retrying because indexing is idempotent
TRANSIENT = (
    genai_errors.ServerError,       # Gemini 5xx
    httpx.TransportError,           # network / timeout
    ConnectionError, TimeoutError,
    ResponseHandlingException,      # Qdrant restarting
)
# Also treats genai_errors.APIError with HTTP 429 as transient.
```

Run locally with Redis + Qdrant:
```bash
docker compose up -d redis qdrant
INGEST_QUEUE=redis VECTOR_STORE=qdrant uv run python -m app.cli serve
INGEST_QUEUE=redis VECTOR_STORE=qdrant uv run python -m app.workers
```

**Next →** [08 · Reliability, Docker, Kubernetes & Cloud Deployment](08-reliability-and-deployment.md)
