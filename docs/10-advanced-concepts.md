# 10 · Advanced Concepts: MCP, Multi-Agent & Fine-Tuning

Beyond single-agent RAG, modern AI systems combine **standardized tool protocols (MCP)**, **multi-agent orchestration**, **GraphRAG**, and **targeted fine-tuning**.

---

## 1. Model Context Protocol (MCP)

Standardizes how LLMs discover and call external tools/data sources (USB-C for AI tools):

```mermaid
flowchart LR
    Host[AI App / DocuMind] --> C[MCP Client]
    C -->|stdio / Streamable HTTP| S1[MCP Server: Docs / VectorDB]
    C -->|stdio / Streamable HTTP| S2[MCP Server: Postgres / CRM]
    C -->|stdio / Streamable HTTP| S3[MCP Server: GitHub / Slack]
```

- **Why use MCP:** Build one server per data source; reuse it across DocuMind, IDE agents, and internal bots without rewriting tool schemas.
- **Security rule:** Always enforce tenant/RBAC scopes **inside the MCP server**, never trusting the model to filter.

---

## 2. Multi-Agent Orchestration Patterns

```mermaid
flowchart TB
    subgraph Sup["Supervisor Pattern"]
        S[Supervisor] --> A1[Doc Researcher]
        S --> A2[SQL Analyst]
        S --> A3[Policy Reviewer]
    end
    subgraph Seq["Pipeline / Handoff Pattern"]
        P1[Planner] --> P2[Executor] --> P3[Verifier / Critic]
    end
```

| Pattern | When to Use | Risk |
|---|---|---|
| **Single workflow** *(DocuMind default)* | Predictable, bounded tasks | Lowest latency & cost |
| **Supervisor** | Specialist agents with distinct tools/prompts | Coordinator bottleneck, higher token cost |
| **Planner → Executor → Critic** | Complex research, code generation, high-stakes outputs | Error amplification if critic is weak |

> **Rule of thumb:** Start with a **deterministic LangGraph workflow** ([`app/graph/builder.py`](../app/graph/builder.py)). Upgrade to a ReAct agent or multi-agent supervisor only when evals show the workflow cannot solve the task.

---

## 3. Prompting vs RAG vs Fine-Tuning

```mermaid
flowchart LR
    Need{What is missing?} -->|Behavior / format| P[Prompt Engineering<br/>Fastest · Free]
    Need -->|New / private facts| R[RAG<br/>Always fresh · Citable]
    Need -->|Domain style / small model speed| FT[Fine-Tuning / LoRA<br/>Static · Expensive]
    Need -->|Facts + strict style| Both[Fine-Tune + RAG]
```

| Dimension | Prompting | RAG *(DocuMind)* | Fine-Tuning |
|---|---|---|---|
| Update knowledge | Instant | Re-index file ([`app/ingestion/index.py`](../app/ingestion/index.py)) | Retrain model |
| Hallucination control | Moderate | **High (grounded + cited)** | Low for new facts |
| Per-user access control | Easy | **Easy (vector filters)** | Very hard |
| Best use | Rules, tone, JSON | Company docs, live data | Latency reduction, specialized syntax, classifier distillation |

---

## 4. GraphRAG (Multi-Hop Questions)

Demo in this repo: [`scripts/graphrag_demo.py`](../scripts/graphrag_demo.py)

```mermaid
flowchart LR
    Text[Documents] --> Ext[Extract Entities & Relations]
    Ext --> KG[(Knowledge Graph)]
    Q[Multi-hop Question<br/>'Which team owns policies<br/>affecting Berlin office?'] --> Trav[Graph Traversal +<br/>Community Summaries]
    Trav --> Ans[Synthesized Answer]
```

- **Vector RAG** excels at *"What is X?"* (local similarity).
- **GraphRAG** excels at *"How do X, Y, and Z connect across 10 documents?"* (global/multi-hop).
- **Hybrid:** Run vector search first; add graph traversal only for multi-hop/theme queries.

---

## 5. Additional Production Topics

- **Speculative / semantic routing:** Classify query complexity with a cheap fast model or embedding router before invoking `gemini-2.5-pro`.
- **Context caching:** Keep immutable system instructions + static rules at the **front** of every prompt so provider prefix caching kicks in automatically.
- **Data flywheels:** Continuously turn 👎 feedback ([`evals/feedback.py`](../evals/feedback.py)) into golden evaluation examples, re-run CI gates, and ship measured improvements.

← **Back to** [README.md](../README.md) · **Start at** [01 · Architecture & Ingestion Pipeline](01-architecture-and-ingestion.md)
