# CampusAssist AI — Production Deployment Checklist

This checklist covers every technical, security, and operational requirement before promoting CampusAssist AI from local verification to public production.

---

## 1. Relational Database (Managed PostgreSQL 15+ / Supabase / Neon)
- [ ] Provision managed PostgreSQL database (`DATABASE_URL=postgresql://user:password@host:5432/dbname?sslmode=require`).
- [ ] Install `psycopg2-binary` in backend runtime (included in `backend/requirements.txt`).
- [ ] Apply schema and Row-Level Security (RLS) migration:
  ```bash
  psql "$DATABASE_URL" -f backend/migrations/001_postgres_schema.sql
  ```
- [ ] Connect backend using a **non-superuser application role** (PostgreSQL superusers bypass RLS unless `FORCE ROW LEVEL SECURITY` applies and non-superuser roles are used for defense in depth).
- [ ] Verify `set_config('app.current_user_id', ...)` runs inside `get_current_user` and resets cleanly at transaction boundaries under connection pooling (`pool_pre_ping=True`, transaction-scoped `set_config(..., true)`).
- [ ] Configure automated daily PostgreSQL snapshots and test point-in-time restoration.

## 2. Private Object Storage (Amazon S3 / Cloudflare R2 / Supabase Storage)
- [ ] Provision a private bucket with **Block All Public Access** enabled.
- [ ] Replace or extend `PrivateStorageService` (`backend/services/storage_service.py`) to stream bytes to/from the S3/R2/Supabase Storage SDK instead of container-local `backend/storage/private/`.
- [ ] Ensure uploaded PDFs are accessed strictly via short-lived pre-signed URLs (`<= 300s`) after backend ownership verification.
- [ ] Configure bucket lifecycle rules and versioning for disaster recovery.

## 3. Vector Database Persistence
- [ ] Replace local filesystem ChromaDB (`rag-chatbot/chroma_db`) with either:
  - **pgvector** inside the managed PostgreSQL database (single transactional backup + tenant filtering), or
  - a dedicated persistent **ChromaDB server** mounted on durable block storage.
- [ ] Never run horizontal replicas sharing an uncoordinated local SQLite/Chroma directory.
- [ ] Verify tenant-scoped filtering (`owner_id`, `workspace_id`) on every query and single-document deletion.

## 4. Transactional Email (SMTP / Resend / SendGrid / Supabase Auth)
- [ ] Configure an outbound SMTP or transactional email provider for:
  - Email verification links (`/api/v1/auth/verify-email`)
  - Password recovery links (`/api/v1/auth/forgot-password`)
- [ ] Set `APP_ENV=production` so `dev_verification_token` and `dev_reset_token` are **never** returned in HTTP responses.

## 5. Secrets & Environment Variables
### Backend (`backend/.env` or Host Secrets Manager)
- [ ] `APP_ENV=production`
- [ ] `DATABASE_URL=postgresql://...`
- [ ] `JWT_SECRET_KEY=<64-char cryptographically random secret>`
- [ ] `ACCESS_TOKEN_EXPIRE_MINUTES=60`
- [ ] `REFRESH_TOKEN_EXPIRE_DAYS=7`
- [ ] `SIGNED_URL_EXPIRE_SECONDS=300`
- [ ] `GROQ_API_KEY=<server-side Groq API key>`
- [ ] `GROQ_MODEL=openai/gpt-oss-120b`
- [ ] `CORS_ORIGINS=https://app.yourdomain.com` (never `*` in production)
- [ ] `MAX_UPLOAD_BYTES=26214400`

### Frontend (`frontend/.env.production` or Vercel Environment Variables)
- [ ] `NEXT_PUBLIC_API_URL=https://api.yourdomain.com/api/v1`

## 6. Hosting, HTTPS & Observability
- [ ] **Frontend Hosting**: Deploy `frontend/` to Vercel (or containerized Next.js via `frontend/Dockerfile`) over HTTPS.
- [ ] **Backend Hosting**: Deploy `backend/` via `backend/Dockerfile` on Render / Railway / Fly.io / ECS with persistent workers for long PDF jobs.
- [ ] **TLS / HTTPS**: Enforce HTTPS redirect and HSTS headers at the reverse proxy / CDN edge.
- [ ] **Health Checks**: Monitor `GET /api/v1/health` (`status === "healthy"` requires DB, Vector Store, Storage, and Groq key all passing).
- [ ] **Monitoring & Backups**: Configure error tracking (e.g., Sentry) without logging raw PDF contents or JWTs, and schedule `scripts/backup_data.py` or cloud-native snapshots.

## 7. Pre-Release Security & AI Quality Gate
- [ ] Run `python -m unittest backend.tests.test_platform_api -v` against staging PostgreSQL.
- [ ] Run `python -m unittest backend.tests.test_rag_eval -v` after any prompt, chunking, or model change.
- [ ] Run live browser E2E checks across desktop and mobile viewports with zero console/5xx errors.
- [ ] Verify two-account PostgreSQL RLS isolation under concurrent pooled connections.
