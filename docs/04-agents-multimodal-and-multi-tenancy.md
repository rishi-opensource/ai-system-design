# 04 · Agents, Multimodal RAG & Multi-Tenant Security

DocuMind supports **two orchestration modes** (deterministic corrective workflow vs ReAct agent), **multimodal retrieval** (text + tables + images + SQL), and **strict tenant/group isolation**.

---

## 1. Workflow vs ReAct Agent

Source: [`app/graph/builder.py`](../app/graph/builder.py) · [`app/graph/agent.py`](../app/graph/agent.py) · [`app/tools/`](../app/tools/)

### Mode A: Corrective RAG Workflow (`ORCHESTRATION=workflow`)

Predictable, low-latency, bounded retries:

```mermaid
flowchart LR
    R{route} -->|documents| Ret[retrieve → rerank]
    Ret --> Gr{grade relevance}
    Gr -->|pass| Gen[generate]
    Gr -->|weak & retries left| Ry[rewrite query] --> Ret
    Gr -->|still weak| Web[web_search] --> Gen
    R -->|database| SQL[read-only SQL<br/>app/tools/database.py] --> Gen
    R -->|web| Web
    R -->|chat| Chat[direct reply]
```

### Mode B: ReAct Agent (`ORCHESTRATION=agent`)

Dynamic multi-step tool loop capped by `AGENT_MAX_STEPS`:

```mermaid
flowchart LR
    S((START)) --> A[Gemini Agent]
    A -->|tool_call| T[Tools<br/>search_docs · query_sql · web_search]
    T -->|observation| A
    A -->|done or max_steps| Gen[generate cited answer]
```

| Choose | When |
|---|---|
| **Workflow** | Known query types, strict latency/cost caps, high reliability |
| **Agent** | Open-ended questions needing multiple tools in sequence (e.g., DB lookup + policy check) |

**Safety on SQL tool ([`app/tools/database.py`](../app/tools/database.py)):**
- Opened **read-only**; rejects `INSERT`, `UPDATE`, `DELETE`, `DROP`, `PRAGMA`, multi-statement queries.
- Row limit enforced so a broad query cannot flood the prompt.

---

## 2. Multimodal & Multi-Source RAG

Source: [`app/ingestion/loaders.py`](../app/ingestion/loaders.py) · [`scripts/graphrag_demo.py`](../scripts/graphrag_demo.py)

```mermaid
flowchart TB
    PDF[PDF Document] --> Text[Text Chunks<br/>content_type=text]
    PDF --> Tbl[Layout Tables<br/>pdfplumber → Markdown<br/>content_type=table]
    PDF --> Img[Embedded Images / Charts<br/>Gemini Vision description<br/>content_type=image]
    CSV[Structured CSVs] --> SQL[(SQLite / Company DB<br/>for text-to-SQL)]

    Text --> VDB[(Vector Store)]
    Tbl --> VDB
    Img --> VDB
    Img -. saved file .-> UI[UI displays image]
```

| Data Type | Best Storage | Why |
|---|---|---|
| Prose, policies, FAQs | Vector DB (`content_type=text`) | Semantic similarity |
| Small/medium policy tables | Whole Markdown table (`content_type=table`) | Never split headers from rows |
| Charts, diagrams, screenshots | Vision caption in Vector DB + original PNG | Searchable by meaning, viewable by user |
| Large numeric/transactional tables | SQL database (`app/tools/database.py`) | Exact `SUM`/`COUNT`/`GROUP BY` (RAG fails on math) |
| Multi-hop entity relationships | Knowledge Graph (`scripts/graphrag_demo.py`) | Concept demo for GraphRAG |

---

## 3. Multi-Tenant Auth & Access Control

Source: [`app/auth/users.py`](../app/auth/users.py) · [`app/auth/tokens.py`](../app/auth/tokens.py) · [`app/auth/access.py`](../app/auth/access.py) · [`app/retrieval/filters.py`](../app/retrieval/filters.py)

```mermaid
sequenceDiagram
    participant U as User
    participant A as FastAPI Auth
    participant R as Retriever / VectorStore
    participant M as Memory & Jobs

    U->>A: Bearer JWT or dm_... API key
    A->>A: Verify signature / hash → Principal(user_id, tenant_id, groups, role)
    A->>R: search(query, scope=Principal.scope())
    Note over R: Mandatory filter:<br/>tenant_id == X AND group IN [everyone, ...user.groups]<br/>Missing scope raises PermissionError!
    R-->>A: Only authorized chunks
    A->>M: Read/write sessions & jobs scoped by (tenant_id, user_id)
```

**Fail-closed design:**
- Every chunk carries `tenant_id` and `group` (`everyone`, `hr`, etc.).
- Vector search **requires** an explicit scope filter — omitting it raises `PermissionError` (mapped to HTTP `500` as a server bug, never leaking data).
- Roles: `admin` (manage users, tenant docs, re-index) vs `member` (query permitted docs, own sessions).

**Next →** [05 · Evaluation, Testing & Guardrails](05-evaluation-testing-and-guardrails.md)
