# CampusAssist AI — Your Intelligent University Companion

[![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.32+-red?logo=streamlit)](https://streamlit.io/)
[![LangChain](https://img.shields.io/badge/LangChain-0.1+-green)](https://www.langchain.com/)
[![Groq](https://img.shields.io/badge/Groq-Ultra_Fast_Inference-orange)](https://groq.com/)
[![ChromaDB](https://img.shields.io/badge/VectorDB-ChromaDB-purple)](https://www.trychroma.com/)
[![License](https://img.shields.io/badge/License-MIT-lightgrey)](LICENSE)

**CampusAssist AI** is a production-grade, enterprise-ready academic AI companion and document intelligence platform. Built on an advanced Retrieval-Augmented Generation (RAG) architecture with multi-stage reranking, it empowers students, researchers, faculty, and academic administrators to upload official university documents—including course syllabi, academic regulations, examination guidelines, student handbooks, campus notices, and placement guidelines—and receive instant, verified answers with full page-level source transparency.

---

## 🏛️ Comprehensive Feature Suite

### 1. Document Management System (Campus Document Hub)
- **Multi-PDF Uploading & Indexing:** Batch upload and process university documents into ChromaDB.
- **Persistent Document Registry:** Automatically tracks filenames, page counts, chunk distributions, file sizes, and indexing timestamps across application restarts.
- **Safe Granular Document Deletion:** Remove individual documents and purge their associated vectors from ChromaDB without wiping or disturbing other indexed materials.
- **Duplicate Prevention:** Automatically flags and prevents redundant re-indexing of previously processed files.
- **Robust Ingestion Pipeline:** Gracefully handles corrupted, 0-byte, password-protected, or unextractable scanned PDFs.

### 2. Advanced RAG & Source Transparency
- **Dense Embedding Generation:** SentenceTransformers `all-MiniLM-L6-v2` generates high-dimensional embeddings for dense vector representation.
- **Two-Stage Precision Retrieval:**
  1. *First-stage MMR (Maximal Marginal Relevance)* vector search optimizes for both query relevance and topical diversity.
  2. *Second-stage Cross-Encoder Reranker* (`BAAI/bge-reranker-base`) scores and ranks top-scoring chunks for maximum accuracy.
- **Transparent Source Attribution:** Every response includes verifiable citations displaying original PDF filename, page number, and text excerpt.
- **Dual Answering Modes:**
  - **Smart Mode:** Combines document context with general academic guidance when appropriate, explicitly labeling non-official explanations.
  - **Strict Mode:** Constrains answers exclusively to the uploaded documents—strictly refusing to invent or speculate on institutional rules.

### 3. Conversation Management & History
- **New Chat Session:** Start fresh academic consultations with one click.
- **Auto-Generated Inquiries:** Automatically generates session titles based on the student's initial question.
- **Persistent Conversation History:** Browse, resume, or delete past academic consultation sessions stored locally.
- **Dynamic Suggested Follow-ups:** Proactively suggests relevant follow-up questions tailored to student inquiries (attendance rules, grading, syllabus prerequisites, exam procedures).
- **Official Transcript Export:** Download complete consultation sessions formatted as timestamped plain text (`.txt`).

### 4. Academic Intelligence Dashboard
- **Live Knowledge Analytics:** Displays total indexed documents, total pages, vector chunks, and total questions asked.
- **Recent Activity Tracking:** Summarizes recently indexed materials and active conversation sessions.
- **Authentic Data Only:** All metrics reflect live, calculated application data from ChromaDB and session registries.

### 5. Smart Academic Study & Exam Preparation Tools
- 📑 **Document Summarizer:** Synthesizes executive summaries, module breakdowns, core academic regulations, and actionable takeaways.
- 🎯 **Exam Preparation Assistant:** Generates self-assessment practice material based strictly on uploaded documents:
  - 5 High-Yield MCQs with Answer Keys and Academic Rationales.
  - Short-Answer Conceptual and Long Analytical Questions.
  - Quick-Recall Flashcard & Revision Sheets.
  - *Clearly stamped as AI-generated practice material to distinguish from official university examinations.*
- 🔍 **Key Information Extractor:** Formats structured tables of critical academic dates, subject prerequisites, and attendance/passing eligibility.
- 💡 **Study Mentor & Concept Explainer:** Translates complex regulations and theoretical concepts into plain language with campus scenarios.

---

## 🏗️ Technical Architecture & Pipeline

```
                                  [ Campus Document Upload ]
                                              │
                                              ▼
                             [ PyPDFLoader Text & Page Extraction ]
                                              │
                                              ▼
                        [ RecursiveCharacterTextSplitter (800 / 150) ]
                                              │
                                              ▼
                       [ HuggingFace Embeddings (all-MiniLM-L6-v2) ]
                                              │
                                              ▼
                               [ Persistent ChromaDB Storage ]
                                              │
────────────────────────────────────────────────────────────────────────────────────────
                                     [ Student Query ]
                                              │
                       ┌──────────────────────┴──────────────────────┐
                       ▼                                             ▼
             [ Query Classifier ]                    [ History-Aware Rewriter ]
        (Summarize, Compare, etc.)                    (Reformulates with Chat History)
                       │                                             │
                       │                                             ▼
                       │                                 [ ChromaDB MMR Retriever ]
                       │                                             │
                       │                                             ▼
                       │                              [ BGE Cross-Encoder Reranker ]
                       │                                   (Top Ranked Chunks)
                       │                                             │
                       └──────────────────────┬──────────────────────┘
                                              ▼
                         [ Groq LLM Generation & Token Streaming ]
                               (openai/gpt-oss-120b)
                                              │
                                              ▼
                   [ Structured Academic Answer + Verified Citations ]
```

---

## 📁 Project Structure

```
CampusAssist_AI/
├── app.py                      # Root launcher script
├── requirements.txt            # Frozen Python dependencies
├── .env.example                # Environment configuration template
├── README.md                   # Main project documentation
├── test_campusassist.py        # Automated test verification suite
└── rag-chatbot/
    ├── app.py                  # Streamlit academic interface & multi-view navigation
    ├── ingest.py               # Document processing, chunking & ChromaDB indexing
    ├── rag_chain.py            # RAG pipeline, history-aware rewriter, BGE reranker
    ├── document_manager.py     # Document library, metadata registry & vector deletion
    ├── conversation_manager.py # Chat sessions, persistence, follow-ups & export
    ├── academic_tools.py       # Summarizer, exam prep generator, info extractor
    ├── requirements.txt        # Sub-module dependency manifest
    ├── .env.example            # Sub-module environment template
    ├── .gitignore              # Exclusion rules (secrets, venv, databases)
    ├── chroma_db/              # ChromaDB vector database directory
    └── data/                   # Local registries (documents_meta, conversations)
```

---

## 🚀 Installation & Execution

### 1. Prerequisites
- Python 3.10 or 3.11.
- A free Groq API key from [console.groq.com](https://console.groq.com).

### 2. Environment Setup
```bash
# Navigate to project folder
cd rag-chatbot

# Activate virtual environment
# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# macOS / Linux:
source venv/bin/activate

# Install dependencies (if not already installed)
pip install -r requirements.txt
```

### 3. Configure API Credentials
Create a `.env` file in the project folder:
```env
GROQ_API_KEY=your_actual_groq_api_key_here

# Optional: Override the Groq model (defaults to openai/gpt-oss-120b)
GROQ_MODEL=openai/gpt-oss-120b
```

### 4. Launch CampusAssist AI
Run the Streamlit application:
```bash
streamlit run app.py
```
Open your browser at `http://localhost:8501`.

---

## 🔒 Security & Reliability Guarantee

1. **Zero Secret Leakage:** `GROQ_API_KEY` is loaded exclusively through `python-dotenv` and is never logged, printed, or rendered in UI deltas.
2. **Git Exclusion:** `.env`, local chat histories (`data/`), and ChromaDB persistent storage directories are excluded via `.gitignore`.
3. **Safe Vector Purging:** Removing a document deletes only its corresponding vector chunks, keeping other indexed materials intact.
4. **Offline Resilience:** Document metadata and conversation histories persist locally without relying on external cloud databases.

---

## 📄 License
This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
