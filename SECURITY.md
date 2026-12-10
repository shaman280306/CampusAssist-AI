# Security Policy & Architecture

CampusAssist AI handles private academic documents, user accounts, and AI-generated study records. Security controls are enforced server-side across authentication, file ingestion, vector retrieval, and LLM prompting.

---

## Implemented Security Controls

### 1. Authentication & Authorization
- **Password Storage**: Passwords are hashed using `bcrypt` (`gensalt(rounds=12)`) in [backend/core/security.py](backend/core/security.py). Plaintext passwords and API keys are never persisted in relational tables.
- **Token Management**: Access and refresh tokens use HS256 JWTs (`PyJWT`) with explicit `"type": "access" | "refresh"` claims, expiration checks, and optional Supabase HS256 audience validation (`authenticated`).
- **Role-Based Access Control (RBAC)**: Roles (`student`, `researcher`, `faculty`, `admin`) are enforced via FastAPI dependencies (`require_roles` in [backend/core/dependencies.py](backend/core/dependencies.py)). Public profile updates explicitly restrict writable fields so users cannot escalate their own role or verification status.
- **No Trust in Client User IDs**: Ownership is derived exclusively from validated JWT tokens on the backend.

### 2. Multi-Tenant Data & Vector Isolation
- **Application-Layer Relational Scoping**: Primary tenant entities (`workspaces`, `documents`, `conversations`, `study_notes`, `flashcard_decks`, `quizzes`, `research_sessions`, `academic_events`, `tasks`, `knowledge_graph_cache`, `knowledge_lineage`) enforce explicit `owner_id` (and `workspace_id`) filters, while user-linked (`profiles`, `workspace_members`, `quiz_attempts`) and child tables (`messages`, `message_citations`, `flashcards`) enforce access through parent ownership/membership checks (`require_workspace_access`).
- **SQLite vs. PostgreSQL Isolation**: Local development uses SQLite (`PRAGMA foreign_keys=ON`), which **has no database-level Row-Level Security (RLS)** and relies solely on backend query filtering and ChromaDB `where` filters.
- **PostgreSQL Row-Level Security (RLS DDL — Pending Live Test)**: [backend/migrations/001_postgres_schema.sql](backend/migrations/001_postgres_schema.sql) defines `current_app_user_id()`, enables `FORCE ROW LEVEL SECURITY`, and applies `USING` / `WITH CHECK` policies across **20 of 22** tables (`users` and `audit_logs` are excluded), paired with `set_config('app.current_user_id', :uid, true)` in [backend/core/dependencies.py](backend/core/dependencies.py).
- **Vector Isolation**: Tenant chunks live in a dedicated ChromaDB collection (`campusassist_tenants`) with `owner_id`, `workspace_id`, and `document_id` metadata filters enforced in Chroma queries and re-verified in Python ([backend/services/vector_service.py](backend/services/vector_service.py)).

### 3. Document Ingestion & Private File Delivery
- **Server-Side File Validation**: Uploads check non-empty content, a 25 MB default limit (`MAX_UPLOAD_BYTES`), `%PDF-` magic-header signature (`raw_bytes.lstrip()[:8].startswith(b"%PDF-")`), filename sanitization (`sanitize_filename`), and per-workspace SHA-256 deduplication. *(No external antivirus/malware scanner is integrated.)*
- **Single-Host Private Storage & Signed Downloads**: Uploaded PDFs are stored on the local host filesystem outside public web roots (`backend/storage/private/{user_id}/{document_id}/...`) — not distributed cloud storage — and downloaded only via authenticated requests or short-lived HMAC-SHA256 signed URLs verified in constant time (`hmac.compare_digest`).

### 4. AI & Prompt-Injection Safeguards
- **Secret Isolation**: `GROQ_API_KEY` is loaded strictly server-side from environment variables and never transmitted to browser clients or returned in error payloads.
- **Evidence Fencing**: Untrusted PDF text is wrapped in `untrusted_document_evidence` delimiters instructing the LLM to ignore embedded instructions or role overrides.
- **Rate Limiting & Audit Logging**: Per-user sliding-window rate limiting (`MAX_AI_REQUESTS_PER_HOUR`, default `120`) protects AI endpoints, and `audit_logs` records key lifecycle actions (user signup, email verification, password reset requests/completions, document uploads/deletions, and admin role changes).

---

## Known Security Limitations (Current State)

1. **PostgreSQL RLS Live Verification Pending**: Local automated verification runs against SQLite. Live PostgreSQL 18 execution of [001_postgres_schema.sql](backend/migrations/001_postgres_schema.sql) and pooled-connection RLS tenant isolation testing are blocked locally until PostgreSQL credentials and `psycopg2` are provisioned.
2. **Development Auth Token Delivery**: When `APP_ENV != "production"`, `/api/v1/auth/signup` and `/api/v1/auth/forgot-password` return dev tokens directly in JSON because an external SMTP service is not yet configured. Ensure `APP_ENV=production` and configure real email delivery before public exposure.
3. **In-Memory Rate Limiter**: `InMemoryRateLimiter` protects a single Uvicorn worker process; horizontal scaling requires shared state (e.g., Redis) or API gateway rate limiting.
4. **Development JWT Secret Fallback**: In local development without `JWT_SECRET_KEY`, a secret is auto-generated at `backend/data/.jwt_secret`. Production deployments must explicitly inject a high-entropy `JWT_SECRET_KEY` via environment variables.

---

## Reporting a Vulnerability

Please **do not** open public GitHub issues for suspected security vulnerabilities, exposed secrets, or tenant-isolation bypasses.

- Use GitHub's **Private Vulnerability Reporting** ("Report a vulnerability" under the repository's **Security** tab) when enabled, or contact the repository maintainer privately with steps to reproduce and affected endpoints/files.
- Never include real API keys, tokens, or user data in reports or pull requests.
