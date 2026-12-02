# Enterprise AI Knowledge Hub

**Enterprise Agentic AI Knowledge Assistant using Hybrid RAG and LangGraph Multi-Agent LLMs**

An end-to-end commercial-grade knowledge assistant enabling organizations to upload multi-format documents (`PDF`, `DOCX`, `TXT`, `CSV`, `XLSX`), index them into persistent ChromaDB vectors + BM25 lexical indices, and query them through an 8-agent LangGraph orchestration pipeline powered by local Ollama (`llama3.2:3b`).

---

## Problem Statement

Enterprise teams store critical operational knowledge (orders, invoices, shipping manifests, stock reports, and policies) across heterogeneous files. Standard LLM chatbots suffer from hallucinations, slow repeated disk reads, lack of verifiable citations, and inability to reject unsupported claims.

## Objectives

1. **Context-Grounded Answers**: Retrieve verifiable evidence from company documents before generating answers.
2. **Explainable Multi-Agent Execution**: Separate planning, hybrid retrieval, reranking, synthesis, validation, fact-checking, and composition with live execution telemetry.
3. **Low-Latency Local AI**: Optimize cold/warm execution via singleton embedding models, cached O(1) order lookups, BM25 + ChromaDB hybrid fusion, and streaming SSE responses.
4. **Enterprise SaaS Experience**: Provide a modern React + TypeScript interface backed by FastAPI and SQLAlchemy (PostgreSQL / SQLite fallback).

---

## Key Features

- **Multi-Format Document Ingestion**: Supports `PDF`, `DOCX`, `TXT`, `CSV`, and `XLSX` with SHA-256 duplicate detection, filename sanitization, size validation, and safe per-document deletion/re-indexing.
- **Hybrid RAG Pipeline**: Combines O(1) exact order/invoice lookup, persistent ChromaDB semantic search (`all-MiniLM-L6-v2`), and `BM25Okapi` keyword search with deterministic multi-signal reranking.
- **8-Agent LangGraph Workflow**: Query Planner, Retrieval, Reranking, Answer, Validation, Fact Checker, Response Composer, and Knowledge Orchestrator.
- **Real-Time Streaming Chat**: Server-Sent Events (SSE) token streaming, conversation persistence, copy/regenerate, expandable citations with relevance scores, and follow-up suggestions.
- **Live Telemetry & Analytics**: Real metrics computed from SQLAlchemy & ChromaDB—no fabricated data.
- **Security**: Upload validation, prompt-injection detection, untrusted-context boundary separation, and per-IP rate limiting.

---

## Technology Stack

- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS, Framer Motion, Lucide React, Recharts, React Router, Axios, TanStack Query, React Markdown, Vitest, React Testing Library
- **Backend**: Python 3.12, FastAPI, Pydantic v2, Uvicorn, SQLAlchemy 2.0 (PostgreSQL + SQLite fallback)
- **AI & RAG**: Sentence Transformers (`all-MiniLM-L6-v2`), ChromaDB, Rank-BM25, LangGraph, Ollama (`llama3.2:3b`)
- **Testing & CI**: Pytest, FastAPI TestClient, Vitest, GitHub Actions

---

## System Architecture

```mermaid
flowchart LR
    U[User Browser] --> FE[React + TypeScript SaaS UI]
    FE -->|REST & SSE /api/*| API[FastAPI Backend]
    API --> ORCH[LangGraph Knowledge Orchestrator]
    ORCH --> VDB[(ChromaDB Vector Store)]
    ORCH --> BM25[(BM25 Lexical Index)]
    ORCH --> OLLAMA[Ollama Local LLM llama3.2:3b]
    API --> DB[(PostgreSQL / SQLite Metadata & Logs)]
    API --> DOCS[(Uploaded Files Storage)]
```

---

## Use Case Diagram

```mermaid
flowchart TB
    User((Enterprise User))
    Admin((Knowledge Admin))

    User --> UC1([Ask Natural Language Questions])
    User --> UC2([Inspect Source Citations & Scores])
    User --> UC3([Search Knowledge Base Hybrid/Semantic/BM25])
    User --> UC4([View Multi-Agent Execution Trace])

    Admin --> UC5([Upload PDF/DOCX/TXT/CSV/XLSX])
    Admin --> UC6([Re-index or Safely Delete Documents])
    Admin --> UC7([Monitor Analytics & Latency])
    Admin --> UC8([Configure RAG & LLM Settings])
```

---

## Agent Responsibilities & Workflow

```mermaid
flowchart TD
    Q[User Query] --> A1[1. Query Planner Agent<br/>Intent, Entities, Prompt-Injection Guard]
    A1 -->|Blocked| A7[7. Response Composer Agent]
    A1 -->|Allowed| A2[2. Retrieval Agent<br/>Exact Lookup + ChromaDB + BM25]
    A2 --> A3[3. Reranking Agent<br/>Multi-Signal Ranking & Context Compression]
    A3 --> A4[4. Answer Agent<br/>Ollama Llama 3.2:3B or Insufficient-Evidence Guard]
    A4 --> A5[5. Validation Agent<br/>Order ID & Numeric Price Grounding]
    A5 --> A6[6. Fact Checker Agent<br/>Cross-Chunk Contradiction & Date Checks]
    A6 --> A7
    A7 --> A8[8. Knowledge Orchestrator<br/>Persist Telemetry & Return Structured Output]
```

---

## Sequence Diagram (Streaming Chat)

```mermaid
sequenceDiagram
    participant U as React Chat UI
    participant F as FastAPI /api/chat/stream
    participant O as LangGraph Orchestrator
    participant R as Hybrid Retriever (Chroma + BM25)
    participant L as Ollama (llama3.2:3b)
    participant D as SQLAlchemy DB

    U->>F: POST /api/chat/stream {question}
    F->>O: stream_orchestrated_query()
    O-->>U: SSE agent_step (Query Planner)
    O->>R: hybrid_search()
    R-->>O: Candidate & Reranked Chunks
    O-->>U: SSE agent_step (Retrieval & Reranking)
    O->>L: client.chat(stream=True)
    loop Token Stream
        L-->>O: Token chunk
        O-->>U: SSE token
    end
    O->>O: Validation + Fact Checker + Composer
    O->>D: Save Conversation, Messages & Step Logs
    O-->>U: SSE completed (citations, timings, trace)
```

---

## Class Diagram (Core Backend Modules)

```mermaid
classDiagram
    class Settings {
        +str ollama_model
        +int chunk_size
        +int chunk_overlap
        +int top_k
        +float hybrid_alpha
    }
    class ExtractedDocument {
        +str filename
        +str file_type
        +str text
        +str content_hash
        +int word_count
    }
    class RetrievedChunk {
        +str chunk_id
        +str text
        +float semantic_score
        +float bm25_score
        +float rerank_score
    }
    class OrchestratorState {
        +str execution_id
        +str question
        +str intent
        +list reranked_chunks
        +str final_answer
        +list steps
    }
    Settings --> RetrievedChunk
    ExtractedDocument --> RetrievedChunk
    OrchestratorState --> RetrievedChunk
```

---

## Entity Relationship Diagram (Database Design)

```mermaid
erDiagram
    DOCUMENTS {
        string id PK
        string filename
        string file_type
        string category
        string content_hash UK
        int chunk_count
        string status
    }
    CONVERSATIONS {
        string id PK
        string title
        datetime updated_at
    }
    CHAT_MESSAGES {
        int id PK
        string conversation_id FK
        string role
        text content
        string execution_id
        float total_ms
    }
    AGENT_EXECUTIONS {
        string id PK
        string conversation_id
        text question
        string intent
        float total_duration_ms
        boolean is_unknown_answer
    }
    AGENT_STEP_LOGS {
        int id PK
        string execution_id FK
        int step_order
        string agent_name
        string status
        float duration_ms
    }
    CONVERSATIONS ||--o{ CHAT_MESSAGES : contains
    AGENT_EXECUTIONS ||--o{ AGENT_STEP_LOGS : records
```

---

## Installation & Running

### Prerequisites
- Python 3.12+
- Node.js 20+
- [Ollama](https://ollama.com/) installed locally with `llama3.2:3b` pulled:
  ```bash
  ollama pull llama3.2:3b
  ```

### 1. Backend Setup
```powershell
pip install -r requirements.txt
copy .env.example .env
# Index the default enterprise CSV corpus (non-destructive)
python -m rag.vector_store
# Start FastAPI backend
python -m uvicorn backend.main:app --reload --port 8000
```

### 2. Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### Legacy Streamlit UI (Optional)
```powershell
python -m streamlit run app/streamlit_app.py
```

---

## Testing & Benchmarks

```powershell
# Run all backend unit + API integration tests
python -m pytest -v

# Run frontend unit tests and production build
cd frontend
npm test
npm run build

# Run retrieval & latency benchmark
python -m backend.benchmarks.benchmark_latency
```

---

## Limitations & Future Scope

- **Local Ollama Dependency**: Cloud deployments require an external Ollama host or compatible inference endpoint (`OLLAMA_BASE_URL`).
- **Future Scope**: Cross-encoder neural reranking, role-based access control (RBAC) per document collection, and asynchronous Celery/Redis ingestion workers for 100k+ document corpora.
