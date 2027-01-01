# 09 · Capacity Estimation & Case Studies

Back-of-the-envelope numbers prevent surprise bills and OOM crashes. Below are reusable formulas + a worked DocuMind estimate + **4 system-design case studies**.

---

## 1. Capacity Estimation (Worked Example: Enterprise DocuMind)

**Assumptions:** `10,000` DAU · `10` queries/user/day · `50,000` docs (avg 10 pages → ~20 chunks/doc).

### Traffic (QPS)
```text
Daily queries  = 10,000 × 10 = 100,000 / day
Average QPS    = 100,000 / 86,400 ≈ 1.2 QPS
Peak QPS (5×)  = ~6 QPS (design for 10 QPS headroom)
```

### Vector Storage
```text
Total chunks   = 50,000 × 20 = 1,000,000 vectors
Embedding dim  = 768–3,072 floats (float32 = 4 bytes)
Raw vectors    = 1M × 1,536 × 4 B ≈ 6.1 GB
With HNSW + payload (~2×) ≈ 12–15 GB RAM
```
*(Scalar quantization `int8` shrinks vector RAM ~4× with minimal recall loss.)*

### Token & Cost Budget (before caching)
```text
Avg query tokens ≈ 2,500 input (prompt + 4 chunks + history) + 250 output
Daily input      = 100,000 × 2,500 = 250M tokens
Daily output     = 100,000 × 250   = 25M tokens
With 35% exact/semantic cache hit rate → ~35% immediate cost drop
```
*(Check live rates in [`app/usage/prices.py`](../app/usage/prices.py) — override via `MODEL_PRICES`.)*

---

## 2. Four AI System-Design Case Studies

### Case Study 1: Enterprise RAG Copilot (DocuMind)
```mermaid
flowchart LR
    U[Employees] --> Auth[SSO/JWT + RBAC] --> Cache[Semantic Cache]
    Cache --> Hyb[Hybrid BM25+Vector<br/>scoped by tenant/group]
    Hyb --> Rk[Rerank + Cite] --> G[Gemini + Output Guard]
```
- **Hardest problem:** Document-level permissions + zero hallucinated policies.
- **Design choice:** Mandatory scope filter inside vector store + fail-closed `PermissionError` + grounded citation verification.

### Case Study 2: Code Search & Repository Q&A
```mermaid
flowchart LR
    Repo[Git Repos] --> AST[AST-aware Chunker<br/>functions & classes]
    AST --> Dual[BM25 identifiers +<br/>Code Embeddings]
    Dual --> Sym[Symbol Graph Lookup<br/>callers / defs] --> LLM[Answer + file:line]
```
- **Hardest problem:** Exact identifier matching + cross-file dependencies.
- **Design choice:** AST chunking (never split mid-function), heavy BM25 weight, strict `commit_sha` incremental indexing.

### Case Study 3: Real-Time Customer Support Bot
```mermaid
flowchart LR
    Msg[Live Chat] --> FastR{Intent Router}
    FastR -->|FAQ| Cache[Cache / Cheap Model]
    FastR -->|Order issue| Tool[Order API / SQL]
    FastR -->|Frustrated / low conf| Human[Escalate to Human Agent<br/>with summary]
```
- **Hardest problem:** Sub-2s p95 latency, PII leakage, safe escalation.
- **Design choice:** SSE streaming, aggressive exact/semantic caching, output PII redaction, confidence-based human handoff.

### Case Study 4: Multimodal Research Assistant
```mermaid
flowchart LR
    Files[PDFs · Slides · Charts] --> Parse[Layout Parser<br/>text + tables + figures]
    Parse --> VDB[(Multimodal Index)]
    Q[Research Query] --> Decomp[Decompose sub-queries] --> VDB
    Decomp --> Web[Live Web Search] --> Synth[Long-context Synthesis<br/>+ visual citations]
```
- **Hardest problem:** Tables, charts, and multi-source contradictions.
- **Design choice:** Keep tables whole as Markdown, index vision captions with source thumbnails, decompose multi-hop queries, cite every claim with source + page/figure.

**Next →** [10 · Advanced Concepts: MCP, Multi-Agent & Fine-Tuning](10-advanced-concepts.md)
