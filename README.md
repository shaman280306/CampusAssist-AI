# CampusAssist AI — The University Intelligence OS

> **One Intelligence. Every Academic Possibility.**  
> *Your documents. Your intelligence. Your private academic workspace.*

CampusAssist AI is a multi-user, evidence-grounded academic intelligence platform combining a **Next.js (TypeScript + Tailwind CSS)** web application, a **FastAPI** backend with JWT authentication and strict tenant isolation, private PDF storage, a relational database (**SQLite** for local development with a **PostgreSQL + Row-Level Security** schema for production), and a two-stage **LangChain + ChromaDB + HuggingFace + Groq** retrieval-augmented generation (RAG) engine.

---

## Navigation

- [Live Deployment](#live-deployment)
- [Core Capabilities](#core-capabilities)
- [Architecture Overview](#architecture-overview)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Windows Local Setup](#windows-local-setup)
- [Environment Variables](#environment-variables)
- [Running the Platform](#running-the-platform)
- [API Overview](#api-overview)
- [Testing & Observed Verification](#testing--observed-verification)
- [Security & Current Limitations](#security--current-limitations)
- [Screenshots & Demo](#screenshots--demo)
- [Additional Documentation](#additional-documentation)
- [License & Attribution](#license--attribution)

---

## Live Deployment

- **Live Web App (Vercel)**: https://campus-assist-ai.vercel.app
- **Live FastAPI Backend & Swagger Docs (Render)**: https://campusassist-api-ez14.onrender.com/api/docs
- **Backend Health Endpoint**: https://campusassist-api-ez14.onrender.com/api/v1/health

### Quick Demo Walkthrough

1. **Create an isolated account**: Open [CampusAssist AI](https://campus-assist-ai.vercel.app) and register a new user account to initialize a private workspace.
2. **Upload PDF / notes**: Upload an academic PDF (syllabus, regulation, or study notes) in the Document Library.
3. **Ask citation-grounded questions**: Query the uploaded material in the AI Assistant to inspect page-level citations and Strict vs. Smart evidence modes.
4. **Verify tenant isolation**: Register or sign in with a second independent account and confirm that the first account's documents, conversations, and generated study assets are completely isolated.

### Cloud Deployment Topology

```mermaid
flowchart LR
    Browser["User Browser"] -->|"HTTPS"| Vercel["Vercel (Next.js 16)"]
    Vercel -->|"REST API + Bearer JWT"| Render["Render (FastAPI + LangChain / Groq)"]
    Render -->|"SQLAlchemy + psycopg2"| Neon["Neon (PostgreSQL + RLS)"]
```

---

## Core Capabilities

### Identity, Workspaces & Security
- **Multi-User Auth & Onboarding** (`/auth`, `/onboarding`): Account registration, sign-in, refresh token rotation, email verification and password reset workflows, profile onboarding, privacy JSON export (`/api/v1/auth/me/export`), and cascading account deletion (`/api/v1/auth/me`).
- **Role-Based Access Control (RBAC)**: Least-privilege roles (`student`, `researcher`, `faculty`, `admin`), with an admin telemetry console (`/api/v1/admin/overview`) restricted to `admin` accounts without exposing user document text.
- **Memory Workspaces**: Isolated academic contexts (courses, semesters, or research projects) keeping documents, conversations, notes, flashcards, quizzes, tasks, and knowledge graphs separated.

### Document Intelligence & Grounded RAG
- **Private Document Library**: Server-side PDF magic-header (`%PDF-`) and 25 MB size validation, SHA-256 duplicate prevention per workspace, processing job state tracking, short-lived HMAC-SHA256 signed download URLs, retry on failure, and single-document vector purging without resetting shared collections.
- **Evidence Intelligence & AI Assistant**: Two-stage retrieval (`all-MiniLM-L6-v2` `top_k=15` semantic search + `BAAI/bge-reranker-base` CrossEncoder `rerank_top_k=5`) with `untrusted_document_evidence` prompt-injection fencing and an empirical heuristic threshold (`rerank_score >= 0.001`) governing three explicit evidence categories:
  - `[DOCUMENT VERIFIED]` — Grounded in retrieved chunks with source PDF filename and page citations.
  - `[GENERAL ACADEMIC GUIDANCE]` — Returned in Smart Mode when `rerank_score < 0.001` or when retrieved documents do not answer the question (zero fabricated citations).
  - `[INSUFFICIENT DOCUMENT EVIDENCE]` — Returned in Strict Mode when `rerank_score < 0.001` or supporting document evidence is unavailable.
- **CampusMind & Global Search**: Cross-document semantic search alongside unified keyword search across documents, conversations, and saved notes.

### Learning, Research & Productivity Studio
- **Campus Command Centre**: Real database-driven workspace metrics, rule-based **My Academic Intelligence** study recommendations, quick actions, and a natural-language **AI Command Centre** intent router.
- **StudyForge AI**: Grounded document summarizer, structured study notes generator, personal Markdown notes CRUD, flip flashcards with `known` / `needs_revision` tracking, customizable MCQ mock exams with automated scoring, and Viva Voce preparation guides.
- **ResearchPilot**: Multi-document comparative analysis and persistent research sessions.
- **Academic Radar**: Automated deadline extraction from uploaded PDFs with human Confirm/Edit/Reject review, manual event creation, and standard `.ics` calendar export.
- **Knowledge Graph & Knowledge Lineage**: Interactive SVG workspace concept/document graph extraction and source traceability linking generated study assets back to original document passages and page numbers.
- **Productivity Studio**: Revision task planner (CRUD + completion toggle) and functioning Focus Mode Pomodoro timer.

---

## Architecture Overview

```mermaid
flowchart LR
    Browser["User Browser (Desktop / Mobile)"] -->|"HTTPS / REST + Bearer JWT"| Frontend["Next.js 16 Frontend (frontend/)"]
    Frontend -->|"REST API (/api/v1/*)"| Backend["FastAPI Application (backend/)"]

    subgraph BackendServices["Backend Core & Services"]
        Auth["Auth, RBAC & Rate Limiter"]
        Docs["PDF Validation & Private Storage"]
        RAG["Two-Stage RAG + Evidence Engine"]
        Modules["StudyForge, ResearchPilot, Radar, Graph"]
    end

    Backend --> Auth
    Backend --> Docs
    Backend --> RAG
    Backend --> Modules

    Auth -->|"SQLAlchemy ORM"| RelDB["SQLite (dev) / PostgreSQL (prod)"]
    Modules -->|"SQLAlchemy ORM"| RelDB
    Docs -->|"Per-User Private Files"| Storage["Local Filesystem Storage"]
    RAG -->|"Strict owner_id Filter"| Chroma["ChromaDB (campusassist_tenants)"]
    RAG -->|"CrossEncoder Rerank + Inference"| Groq["Groq LLM API (openai/gpt-oss-120b)"]
```

> **Legacy Streamlit Compatibility**: The original single-user Streamlit OS ([rag-chatbot/app.py](rag-chatbot/app.py)) and its ChromaDB collection (`langchain`, 191 chunks) remain preserved and runnable via [app.py](app.py).

For deep technical details on the RAG thresholds, tenant isolation layers, and data model, see [docs/architecture.md](docs/architecture.md).

---

## Technology Stack

| Layer | Technologies Verified in Codebase |
| :--- | :--- |
| **Frontend** | Next.js `16.5.1`, React `19.3.1`, TypeScript `5`, Tailwind CSS `4.3.3` (`@tailwindcss/turbopack`), `lucide-react` `1.89.0` |
| **Backend API** | FastAPI `0.165.0`, Uvicorn `0.54.0`, SQLAlchemy `2.1.9`, Pydantic, PyJWT `2.15.1`, `bcrypt` `5.0.0`, `python-multipart` `0.0.34` |
| **AI & RAG Pipeline** | LangChain `0.1.17`, `langchain-groq` `0.1.5`, ChromaDB `0.4.24`, `sentence-transformers` `2.7.0` (`all-MiniLM-L6-v2` + `BAAI/bge-reranker-base`), `pypdf` `4.2.0`, Groq (`openai/gpt-oss-120b`) |
| **Databases & Storage** | SQLite (default local dev DB), PostgreSQL migration schema (`backend/migrations/001_postgres_schema.sql`), local private filesystem storage (`backend/storage/private/`) |
| **Legacy Interface** | Streamlit `1.32.0` (`rag-chatbot/`) |
| **Containers** | Docker & Docker Compose (`docker-compose.yml`, `pgvector/pgvector:pg16`, Node 22 Alpine, Python 3.11 Slim) |

---

## Project Structure

```text
CampusAssist_AI_Industrial_Training_2026/
├── app.py                              # Root launcher for legacy Streamlit app
├── DEPLOYMENT_CHECKLIST.md             # Production pre-release gate checklist
├── docker-compose.yml                  # Multi-container PostgreSQL + FastAPI + Next.js stack
├── requirements.txt                    # Python RAG/Streamlit pinned requirements
├── CONTRIBUTING.md                     # Contribution, branch, and privacy workflow
├── SECURITY.md                         # Security controls, limitations, and disclosure policy
├── docs/
│   ├── architecture.md                 # System design, RAG pipeline, and data isolation
│   └── deployment.md                   # Local, Docker, and cloud deployment guide
├── backend/
│   ├── .env.example                    # Backend environment variable template
│   ├── Dockerfile                      # Python 3.11 Slim FastAPI container
│   ├── main.py                         # FastAPI app, CORS, health check, router mounting
│   ├── requirements.txt                # Backend Python extensions + PostgreSQL driver
│   ├── api/v1/                         # 8 REST routers: auth, workspaces, documents, assistant, search, studyforge, modules, admin
│   ├── core/                           # Config loader, bcrypt/JWT/HMAC helpers, RBAC, rate limiter
│   ├── db/                             # SQLAlchemy engine, PRAGMA FK hook, 22 ORM models
│   ├── migrations/
│   │   └── 001_postgres_schema.sql     # PostgreSQL DDL + Row-Level Security (RLS) policies
│   ├── services/                       # Academic, document, RAG, storage, and ChromaDB tenant services
│   └── tests/                          # Multi-tenant API, RAG evaluation, and real-PDF E2E suites
├── frontend/
│   ├── .env.example                    # Frontend API URL template
│   ├── Dockerfile                      # Multi-stage Node 22 Next.js container
│   ├── package.json                    # Next.js 16 + React 19 scripts and dependencies
│   ├── app/                            # Routes: /, /auth, /onboarding, /workspace
│   ├── components/                     # Overview, Assistant, CampusMind, Documents, StudyForge, IntelligenceModules
│   └── lib/                            # API fetch/refresh client & TypeScript types
├── rag-chatbot/                        # Preserved single-user Streamlit OS & legacy MIT LICENSE
├── scripts/
│   └── backup_data.py                  # Zip backup & restore utility for DB, storage, and ChromaDB
├── test_campusassist.py                # Legacy v1 verification script
└── test_campusassist_os.py             # Legacy Streamlit OS 9-test integration suite
```

---

## Windows Local Setup

### Prerequisites
- **Python**: `3.11.x` (verified with `Python 3.11.9`)
- **Node.js & npm**: Node `20+` / `22+` (verified locally with `npm 11.16.0`; container uses `node:22-alpine`)
- **Groq API Key**: Required for live LLM inference (`GROQ_API_KEY`)

### 1. Clone and Create Python Virtual Environment
```powershell
git clone https://github.com/shaman280306/CampusAssist-AI.git
cd CampusAssist-AI

python -m venv rag-chatbot\venv
.\rag-chatbot\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
```

> **Dependency & Container Limitation**: [backend/requirements.txt](backend/requirements.txt) inherits `rag-chatbot/requirements.txt` and pins `PyJWT`, `python-multipart`, `SQLAlchemy`, and `psycopg2-binary` (used only for PostgreSQL; not required for local SQLite). It currently omits FastAPI (`fastapi==0.165.0`), ASGI server (`uvicorn==0.54.0`), password hashing (`bcrypt==5.0.0`), and test HTTP client (`httpx==0.28.1`). Install those exact verified runtime packages locally, and add them to `backend/requirements.txt` before running `docker compose up --build`:
> ```powershell
> pip install fastapi==0.165.0 uvicorn==0.54.0 bcrypt==5.0.0 httpx==0.28.1
> ```

### 2. Install Frontend Dependencies
```powershell
cd frontend
npm install
cd ..
```

---

## Environment Variables

Never commit `.env`, `.env.local`, `.env.*`, or `.jwt_secret` files. Copy the provided templates and populate your own values (`load_all_env()` in [backend/core/config.py](backend/core/config.py) checks `backend/.env`, `rag-chatbot/.env`, and root `.env` in order):

```powershell
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env.local
```

### Key Configuration Variables

| Scope | Variable | Default / Example | Purpose |
| :--- | :--- | :--- | :--- |
| Backend | `APP_ENV` | `development` | Controls dev token return in auth flows (`!= production`) |
| Backend | `DATABASE_URL` | `sqlite:///./backend/data/campusassist.db` | SQLAlchemy DB URL (SQLite locally, PostgreSQL in prod) |
| Backend | `GROQ_API_KEY` | *(required secret)* | Server-side Groq API key (never exposed to browser) |
| Backend | `GROQ_MODEL` | `openai/gpt-oss-120b` | Groq chat model identifier |
| Backend | `JWT_SECRET_KEY` | *(dev `.jwt_secret` or strong random string)* | HS256 JWT & HMAC signed download URL signing key |
| Backend | `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001` | Allowed browser origins (`*` rejected) |
| Backend | `MAX_UPLOAD_BYTES` | `26214400` (25 MB) | Server-side PDF size limit (`validate_pdf_bytes`) |
| Backend | `MAX_AI_REQUESTS_PER_HOUR` | `120` | Per-user sliding-window AI rate limit (`check_ai_rate_limit`) |
| Backend | `SUPABASE_URL` / `SUPABASE_JWT_SECRET` | *(empty locally)* | Optional Supabase JWT validation |
| Frontend | `NEXT_PUBLIC_API_URL` | `http://127.0.0.1:8000/api/v1` | FastAPI base URL consumed by browser client |
| Tests | `TEST_PDF_EXP6`, `TEST_PDF_EXP8` | *(optional local PDF paths)* | Optional paths to enable `test_real_pdf_e2e.py` |

---

## Running the Platform

### 1. Start the FastAPI Backend
```powershell
.\rag-chatbot\venv\Scripts\uvicorn.exe backend.main:app --host 127.0.0.1 --port 8000 --reload
```
- **Swagger UI**: `http://127.0.0.1:8000/api/docs`
- **ReDoc**: `http://127.0.0.1:8000/api/redoc`
- **Health Check**: `http://127.0.0.1:8000/api/v1/health`

### 2. Start the Next.js Frontend
```powershell
cd frontend
npm run dev
```
Open `http://localhost:3000` (or `http://localhost:3001` if port `3000` is occupied).

### 3. Run the Preserved Legacy Streamlit App (Optional)
```powershell
.\rag-chatbot\venv\Scripts\streamlit.exe run app.py
```

### 4. Local Backup & Restore Utility
```powershell
# Create timestamped zip archive of backend/data, backend/storage, and rag-chatbot/chroma_db
.\rag-chatbot\venv\Scripts\python.exe scripts\backup_data.py
```

---

## API Overview

Interactive OpenAPI documentation is available at `/api/docs` when running the backend. Summary of the **61** `/api/v1/*` router endpoints across `8` routers (`auth`: 10, `workspaces`: 4, `documents`: 9, `assistant`: 8, `search`: 2, `studyforge`: 12, `modules`: 14, `admin`: 2) plus **2** top-level health handlers (`GET /health`, `GET /api/v1/health`) = **63** route handlers total:

| Prefix / Group | Endpoints | Key Capabilities |
| :--- | :--- | :--- |
| `/` & `/api/v1/health` | `GET /health`, `GET /api/v1/health` | Real DB, ChromaDB vector store, storage, and Groq config checks |
| `/api/v1/auth` | `signup`, `signin`, `refresh`, `verify-email`, `forgot-password`, `reset-password`, `GET /api/v1/auth/me`, `PATCH /api/v1/auth/me/profile`, `GET /me/export`, `DELETE /me` | JWT lifecycle, onboarding, privacy JSON export, full deletion |
| `/api/v1/workspaces` | `GET`, `POST`, `PATCH /{id}`, `DELETE /{id}` | Isolated workspace CRUD |
| `/api/v1/documents` | `GET`, `POST /upload`, `GET /{id}`, `GET /{id}/chunks`, `POST /{id}/signed-url`, `GET /{id}/download`, `PATCH /{id}`, `POST /{id}/retry`, `DELETE /{id}` | PDF validation, SHA-256 deduplication, signed downloads, granular vector delete |
| `/api/v1/assistant` | `conversations` CRUD + `/export`, `POST /ask`, `POST /command-route` | Evidence-grounded RAG (`strict`/`smart`), transcript `.txt` export, command routing |
| `/api/v1/search` | `GET /semantic`, `GET /global` | Tenant-scoped vector search & cross-entity search |
| `/api/v1/studyforge` | `POST /summarize`, `POST /notes/generate`, `notes` CRUD, `quizzes` generate/list/submit, `flashcards` generate/list/patch, `POST /viva` | Summaries, notes, MCQs, flashcards, and viva preparation |
| `/api/v1` (Modules) | `dashboard/overview`, `research/compare`, `research/sessions`, `academic-radar/*` + `export.ics`, `knowledge-graph`, `lineage`, `tasks/*` | Dashboard intelligence, multi-doc comparison, deadlines, graph, lineage, tasks |
| `/api/v1/admin` | `GET /overview`, `PATCH /users/{id}/role` | Admin-only aggregate metrics, audit logs, and role management |

---

## Testing & Observed Verification

Run all verification suites locally with your `GROQ_API_KEY` configured:

```powershell
# 1. Backend multi-tenant API, RAG evaluation & optional real-PDF E2E suites
.\rag-chatbot\venv\Scripts\python.exe -m unittest backend.tests.test_platform_api backend.tests.test_rag_eval backend.tests.test_real_pdf_e2e -v

# 2. Optional: run real-PDF E2E tests against two local PDFs
$env:TEST_PDF_EXP6="C:\path\to\doc1.pdf"
$env:TEST_PDF_EXP8="C:\path\to\doc2.pdf"
.\rag-chatbot\venv\Scripts\python.exe -m unittest backend.tests.test_real_pdf_e2e -v

# 3. Legacy Streamlit OS integration suite
.\rag-chatbot\venv\Scripts\python.exe test_campusassist_os.py

# 4. Frontend lint, TypeScript check & production build
cd frontend
npm run lint
npx tsc --noEmit
npm run build
```

### Reproducible Repository Test Results
- **`backend.tests.test_platform_api` + `test_rag_eval` + `test_real_pdf_e2e`** *(without `TEST_PDF_*` env vars)*: **`Ran 3 tests in 30.690s — OK (skipped=1)`** (`test_real_pdf_e2e` skipped cleanly with missing-env message).
- **`backend.tests.test_real_pdf_e2e`** *(with `TEST_PDF_EXP6` & `TEST_PDF_EXP8` set)*: **`Ran 1 test in 89.419s — OK`**.
- **Combined 3-suite backend run** *(with `TEST_PDF_EXP6` & `TEST_PDF_EXP8` set)*: **`Ran 3 tests in 127.521s — OK`**.
- **Legacy Streamlit OS suite (`test_campusassist_os.py`)**: **`Ran 9 tests in 31.789s — OK`**; legacy ChromaDB `langchain` (`191` chunks) verified intact.
- **Backup utility (`scripts/backup_data.py`)**: Archive creation and restore verified (`10` files archived and restored cleanly to an isolated temporary directory).
- **Frontend static & build checks**: `npm run lint` (`eslint`) exited `0`; `npx tsc --noEmit` exited `0`; `npm run build` produced a verified local `.next` production build.

### Ad-Hoc & Unverified Checks
- **Ad-Hoc Live HTTP Validation (Not a Repo Test File)**: Executed `41` live HTTP assertions via a temporary external verification script against `127.0.0.1:8000` (41/41 passed covering auth, PDF indexing, Strict/Smart RAG, StudyForge, ResearchPilot, Academic Radar, Knowledge Graph `14` nodes / `18` edges, Lineage, Tasks, Dashboard, and two-account isolation).
- **Browser UI & PostgreSQL RLS**: Not verified via automated browser traversal (missing Chrome `DevToolsActivePort`) or live PostgreSQL execution (pending DB credentials).

---

## Security & Current Limitations

### Implemented Security Controls (Application Layer)
- Server-side `GROQ_API_KEY` isolation (never sent to frontend clients).
- `bcrypt` password hashing (12 rounds), HS256 JWT access/refresh tokens, RBAC role checks (`admin` routes blocked for `student` with HTTP `403`).
- Application-layer tenant scoping (`owner_id` / `user_id` / parent FK checks via `require_workspace_access`) and ChromaDB `where` metadata filters (`owner_id`, `workspace_id`, `document_id`) with Python post-filter verification.
- Prompt-injection fencing (`untrusted_document_evidence`) around retrieved PDF chunks.
- Short-lived HMAC-SHA256 signed download tokens verified in constant time.

### Honest Current Limitations (Pre-Production)
- **SQLite Has No Database-Level RLS; PostgreSQL RLS Untested Live**: Local development runs on SQLite, which provides **no** Row-Level Security guarantees equivalent to PostgreSQL RLS. [001_postgres_schema.sql](backend/migrations/001_postgres_schema.sql) defines RLS across `20` of `22` tables (`users` and `audit_logs` excluded), and [dependencies.py](backend/core/dependencies.py) propagates `app.current_user_id`, but live PostgreSQL execution remains **untested** (missing DB credentials and `psycopg2` installation in the local `venv`). **`pgvector` is not used**; vector retrieval runs solely on ChromaDB.
- **Automated Browser UI Testing**: Live Chrome DevTools browser automation was **blocked** locally due to missing `DevToolsActivePort`; frontend verification rests on `eslint`, `tsc --noEmit`, local production build, and live backend API validation rather than automated browser traversal.
- **Email / SMTP Delivery**: When `APP_ENV != "production"`, verification and password-reset tokens are returned in API responses (`dev_verification_token`, `dev_reset_token`); no external SMTP provider is wired yet.
- **Single-Host Filesystem Storage & In-Memory Limits**: Private uploads (`backend/storage/private/`), local ChromaDB, and `InMemoryRateLimiter` operate on a single host disk/process rather than distributed cloud object storage or Redis.
- **Container Build Prerequisite**: `backend/requirements.txt` must be updated with `fastapi`, `uvicorn`, and `bcrypt` before running `docker compose up --build`.

---

## Screenshots & Demo

- **Next.js Web UI (`frontend/`)**: No verified screenshots are committed yet. Before publishing final showcase visuals, capture genuine screenshots of:
  1. Landing & Auth Flow (`/`, `/auth`)
  2. Campus Command Centre & AI Command Bar (`/workspace` Overview)
  3. Evidence-Linked AI Assistant (`[DOCUMENT VERIFIED]` citations & excerpts)
  4. Document Library & Processing Status
  5. StudyForge AI (Interactive Mock Exam / Flip Flashcards)
  6. Knowledge Graph & Academic Radar Timeline
- **Legacy Streamlit Prototype Preview**: Preserved at [rag-chatbot/demo.gif](rag-chatbot/demo.gif) for the original v1 Streamlit interface.

---

## Additional Documentation

- [docs/architecture.md](docs/architecture.md) — System architecture, RAG thresholds, database schema, and tenant isolation model.
- [docs/deployment.md](docs/deployment.md) — Docker Compose & cloud deployment guide (PostgreSQL, storage, SMTP, HTTPS).
- [DEPLOYMENT_CHECKLIST.md](DEPLOYMENT_CHECKLIST.md) — Actionable production pre-release checklist.
- [SECURITY.md](SECURITY.md) — Security posture, threat mitigations, limitations, and disclosure guidelines.
- [CONTRIBUTING.md](CONTRIBUTING.md) — Contributor rules, secret hygiene, and local validation workflow.

---

## License & Attribution

This project evolved from the open-source `rag-chatbot` foundation licensed under the **MIT License** (`Copyright (c) 2026 Snigdha Raghavan Pradhipa`), preserved verbatim at [rag-chatbot/LICENSE](rag-chatbot/LICENSE) alongside its original commit history. A separate root license file is intentionally omitted pending explicit attribution/co-licensing confirmation by the project maintainer.
