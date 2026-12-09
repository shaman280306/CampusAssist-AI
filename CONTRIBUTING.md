# Contributing to CampusAssist AI

Thank you for contributing to **CampusAssist AI — The University Intelligence OS**. Please follow the workflow and safety guidelines below so commits remain reliable, privacy-safe, and easy to review.

---

## Repository Conventions

- **Default / Production Branch**: `main`
- **Stabilization Branch**: `stabilization/campusassist-v2-verified`
- **Legacy Preservation**: The original single-user Streamlit OS in `rag-chatbot/` and root `app.py` launcher must remain functional. Never delete or overwrite `rag-chatbot/chroma_db/` or alter the legacy `langchain` collection.

---

## Privacy & Secret Hygiene (Mandatory)

Pull requests must **never** contain:
- `.env`, `.env.local`, `.env.*` (only sanitized `*.env.example` templates are tracked)
- `.jwt_secret`, private keys (`*.pem`, `*.key`), API keys, passwords, or JWT tokens
- SQLite databases (`*.db`, `*.sqlite`), ChromaDB runtime files (`chroma_db/`), or uploaded user documents (`backend/storage/`)
- Personal local filesystem paths (such as `C:\Users\<username>\...`) or private email addresses in source files or tests

Verify `.gitignore` compliance before staging:
```powershell
git status -uall
git diff --cached
```

---

## Development & Verification Checklist

Before proposing changes:

1. **Create a focused feature/fix branch** off `main` (never force-push or rewrite shared history).
2. **Run Backend Tests** *(commands use Windows PowerShell venv syntax; adjust to `python -m unittest ...` inside an activated venv on macOS/Linux)*:
   ```powershell
   .\rag-chatbot\venv\Scripts\python.exe -m unittest backend.tests.test_platform_api backend.tests.test_rag_eval backend.tests.test_real_pdf_e2e -v
   ```
   To include real-PDF end-to-end checks locally, set `TEST_PDF_EXP6` and `TEST_PDF_EXP8` in your shell session only.
3. **Run Legacy Streamlit Suite** *(when touching shared RAG/ingestion/Chroma paths; legacy Streamlit reads `rag-chatbot/.env`)*:
   ```powershell
   .\rag-chatbot\venv\Scripts\python.exe test_campusassist_os.py
   ```
4. **Run Frontend Checks** *(when modifying `frontend/`)*:
   ```powershell
   cd frontend
   npm run lint
   npx tsc --noEmit
   npm run build
   ```
5. **Document Limitations Honestly**: Clearly separate locally verified behavior from features requiring cloud credentials or external services.
