# 05 · Evaluation, Testing & Guardrails

AI systems are **non-deterministic** and **untrusted inputs can hijack prompts**. DocuMind treats evals, layered tests, and guardrails as CI-enforced engineering gates.

---

## 1. Evaluation Pipeline & CI Quality Gate

Source: [`evals/run.py`](../evals/run.py) · [`evals/metrics.py`](../evals/metrics.py) · [`evals/judge.py`](../evals/judge.py) · [`evals/baseline.json`](../evals/baseline.json) · [`.github/workflows/evals.yml`](../.github/workflows/evals.yml)

```mermaid
flowchart LR
    DS[Golden Dataset<br/>36 checked Q&As<br/>+ unanswerable ones] --> Free[Free Retrieval Eval<br/>evals.run --free]
    DS --> Full[Full RAG Eval<br/>evals.run]
    Free --> M1[Hit Rate · Recall@k · MRR]
    Full --> J[LLM-as-Judge<br/>evals/judge.py]
    J --> M2[Faithfulness · Relevance<br/>Correctness]
    M1 --> Gate{Compare vs<br/>evals/baseline.json}
    M2 --> Gate
    Gate -->|drop| Fail[CI Fails PR]
    Gate -->|pass| Ok[Merge Allowed]
```

| Command | API Key? | What It Checks |
|---|---|---|
| `uv run python -m evals.run --free --gate` | No | BM25 retrieval metrics vs baseline |
| `uv run python -m evals.run --gate` | Yes (`GOOGLE_API_KEY`) | End-to-end answers + LLM judge |
| `uv run python -m evals.attacks --gate` | No | Prompt-injection detection & false alarms |
| `uv run python -m evals.ragas_eval` | Yes | RAGAS cross-check metrics |
| `uv run python -m evals.synthetic` | Yes | Draft candidate Q&As for human review |

---

## 2. Three-Layer Testing Strategy

Source: [`tests/`](../tests/) · [`tests/fakes.py`](../tests/fakes.py) · [`tests/test_contracts.py`](../tests/test_contracts.py) · [`.github/workflows/ci.yml`](../.github/workflows/ci.yml)

```mermaid
flowchart TB
    L3[Layer 3 · Live<br/>tests/live/ · pytest --live<br/>Real Gemini API · k-of-n checks]
    L2[Layer 2 · Integration<br/>tests/integration/ · pytest --integration<br/>Real Qdrant · Redis · Postgres in Docker]
    L1[Layer 1 · Unit — 537 tests<br/>Network blocked · Fake ScriptedLLM & KeywordEmbeddings<br/>Property-based · Prompt snapshots · Coverage ≥ 85%]
    L1 --> L2 --> L3
```

| Technique | File | Guarantees |
|---|---|---|
| **Socket guard** | [`tests/conftest.py`](../tests/conftest.py) | Fails immediately if a unit test hits the internet |
| **Fakes** | [`tests/fakes.py`](../tests/fakes.py) | `ScriptedLLM` + `KeywordEmbeddings` run deterministically in ms |
| **Contract tests** | [`tests/test_contracts.py`](../tests/test_contracts.py) | Same assertions run against fakes **and** live Gemini |
| **Snapshots** | [`tests/snapshots/`](../tests/snapshots/) | Catches accidental prompt regressions via `git diff` |
| **Property tests** | [`tests/test_properties.py`](../tests/test_properties.py) | Hypothesis tests invariants across random inputs |
| **k-of-n checks** | [`tests/live/test_answers.py`](../tests/live/test_answers.py) | Handles LLM variance (e.g., 2 of 3 runs must pass) |

---

## 3. Defence-in-Depth Guardrails

Source: [`app/guardrails/input_guard.py`](../app/guardrails/input_guard.py) · [`app/guardrails/documents.py`](../app/guardrails/documents.py) · [`app/guardrails/output_guard.py`](../app/guardrails/output_guard.py) · [`app/guardrails/nemo_guard.py`](../app/guardrails/nemo_guard.py)

Every input — user message, retrieved document, and web page — is treated as potentially hostile:

```mermaid
flowchart LR
    U[User Query] --> IG[Input Guard<br/>1. Regex rules free<br/>2. Optional LLM / NeMo]
    IG -->|attack| Blk[Refuse before router]
    IG -->|clean| Flow[Graph / Retrieval]
    Docs[Chunks & Web Pages] --> DS[Document Screening<br/>Fence & flag hidden instructions]
    DS --> Flow
    Flow --> OG[Output Guard<br/>1. Redact sk-/AIza/dm_/cards/SSN/IBAN<br/>2. Strip images & unknown URLs<br/>3. Grounding/number check<br/>4. Optional NeMo self-check]
    OG --> Ans[Safe Answer]
```

**Secret patterns redacted** ([`app/guardrails/output_guard.py`](../app/guardrails/output_guard.py)):
- `sk-...` (OpenAI keys), `AIza...` (Google API keys), `dm_...` (DocuMind keys)
- `AKIA...` (AWS keys), `gh*_...` (GitHub tokens), JWTs, private key blocks, passwords, cards, SSNs, IBANs.

**Optional NeMo Guardrails ([`app/guardrails/nemo_guard.py`](../app/guardrails/nemo_guard.py)):**
Runs async NeMo rails on a dedicated background event loop so sync FastAPI/CLI threads never deadlock. Evaluate with `evals/nemo_eval.py`.

**Next →** [06 · Performance, Caching, Cost & Observability](06-performance-cost-and-observability.md)
