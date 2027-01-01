# 02 · Chunking, Embeddings, Vector DBs & Retrieval

Pure vector search misses exact IDs, acronyms, and rare terms. DocuMind uses **structure-aware chunking + metadata filtering + two-stage hybrid retrieval + reranking**.

---

## 1. Chunking Strategies

Source: [`app/ingestion/chunker.py`](../app/ingestion/chunker.py) · [`app/ingestion/contextual.py`](../app/ingestion/contextual.py)

```mermaid
flowchart LR
    Doc[Raw Document] --> S{CHUNK_STRATEGY}
    S -->|fixed| F[Every N chars<br/>Simple, cuts tables/sentences]
    S -->|recursive| R[Paragraphs → Lines → Words<br/>Readable, ignores headings]
    S -->|markdown| M[Split on # / ## / ###<br/>Then recursive if too long]
    M --> Meta[Attach section path:<br/>'Leave Policy > Paid Leave']
```

| Strategy | Best For | Trade-off |
|---|---|---|
| `fixed` | Benchmarks / baselines | Breaks words, sentences, and tables |
| `recursive` | Unstructured prose | Loses heading context |
| `markdown` *(default)* | Policies, docs, DOCX, HTML | Keeps sections & tables together with `section` metadata |

**Chunk size heuristic:** `CHUNK_SIZE=800` chars, `CHUNK_OVERLAP=150` chars (~18%). Tune with [`scripts/compare_chunking.py`](../scripts/compare_chunking.py).

**Contextual chunks (`CONTEXTUAL_CHUNKS`):**
- `off`: raw chunk text
- `headers`: prepends `title` + `section` (**free**)
- `llm`: Gemini writes a 1-line summary prefix per chunk (1 LLM call per chunk)

---

## 2. Vector Databases: Chroma vs Qdrant

Source: [`app/providers/vectorstore.py`](../app/providers/vectorstore.py) · [`app/retrieval/filters.py`](../app/retrieval/filters.py)

Switch with `VECTOR_STORE=chroma` or `VECTOR_STORE=qdrant` in [`.env.example`](../.env.example).

| Feature | Chroma *(default local)* | Qdrant *(production / workers)* |
|---|---|---|
| Storage | Local folder (`storage/chroma`) | Server (`docker compose up -d qdrant`) or disk |
| Multi-process safe | No (single writer) | **Yes** (required for multiple RQ workers) |
| Distance metric | Cosine (`hnsw:space: cosine`) | Cosine |
| Filtering | Metadata `where` dict | Indexed payload filters (fast at scale) |
| ANN demo | — | [`scripts/ann_demo.py`](../scripts/ann_demo.py) (IVF / HNSW recall vs latency) |

**Metadata stored per chunk** ([`app/ingestion/metadata.py`](../app/ingestion/metadata.py)):
`source`, `file_type`, `title`, `page`, `row`, `section`, `start_index`, `content_type` (`text`/`table`/`image`), `tenant_id`, `group`, `ingested_at`.

---

## 3. Two-Stage Hybrid Retrieval Pipeline

Source: [`app/retrieval/query_transform.py`](../app/retrieval/query_transform.py) · [`app/retrieval/hybrid.py`](../app/retrieval/hybrid.py) · [`app/retrieval/reranker.py`](../app/retrieval/reranker.py) · [`app/retrieval/parents.py`](../app/retrieval/parents.py)

```mermaid
flowchart LR
    Q[User Question] --> QT[Query Transform<br/>none · rewrite · multi_query<br/>hyde · decompose]
    QT --> V[Vector Search<br/>top fetch_k=20]
    QT --> B[BM25 Keyword Search<br/>top fetch_k=20]
    V --> RRF[Reciprocal Rank Fusion<br/>RRF]
    B --> RRF
    RRF --> RK[Reranker<br/>none · llm · cross-encoder]
    RK --> P{PARENT_CONTEXT?}
    P -->|true| PE[Expand to parent section]
    P -->|false| OUT[Top-k=4 Chunks]
    PE --> OUT
```

### Reciprocal Rank Fusion (RRF)

Combines dense vector rank and sparse BM25 rank without calibrating scores:

```text
score(doc) = Σ  1 / (k + rank_i(doc))      # k = 60 by convention
```

Why it works: a document ranked `#1` by BM25 (exact match like `ERR-4012`) and `#8` by vectors rises to the top cleanly.

### Query Transformations ([`app/retrieval/query_transform.py`](../app/retrieval/query_transform.py))

| Mode | How It Works | Extra Calls |
|---|---|---|
| `none` | Search raw question | 0 |
| `rewrite` *(default)* | Rewrites follow-up into standalone search query | 1 LLM |
| `multi_query` | Generates 3–4 paraphrases, fuses results | 1 LLM |
| `hyde` | Generates hypothetical answer, embeds that | 1 LLM + embed |
| `decompose` | Splits multi-part question into sub-queries | 1 LLM |

### Reranking ([`app/retrieval/reranker.py`](../app/retrieval/reranker.py))

| Mode | Mechanism | Cost / Latency |
|---|---|---|
| `none` | Keeps RRF order | Free / instant |
| `llm` *(default)* | Gemini rates each candidate `0–10` (enables `MIN_RELEVANCE` cutoff) | 1 LLM call |
| `cross-encoder` | Local `ms-marco-MiniLM-L-6-v2` (`uv sync --extra rerank`) | Free / CPU-GPU |

---

## 4. Measure Retrieval Before Tuning Prompts

```bash
uv run python scripts/compare_chunking.py     # fixed vs recursive vs markdown
uv run python scripts/compare_retrieval.py    # BM25 vs vector vs hybrid vs rerank
uv run python scripts/ann_demo.py             # HNSW recall vs speed trade-off
```

**Next →** [03 · Generation, Citations, Memory & API](03-generation-memory-and-api.md)
