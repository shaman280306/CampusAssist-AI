# CampusAssist AI — Technical Architecture

This document details the implemented architecture across the Next.js frontend, FastAPI backend, relational persistence layer, ChromaDB multi-tenant vector store, and Evidence Intelligence RAG pipeline.

---

## 1. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Client["Client Tier"]
        UI["Next.js 16 App Router (frontend/app & components)"]
    end

    subgraph API["Application Tier (FastAPI /api/v1)"]
        AuthAPI["auth.py & admin.py"]
        DocAPI["documents.py & workspaces.py"]
        AIAPI["assistant.py & search.py"]
        LearnAPI["studyforge.py & modules.py"]
    end

    subgraph Services["Service & Isolation Layer"]
        Sec["security.py & dependencies.py (JWT, bcrypt, RBAC, HMAC, RateLimit)"]
        Stor["storage_service.py (Private Per-User Files)"]
        Vec["vector_service.py (ChromaDB Tenant Collection)"]
        RAG["rag_service.py (Query Rewrite, Rerank, Fencing, Groq)"]
        Acad["academic_service.py (StudyForge, Radar, Research, Graph, Lineage)"]
    end

    subgraph Persistence["Persistence Tier"]
        DB["SQLite (dev) / PostgreSQL + RLS (prod DDL)"]
        Chroma["ChromaDB (campusassist_tenants + legacy langchain)"]
        Disk["Private Filesystem Storage (backend/storage/private)"]
        GroqCloud["Groq API (openai/gpt-oss-120b)"]
    end

    UI -->|"Bearer JWT + JSON / Multipart"| API
    AuthAPI & DocAPI & AIAPI & LearnAPI --> Sec
    DocAPI --> Stor
    AIAPI & DocAPI --> Vec
    AIAPI --> RAG
    LearnAPI --> Acad
    Acad --> RAG

    Sec & DocAPI & AIAPI & LearnAPI --> DB
    Stor --> Disk
    Vec --> Chroma
    RAG --> Vec
    RAG --> GroqCloud
```

---

## 2. Two-Stage RAG & Evidence Intelligence Pipeline

Implemented in [backend/services/vector_service.py](../backend/services/vector_service.py) and [backend/services/rag_service.py](../backend/services/rag_service.py):

```mermaid
flowchart LR
    Q["User Question + Chat History"] -->|"Last 6 turns"| Rewrite["Groq Query Reformulation"]
    Rewrite --> Embed["all-MiniLM-L6-v2 Query Embedding"]
    Embed --> Filter["ChromaDB Filter (owner_id + workspace_id + optional doc_ids)"]
    Filter -->|"Top 15 Chunks"| Rerank["BAAI/bge-reranker-base CrossEncoder"]
    Rerank -->|"Top 5 Chunks + Sigmoid Score"| Gate{"max(rerank_score) >= 0.001?"}

    Gate -->|"No & Strict Mode"| Insuff["[INSUFFICIENT DOCUMENT EVIDENCE] (0 citations)"]
    Gate -->|"No & Smart Mode"| SmartFallback["Groq General Guidance ([GENERAL ACADEMIC GUIDANCE], 0 citations)"]
    Gate -->|"Yes"| Fence["Wrap in untrusted_document_evidence delimiters + Prompt"]
    Fence --> LLM["Groq LLM (openai/gpt-oss-120b) + Retry/Backoff"]
    LLM --> Classify["Evidence Classification + Page-Number Citations + Follow-Ups"]
```

### Key Design Choices
- **Empirical CrossEncoder Gate**: `BAAI/bge-reranker-base` outputs sigmoid scores in `[0.0, 1.0]`. A low empirical heuristic threshold of `>= 0.001` (calibrated on a small local sample of academic PDFs, where unrelated queries scored near `0.000037` vs. `>= 0.0035` for relevant chunks) gates **both** modes in [rag_service.py](../backend/services/rag_service.py): Strict Mode returns `[INSUFFICIENT DOCUMENT EVIDENCE]` with `0` citations, and Smart Mode bypasses unrelated chunks to return general academic guidance. It is a heuristic floor rather than a universally calibrated probability threshold.
- **Citation Integrity**: Every chunk preserves 0-based `page` metadata from `pypdf` ingestion and maps it to 1-indexed `page_number` only when reliable (`None` otherwise), preventing fabricated page references.
- **Prompt-Injection Defense**: Retrieved text is fenced inside `untrusted_document_evidence` tags and explicitly marked non-executable in system prompts.

---

## 3. Data & Tenant Isolation Model

The SQLAlchemy schema in [backend/db/models.py](../backend/db/models.py) and PostgreSQL DDL in [backend/migrations/001_postgres_schema.sql](../backend/migrations/001_postgres_schema.sql) define **22 relational tables** across five domains:
1. **Identity**: `users`, `profiles`, `audit_logs`, `usage_records`
2. **Workspaces & Files**: `workspaces`, `workspace_members`, `documents`, `document_chunks`, `document_processing_jobs`
3. **Conversations**: `conversations`, `messages`, `message_citations`
4. **Learning Studio**: `study_notes`, `flashcard_decks`, `flashcards`, `quizzes`, `quiz_attempts` *(quiz questions are stored as JSON inside `quizzes`)*
5. **Intelligence & Productivity**: `research_sessions`, `academic_events`, `tasks`, `knowledge_graph_cache`, `knowledge_lineage`

- **Application-Layer Scoping (SQLite & Runtime)**: Primary tenant resources carry `owner_id`, while profile/membership/attempt tables carry `user_id` (`profiles`, `workspace_members`, `quiz_attempts`) and child tables scope through parent foreign keys (`messages`, `message_citations`, `flashcards`). On SQLite (`backend/data/campusassist.db`), **no database-level RLS exists**; isolation relies strictly on backend query filters, `require_workspace_access`, `ON DELETE CASCADE` (`PRAGMA foreign_keys=ON`), and ChromaDB metadata filters.
- **PostgreSQL RLS DDL (Pending Live Verification)**: `001_postgres_schema.sql` enables `FORCE ROW LEVEL SECURITY` across **20 of the 22 tables** (`users` and `audit_logs` are excluded) paired with `set_config('app.current_user_id', ...)` in [dependencies.py](../backend/core/dependencies.py). This RLS layer has not yet been executed or verified against a live PostgreSQL instance.
- **Granular Deletion**: Deleting a single document removes only its relational rows, its local directory (`backend/storage/private/{user_id}/{doc_id}`), and its ChromaDB IDs (`owner_id` + `document_id`), preserving all other documents.

---

## 4. Legacy Streamlit Coexistence

The original single-user application inside [rag-chatbot/](../rag-chatbot) uses the `langchain` ChromaDB collection (`191` existing chunks) and JSON registries in `rag-chatbot/data/`. The v2 multi-tenant backend shares the persistent ChromaDB directory (`rag-chatbot/chroma_db`) via a separate `campusassist_tenants` collection so legacy workflows remain intact and non-destructive.
