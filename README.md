# CampusAssist AI — The University Intelligence OS

[![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.32+-red?logo=streamlit)](https://streamlit.io/)
[![LangChain](https://img.shields.io/badge/LangChain-0.1+-green)](https://www.langchain.com/)
[![Groq](https://img.shields.io/badge/Groq-Ultra_Fast_Inference-orange)](https://groq.com/)
[![ChromaDB](https://img.shields.io/badge/VectorDB-ChromaDB-purple)](https://www.trychroma.com/)
[![License](https://img.shields.io/badge/License-MIT-lightgrey)](LICENSE)

> **"One Intelligence. Every Academic Possibility."**  
> *Your Knowledge. Your Learning. Your Academic Universe.*

---

## 🏛️ Executive Product Overview

**CampusAssist AI** is a next-generation University Intelligence Operating System that transforms institutional documents—curriculum maps, academic regulations, examination guidelines, student handbooks, and placement notices—into an active, interconnected knowledge environment.

Engineered with a **two-stage precision retrieval pipeline (ChromaDB MMR + BAAI BGE Cross-Encoder Reranker)** and powered by **Groq high-speed LLM inference (`openai/gpt-oss-120b`)**, CampusAssist AI bridges the gap between institutional compliance, active learning, and student success.

---

## 🌌 The 10 Core Intelligence Modules

### 1. ⚡ Campus Command Centre
The central academic flight deck. Provides real-time metrics (verified documents, total pages, vector chunks, inquiries, workspaces, and generated study assets), recent consultation activity, and an interactive **Natural Language AI Command Bar** that classifies and routes student objectives directly into target modules.

### 2. 🧠 CampusMind: The Knowledge Universe
A semantic document discovery engine. Allows natural language semantic search across the entire ChromaDB vector store, returning exact matching passages with similarity scores. Organizes documents into academic collections (*Academic Regulations, Course Syllabi, Lab Manuals, Examination Guidelines*).

### 3. 💬 AI Assistant & Evidence Intelligence
Document-grounded question answering with three distinct evidence tiers:
- `[DOCUMENT VERIFIED]`: Factual assertions directly citing uploaded documents with original PDF filenames and page numbers.
- `[GENERAL ACADEMIC GUIDANCE]`: Clearly labeled non-official guidance when Smart Mode provides general academic explanations.
- `[INSUFFICIENT DOCUMENT EVIDENCE]`: Explicit disclaimer when information is absent, preventing hallucinations.
- Features real-time token streaming, query categorization, dynamic follow-up suggestions, and transcript export.

### 4. 📚 Document Library & Management Hub
Manages institutional documentation with SHA-256 content deduplication, automatic metadata synchronization, collection tagging, and safe granular vector deletion (purging an individual document's vectors without disturbing the rest of the database).

### 5. 🛠️ StudyForge AI: The Academic Learning Studio
Transforms passive documents into active learning material:
- **Intelligent PDF Summarizer**: Executive briefs, in-depth breakdowns, section/module summaries, and key formula extractions.
- **Structured Notes Generator**: Exam-oriented outlines, quick-revision bullet points, formula sheets, and viva notes with one-click `.txt` downloads.
- **Intelligent MCQ Generator & Mock Exam**: Customizable question count and difficulty (*Easy, Medium, Difficult*), complete with a mock test runner, automated scoring, and academic explanations.
- **Interactive Flashcards Deck**: Generates and locally persists definition/formula flip-cards.
- **Viva Voce Mode**: Tiered oral examination preparation (*Fundamental, Intermediate, Advanced, and Tricky Examiner Questions*).

### 6. 🔬 ResearchPilot: AI Research Workspace
An academic research workspace designed for complex comparative analysis:
- **Multi-Document Comparative Evaluation**: Select any two indexed documents to produce a structured comparative evaluation matrix (*Scope, Regulatory Approaches, Key Provisions, Limitations, Divergences*).
- **Research Evidence Matrix**: Extracts research objectives, methodologies, findings, and page citations into clean markdown tables.
- **Research Session Saver**: Persists research inquiries, document sets, and comparative analyses locally.

### 7. 📡 Academic Radar: Deadline & Event Intelligence
Scans uploaded documents to identify critical dates, examination schedules, assignment deadlines, and condonation submission windows:
- **Verification Workflow**: Students review identified dates and choose to **Confirm**, **Edit**, or **Reject** them.
- **Chronological Academic Timeline**: Visual timeline of confirmed deadlines.
- **Standard iCalendar (`.ics`) Export**: One-click download compatible with Google Calendar, Apple Calendar, and Microsoft Outlook.

### 8. 🕸️ Knowledge Graph Visualizer
Extracts entities (*Documents, Subjects, Core Concepts, Regulations*) and their semantic relationships (*governed_by, part_of, explains, requires, relates_to*). Renders an interactive HTML5 Vis.js network canvas featuring physics simulation, pan, zoom, node selection, and an entity detail inspector.

### 9. 🗂️ Memory Workspace: Context Isolation
Allows students to create isolated workspaces (e.g. *"Semester 6"*, *"Soft Computing"*, *"Exam Ordinances"*). Documents and study materials assigned to a workspace remain contextually isolated.

### 10. 🎯 Student Productivity Studio
Personal student productivity suite:
- **Markdown Notes Manager**: Write, organize, and filter personal study notes.
- **Revision Planner**: Track revision goals with target completion dates and checkboxes.
- **Pomodoro Focus Timer**: Deep-focus study timer intervals (25-min study / 5-min break).

---

## 🏗️ Technical Architecture & Precision RAG Pipeline

```
                                [ University PDF Documents ]
                                             │
                                             ▼
                             [ PyPDFLoader Text & Page Parser ]
                                             │
                                             ▼
                        [ RecursiveCharacterTextSplitter (800 / 150) ]
                                             │
                                             ▼
                       [ HuggingFace Embeddings (all-MiniLM-L6-v2) ]
                                             │
                                             ▼
                         [ Persistent ChromaDB Vector Storage ]
                                             │
───────────────────────────────────────────────────────────────────────────────────────
                                    [ Student Query ]
                                             │
                      ┌──────────────────────┴──────────────────────┐
                      ▼                                             ▼
            [ Query Classifier ]                    [ History-Aware Rewriter ]
       (Compare, Summarize, etc.)                  (Contextualize Follow-Ups)
                      │                                             │
                      │                                             ▼
                      │                                 [ ChromaDB MMR Retriever ]
                      │                                    (fetch_k=40, k=20)
                      │                                             │
                      │                                             ▼
                      │                              [ BGE Cross-Encoder Reranker ]
                      │                                 (BAAI/bge-reranker-base)
                      │                                             │
                      └──────────────────────┬──────────────────────┘
                                             ▼
                          [ Groq LLM Generation & Token Streaming ]
                                    (openai/gpt-oss-120b)
                                             │
                                             ▼
                     [ Structured Academic Answer + Evidence Badges ]
                     [ Transparent Document & Page-Level Citations ]
```

---

## 🎨 Visual Identity: Midnight Intelligence Interface

The interface is engineered with a bespoke aesthetic designed for focus and modern AI SaaS elegance:
- **Primary Background:** `#080D19` (Deep Obsidian)
- **Secondary Background:** `#0D1526` (Midnight Navy)
- **Elevated Surfaces:** `#111C30` and `#17243A` with subtle glassmorphic transparency
- **Accents:** `#4F8CFF` (Electric Blue) & `#21D4FD` (Cyber Cyan)
- **Highlights:** `#8B9CFF` (Indigo Glow)
- **Typography:** Inter, Manrope, and JetBrains Mono
- **Theme Switcher:** Includes both **Midnight Intelligence (Dark)** and **Academic Light** modes.

---

## 📁 Repository Structure

```
CampusAssist_AI/
├── app.py                      # Root application launcher
├── requirements.txt            # Frozen dependency manifest
├── .env.example                # Environment variables template
├── README.md                   # Master product documentation
├── test_campusassist_os.py     # 9-point OS automated test suite
└── rag-chatbot/
    ├── app.py                  # Master Streamlit OS controller
    ├── styles.py               # Midnight Intelligence design system (CSS)
    ├── ingest.py               # Multi-PDF parser with SHA-256 hashing
    ├── rag_chain.py            # RAG pipeline with BGE reranking & evidence tags
    ├── document_manager.py     # Collections, registry & granular vector deletion
    ├── academic_tools.py       # StudyForge & ResearchPilot implementations
    ├── academic_radar.py       # Deadline extraction & standard .ics exporter
    ├── knowledge_graph.py      # Entity extraction & Vis.js network visualizer
    ├── workspace_manager.py    # Memory workspaces, notes, planner & flashcards
    ├── command_center.py       # Natural language intent classification engine
    ├── conversation_manager.py # Chat persistence, auto-titles & suggested follow-ups
    ├── chroma_db/              # Persistent ChromaDB vector database
    └── data/                   # Local JSON data registries
```

---

## 🚀 Quickstart & Execution

### 1. Prerequisites
- Python 3.10 or 3.11.
- Free Groq API Key from [console.groq.com](https://console.groq.com).

### 2. Environment Configuration
Create a `.env` file in `rag-chatbot/`:
```env
GROQ_API_KEY=your_actual_groq_api_key_here

# Optional: Override default Groq model (defaults to openai/gpt-oss-120b)
GROQ_MODEL=openai/gpt-oss-120b
```

### 3. Launch the Platform
You can run the application directly from the project root or from `rag-chatbot/`:

```bash
# From workspace root:
streamlit run app.py

# Or from rag-chatbot/:
cd rag-chatbot
streamlit run app.py
```

The platform opens automatically in your browser at `http://localhost:8501`.

---

## 🔒 Security & Academic Integrity

- **Zero API Key Leakage:** Keys are loaded strictly through `python-dotenv`.
- **Zero Hallucination Tolerance:** Strict Mode refuses speculation; Smart Mode explicitly labels non-official guidance.
- **Local Data Isolation:** Workspaces, notes, and study decks remain local in `data/` and are excluded from version control via `.gitignore`.
- **Safe Vector Purging:** Removing a document removes only its chunk IDs from ChromaDB.

---

## 📄 License
MIT License — see [LICENSE](LICENSE) for details.
