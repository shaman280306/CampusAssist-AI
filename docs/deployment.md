# CampusAssist AI — Deployment Guide

This guide covers local development, containerized Docker Compose deployment, and the exact infrastructure steps required for production cloud hosting. Pair this guide with [DEPLOYMENT_CHECKLIST.md](../DEPLOYMENT_CHECKLIST.md).

---

## 1. Local Development Mode (Out-of-the-Box)

Locally, the backend defaults to SQLite (`backend/data/campusassist.db`), local private storage (`backend/storage/private/`), local ChromaDB (`rag-chatbot/chroma_db/`), and development JWT/auth defaults when `APP_ENV=development`.

- Configure `backend/.env` (from `backend/.env.example`) with your `GROQ_API_KEY`.
- Configure `frontend/.env.local` (from `frontend/.env.example`) with `NEXT_PUBLIC_API_URL=http://127.0.0.1:8000/api/v1`.
- Launch Uvicorn on `127.0.0.1:8000` and Next.js on `localhost:3000` (or `:3001`).

---

## 2. Docker Compose Stack

The repository includes [docker-compose.yml](../docker-compose.yml) defining three services (`pgvector/pgvector:pg16`, FastAPI `backend/`, and Next.js `frontend/`):

> **Known Container Build Limitation**: [backend/Dockerfile](../backend/Dockerfile) runs `pip install -r /app/backend/requirements.txt`, and [backend/requirements.txt](../backend/requirements.txt) currently omits `fastapi`, `uvicorn`, `bcrypt`, and `httpx`. Add those pinned backend dependencies (`fastapi==0.165.0`, `uvicorn==0.54.0`, `bcrypt==5.0.0`) to `backend/requirements.txt` before running `docker compose up --build`.

```powershell
# Ensure GROQ_API_KEY, JWT_SECRET_KEY, and POSTGRES_PASSWORD are set in your shell or env file
docker compose up --build
```

Key container notes:
- `postgres` uses the `pgvector/pgvector:pg16` image and mounts `./backend/migrations/001_postgres_schema.sql` into `/docker-entrypoint-initdb.d/001_schema.sql` on a fresh volume, creating **22 standard relational tables** (**20** with `ENABLE` + `FORCE ROW LEVEL SECURITY`; `users` and `audit_logs` excluded). **`pgvector` is not currently used** (`CREATE EXTENSION IF NOT EXISTS "vector"` remains commented out, and vector retrieval uses ChromaDB).
- `backend` sets `APP_ENV=production` and persists `/app/rag-chatbot/chroma_db` and `/app/backend/storage/private` via Docker volumes (`chroma_data`, `private_storage`).
- `frontend` builds Next.js in production mode (`npm run build` -> `npm run start`) inside `node:22-alpine`.

---

## 3. Cloud Production Requirements (Mandatory Before Public Launch)

Before running CampusAssist AI as a multi-instance public service, fix the `backend/requirements.txt` runtime package list and provision the following components:

1. **Managed PostgreSQL & Live RLS Verification**:
   - Provision PostgreSQL 16+ (e.g., Supabase or Neon) and set `DATABASE_URL` cleanly with TLS (`?sslmode=require`).
   - Execute [backend/migrations/001_postgres_schema.sql](../backend/migrations/001_postgres_schema.sql) and run two-account concurrency + connection-pooling RLS isolation tests against the live PostgreSQL instance (not yet verified).
   - Ensure the database role used by FastAPI does **not** bypass RLS (avoid `SUPERUSER` / `BYPASSRLS` in app connections).
2. **Private Object Storage**:
   - Local filesystem storage (`backend/storage/private/`) is single-host disk storage, not distributed cloud storage. For multi-replica or serverless backend containers, adapt [backend/services/storage_service.py](../backend/services/storage_service.py) to Amazon S3, Cloudflare R2, or private Supabase Storage with short-lived signed URLs.
3. **Production Auth, Secrets & CORS**:
   - Set `APP_ENV=production` (disables dev token returns in `/auth/signup` and `/auth/forgot-password`).
   - Configure a real SMTP / transactional email provider for email verification and password reset delivery.
   - Inject a cryptographically random `JWT_SECRET_KEY` (at least 32 bytes).
   - Restrict `CORS_ORIGINS` strictly to your deployed HTTPS frontend origin(s).
4. **Vector Store Scaling**:
   - Local persistent ChromaDB works on single-node deployments with persistent volumes; evaluate `pgvector` or dedicated hosted Chroma/Qdrant if scaling backend containers horizontally.
5. **TLS, Reverse Proxy & Backups**:
   - Terminate HTTPS at the edge (Vercel, Nginx, Cloudflare, or cloud load balancer) with HSTS enabled.
   - Monitor `GET /api/v1/health` (`status == "healthy"`) and schedule automated PostgreSQL, storage, and vector snapshots (or run `scripts/backup_data.py` on single-node VMs).
