# CampusAssist AI — The University Intelligence OS

> **One Intelligence. Every Academic Possibility.**  
> *Your documents. Your intelligence. Your private academic workspace.*

CampusAssist AI is a multi-user, evidence-grounded academic intelligence platform combining a **Next.js (TypeScript + Tailwind CSS)** web application, a **FastAPI** backend with JWT authentication and strict tenant isolation, private document storage, a relational database (**PostgreSQL-ready** with local SQLite fallback), and the preserved **LangChain + ChromaDB + `all-MiniLM-L6-v2` + `BAAI/bge-reranker-base` + Groq (`openai/gpt-oss-120b`)** RAG engine.

---

## Architecture Overview

```
User Browser
  └── Next.js 16 + React 19 + TypeScript + Tailwind CSS (frontend/)
        │  Authenticated Bearer JWT API Calls
        ▼
FastAPI REST API (/api/v1/*) (backend/)
  ├── Auth & RBAC (bcrypt + HS256 JWT + optional Supabase JWT)
  ├── Tenant-Scoped Workspaces & PostgreSQL/SQLite Models
  ├── Private PDF Storage (SHA-256 deduplication + short-lived HMAC signed URLs)
  ├── Tenant-Isolated Vector Service (ChromaDB `campusassist_tenants` + BGE Reranker)
  ├── Groq LLM Engine (prompt-injection fenced evidence + retry/backoff)
  └── Intelligence Modules: StudyForge, ResearchPilot, Academic Radar, Knowledge Graph, Lineage
```

> **Legacy Compatibility:** The original Streamlit single-user app (`rag-chatbot/app.py`) and its existing ChromaDB collection (`langchain`, 191 chunks) remain completely preserved and runnable via `streamlit run app.py`.

---

## Implemented Modules & Capabilities

1. **Multi-User Authentication & Onboarding** (`/auth`, `/onboarding`): Sign-up, sign-in, session refresh, email verification workflow, password recovery/reset, least-privilege role enforcement (`student`, `researcher`, `faculty`, `admin`), privacy export (`.json`), and cascading account deletion.
2. **Campus Command Centre** (`Overview`): Live user-scoped metrics, **My Academic Intelligence** recommendations computed from real quiz/flashcard/deadline records, quick actions, and **AI Command Centre** natural-language intent routing.
3. **Evidence Intelligence & AI Assistant**: Three evidence states — `[DOCUMENT VERIFIED]`, `[GENERAL ACADEMIC GUIDANCE]`, and `[INSUFFICIENT DOCUMENT EVIDENCE]` — with expandable page-level citations, follow-up suggestions, and `.txt` transcript export.
4. **CampusMind Semantic Search & Global Search**: Cross-document vector similarity search (`all-MiniLM-L6-v2` + `BAAI/bge-reranker-base`) strictly scoped to the authenticated user.
5. **Private Document Library**: Server-side PDF validation, SHA-256 deduplication, processing job tracking, short-lived signed download URLs, retry on failure, and granular single-document vector deletion.
6. **StudyForge AI**: Grounded summarizer, study notes generator + personal notes, interactive MCQ mock exams with automated scoring & attempt history, flip flashcards with Known / Needs Revision persistence, and Viva Voce prep.
7. **ResearchPilot**: Multi-document comparative analysis & evidence matrices with saved research sessions.
8. **Academic Radar**: Deadline extraction from PDFs, human confirmation/rejection workflow, manual event creation, chronological timeline, and `.ics` calendar export.
9. **Knowledge Graph & Knowledge Lineage**: Interactive SVG concept/document network inspector + source lineage tracing for generated answers, summaries, notes, and research.
10. **Memory Workspaces & Productivity Studio**: Isolated subject workspaces, revision task planner, and functioning Pomodoro focus timer.
11. **Restricted Admin Console** (`role === "admin"`): Operational counts and audit telemetry without exposing private document contents.

---

## Project Structure

```
CampusAssist_AI_Industrial_Training_2026/
├── backend/
│   ├── core/            # Config, bcrypt/JWT security, signed URLs, RBAC, rate limiter
│   ├── db/              # SQLAlchemy models & session management
│   ├── migrations/      # PostgreSQL + Row-Level Security DDL (001_postgres_schema.sql)
│   ├── services/        # Storage, tenant ChromaDB vector service, RAG & academic services
│   ├── api/v1/          # Versioned REST endpoints (auth, workspaces, documents, assistant, etc.)
│   ├── tests/           # Multi-tenant isolation tests & RAG quality evaluation suite
│   ├── main.py          # FastAPI entrypoint
│   └── Dockerfile
├── frontend/            # Next.js TypeScript + Tailwind CSS application
│   ├── app/             # Landing, Auth, Onboarding, and Workspace shell pages
│   ├── components/      # Modular intelligence UI views
│   └── Dockerfile
├── rag-chatbot/         # Preserved Streamlit RAG OS & existing ChromaDB store
├── scripts/             # Backup & restore utility (backup_data.py)
└── docker-compose.yml   # Full-stack PostgreSQL + FastAPI + Next.js deployment
```

---

## Setup & Local Execution

### 1. Environment Variables
- Backend: copy `backend/.env.example` to `backend/.env` and ensure `GROQ_API_KEY` is configured (or reuse existing `rag-chatbot/.env`).
- Frontend: copy `frontend/.env.example` to `frontend/.env.local` (`NEXT_PUBLIC_API_URL=http://127.0.0.1:8000/api/v1`).

### 2. Run the FastAPI Backend
```powershell
.\rag-chatbot\venv\Scripts\uvicorn.exe backend.main:app --host 127.0.0.1 --port 8000 --reload
```
API docs: `http://127.0.0.1:8000/api/docs` | Health check: `http://127.0.0.1:8000/api/v1/health`

### 3. Run the Next.js Frontend
```powershell
cd frontend
npm run dev
```
Open `http://localhost:3000`.

### 4. Run Legacy Streamlit App (Preserved)
```powershell
.\rag-chatbot\venv\Scripts\streamlit.exe run app.py
```

---

## Running Tests & Backups

```powershell
# Multi-tenant API & two-account security isolation tests
.\rag-chatbot\venv\Scripts\python.exe -m unittest backend.tests.test_platform_api -v

# AI Quality & RAG Evaluation suite (citations, insufficient evidence, prompt-injection defense)
.\rag-chatbot\venv\Scripts\python.exe -m unittest backend.tests.test_rag_eval -v

# Backup local database, private files, and ChromaDB
.\rag-chatbot\venv\Scripts\python.exe scripts\backup_data.py
```

---

## External Dependencies for Cloud Deployment

The platform runs locally out-of-the-box with SQLite, local private storage, HS256 JWT, and local ChromaDB. Before deploying to public cloud infrastructure, configure:
- **Managed PostgreSQL** (`DATABASE_URL` via Supabase/Neon) and run `backend/migrations/001_postgres_schema.sql`.
- **Production `JWT_SECRET_KEY`** and strict **`CORS_ORIGINS`**.
- **SMTP / Email Provider** (or Supabase Auth) for outbound verification/reset emails.
- **Private Object Storage** (S3 / Cloudflare R2 / Supabase Storage) if deploying across stateless containers.
