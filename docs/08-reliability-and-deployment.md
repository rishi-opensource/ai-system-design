# 08 · Reliability, Docker, Kubernetes & Cloud Deployment

> **Status:** Reference architecture extending the current `17-ingestion-workers` codebase (planned for Section 18+ in [`syllabus.md`](../syllabus.md)).

---

## 1. Reliability & Resilience Patterns

```mermaid
flowchart LR
    Req[Request] --> RL[Per-User Rate Limit<br/>Token Bucket in Redis]
    RL --> TO[Timeout<br/>e.g. 20s LLM / 5s VDB]
    TO --> CB{Circuit Breaker<br/>open if >50% fail}
    CB -->|closed| Primary[Primary Model<br/>gemini-2.5-flash]
    Primary -->|retry w/ backoff + jitter| Primary
    Primary -->|still failing| FB[Fallback Model<br/>gemini-2.5-flash-lite / cached]
    CB -->|open| Deg[Graceful Degradation<br/>BM25 / cached answer / clear 503]
```

| Failure Mode | Mitigation | User Experience |
|---|---|---|
| Gemini `429` burst | Exponential backoff + jitter + token bucket | Slight delay, succeeds |
| Gemini regional outage | Circuit breaker + fallback provider | Degraded model or cached answer |
| Vector DB slow/down | Short timeout + circuit breaker | Clear `503` (never hangs workers) |
| Bad `/health` check | Keep `/health` decoupled from LLM ([`app/api/routes/health.py`](../app/api/routes/health.py)) | Container stays up during LLM outage |
| Duplicate upload retry | Idempotent SHA-256 chunk IDs ([`app/ingestion/pipeline.py`](../app/ingestion/pipeline.py)) | Safe retries, zero duplicate chunks |

---

## 2. Production Docker & Container Strategy

Local infra services are already defined in [`docker-compose.yml`](../docker-compose.yml): `qdrant`, `redis`, `postgres`, `prometheus`, `grafana`, `jaeger`.

**Recommended multi-stage `Dockerfile` layout for API / Worker:**
```dockerfile
FROM python:3.13-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --extra workers --extra postgres --extra redis

FROM python:3.13-slim
COPY --from=builder /app/.venv /app/.venv
COPY app/ prompts/ ui/ ./
ENV PATH="/app/.venv/bin:$PATH"
CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

- Same image runs **API** (`uvicorn app.api.main:app`), **Worker** (`python -m app.workers`), and **UI** (`streamlit run ui/streamlit_app.py`).
- Secrets (`GOOGLE_API_KEY`, `JWT_SECRET`, `POSTGRES_URL`) injected at runtime from Secret Manager — never baked into images.

---

## 3. Kubernetes & Cloud Reference Architecture

```mermaid
flowchart TB
    Users([Users]) --> CDN[Cloud Armor / WAF + HTTPS LB]
    CDN --> Ing[Ingress / Gateway]

    subgraph K8s["Kubernetes / GKE (or Cloud Run)"]
        Ing --> UI[Streamlit Deployment<br/>2+ replicas]
        Ing --> API[FastAPI Deployment<br/>HPA: 2–20 pods on CPU/latency]
        Wk[RQ Worker Deployment<br/>KEDA scales on Redis queue depth]
    end

    API --> R[(Managed Redis<br/>Memorystore)]
    API --> PG[(Managed Postgres<br/>Cloud SQL)]
    API --> Q[(Qdrant Cluster<br/>3-node StatefulSet / Cloud)]
    Wk --> R
    Wk --> Q
    API --> GCS[(Object Storage<br/>GCS / S3 raw files)]
    Wk --> GCS
    API --> LLM([Gemini API / Vertex AI])
    K8s --> Obs[Cloud Logging · Monitoring · Trace]
```

| Workload | Scaling Signal | Min/Max Replicas |
|---|---|---|
| FastAPI API | Requests/sec, p95 latency, CPU | 2 → 20 (HPA) |
| RQ Workers | Redis queue length | 1 → 10 (KEDA / queue-based) |
| Qdrant | Vector count & memory (`~1.5× RAM` of vectors) | 3-node replicated cluster |
| Postgres / Redis | Managed HA primary + replica | Managed SLA |

**Next →** [09 · Capacity Estimation & System Design Case Studies](09-capacity-and-case-studies.md)
