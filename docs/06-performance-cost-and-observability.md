# 06 · Performance, Caching, Cost & Observability

Measure first, optimize second. DocuMind tracks **latency, tokens, and USD cost per step**, caches answers safely, routes easy vs hard questions to different models, and exports structured logs, metrics, and traces.

---

## 1. Answer Caching (Exact & Semantic)

Source: [`app/cache/answers.py`](../app/cache/answers.py) · [`app/graph/cache.py`](../app/graph/cache.py) · [`app/graph/builder.py`](../app/graph/builder.py)

```mermaid
flowchart LR
    Q[Question] --> NS[Build Cache Namespace<br/>hash of ANSWER_SETTINGS + tenant]
    NS --> Mode{CACHE mode}
    Mode -->|exact| Ex[SHA-256 normalized question]
    Mode -->|semantic| Sem[Embed question → cosine ≥ 0.92]
    Ex --> Hit{Hit & TTL valid?}
    Sem --> Hit
    Hit -->|yes| Ret[Return cached answer<br/>0 LLM calls ⚡]
    Hit -->|no| Run[Run full LangGraph → store]
```

**Why cache invalidation matters:**
- `cache_namespace()` hashes all 21 settings in `ANSWER_SETTINGS` (model, embeddings, `top_k`, prompt version, tenant, guard settings) so stale answers never leak across configs or tenants.
- Any `ingest` bumps the generation/invalidates outdated entries.
- Tune semantic threshold with [`evals/cache_eval.py`](../evals/cache_eval.py) to avoid false hits on near-misses (e.g., *"US leave"* vs *"UK leave"*).

---

## 2. Cost Optimization & Model Routing

Source: [`app/generation/routing.py`](../app/generation/routing.py) · [`app/usage/prices.py`](../app/usage/prices.py) · [`app/usage/tracker.py`](../app/usage/tracker.py) · [`app/usage/ledger.py`](../app/usage/ledger.py)

```mermaid
flowchart LR
    Q[Question] --> R{MODEL_ROUTING=rules}
    R -->|simple lookup| Fast[Cheap Model<br/>gemini-2.5-flash]
    R -->|multi-hop / complex| Strong[Strong Model<br/>gemini-2.5-pro]
    Fast --> T[UsageTracker<br/>tokens + latency + USD]
    Strong --> T
    T --> L[(UsageLedger<br/>storage/usage.db)]
    L --> B{Daily budget exceeded?}
    B -->|yes| E429[HTTP 429]
```

**Levers implemented in [`app/config.py`](../app/config.py):**
- `CONTEXT_TOKEN_BUDGET`: caps passage tokens sent to generation.
- `MAX_ANSWER_TOKENS`: maps to `max_output_tokens` in [`app/providers/llm.py`](../app/providers/llm.py).
- `MAX_CONCURRENCY`: bounds parallel ingestion/batch calls.
- `USER_DAILY_BUDGET_USD`: per-user hard spend cap (UTC day).
- `MODEL_PRICES`: JSON override for custom/updated model pricing.

Benchmark changes with [`evals/perf.py`](../evals/perf.py).

---

## 3. Observability: Logs, Metrics, Traces & Feedback

Source: [`app/observability/`](../app/observability/) · [`observability/`](../observability/) · [`docker-compose.yml`](../docker-compose.yml)

```mermaid
flowchart TB
    API[FastAPI + LangGraph] --> L[JSON Logs<br/>logs.py · request_id, user, trace_id]
    API --> M[Prometheus Metrics<br/>GET /metrics · metrics.py]
    API --> T[OpenTelemetry / LangSmith<br/>tracing.py · OTLP]
    UI[UI 👍 / 👎] --> FB[Feedback Store<br/>feedback.py]

    M --> Prom[(Prometheus :9090)] --> Graf[Grafana Dashboard :3000<br/>observability/grafana/]
    T --> Jae[Jaeger :16686<br/>or Cloud Trace]
    FB --> Eval[evals/feedback.py<br/>👎 → regression test cases]
```

| Pillar | Key Signals | Config |
|---|---|---|
| **Logs** | `request_id`, `route`, `latency_ms`, `tokens`, `cost_usd` (content length only by default for PII safety) | `LOG_FORMAT=json` |
| **Metrics** | `documind_answers_total`, `documind_llm_tokens_total`, `documind_llm_cost_usd_total`, `documind_errors_total` | `METRICS=true` |
| **Traces** | Span per node (`route`, `transform`, `retrieve`, `rerank`, `generate`) with `gen_ai.system="google_genai"` | `TRACING=otel` |
| **Feedback** | 👍/👎 tied to `trace_id`, exported as golden eval cases via [`evals/feedback.py`](../evals/feedback.py) | `POST /feedback` |

Start the local monitoring stack:
```bash
docker compose up -d prometheus grafana jaeger
TRACING=otel LOG_FORMAT=json uv run python -m app.cli serve
```

**Next →** [07 · Background Workers & Incremental Indexing](07-workers-and-incremental-indexing.md)
