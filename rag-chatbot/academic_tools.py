import os
import sys
import json
import re

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from rag_chain import _EMBEDDINGS, get_groq_api_key, get_groq_model_name, CHROMA_DIR
from langchain_groq import ChatGroq
import chromadb

DATA_DIR = os.path.join(SCRIPT_DIR, "data")
RESEARCH_FILE = os.path.join(DATA_DIR, "research_sessions.json")


def ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)


def get_tool_llm(temperature: float = 0.2):
    """Initializes LLM for academic tools with secure credentials."""
    api_key = get_groq_api_key()
    model_name = get_groq_model_name()
    try:
        return ChatGroq(model=model_name, temperature=temperature, groq_api_key=api_key)
    except Exception:
        return ChatGroq(model="openai/gpt-oss-120b", temperature=temperature, groq_api_key=api_key)


def get_document_context(filename: str = None, max_chunks: int = 8) -> str:
    """
    Retrieves grounded text chunks from ChromaDB.
    If filename is given, filters specifically for chunks from that document.
    """
    try:
        client = chromadb.PersistentClient(path=CHROMA_DIR)
        col = client.get_collection("langchain")

        where_filter = {"source": filename} if filename and filename != "All Documents" else None

        if where_filter:
            res = col.get(where=where_filter, limit=max_chunks)
        else:
            res = col.get(limit=max_chunks)

        documents = res.get("documents", [])
        metadatas = res.get("metadatas", [])
        if not documents:
            return ""

        chunks_with_pages = []
        for doc_text, meta in zip(documents[:max_chunks], metadatas[:max_chunks]):
            src = os.path.basename(meta.get("source", "Campus Document"))
            page = meta.get("page", 0)
            page_num = page + 1 if isinstance(page, int) else page
            chunks_with_pages.append(f"[Source: {src} | Page: {page_num}]\n{doc_text}")

        return "\n\n---\n\n".join(chunks_with_pages)
    except Exception as e:
        print(f"[AcademicTools] Context retrieval error: {e}")
        return ""


# ── StudyForge 1: Intelligent PDF Summarizer ─────────────
def generate_document_summary(filename: str = None, summary_type: str = "detailed") -> str:
    """Generates structured summaries preserving source terminology."""
    context = get_document_context(filename=filename, max_chunks=10)
    if not context:
        return "⚠️ No document text found in the vector database to summarize. Please ensure documents are indexed."

    llm = get_tool_llm(temperature=0.2)
    doc_label = f"'{filename}'" if filename and filename != "All Documents" else "the uploaded campus documents"

    type_instructions = {
        "short": "Provide a concise 1-page executive brief covering only the core regulations/concepts.",
        "detailed": "Provide an in-depth, thorough breakdown with detailed sub-sections and explanations.",
        "section_wise": "Structure the summary explicitly by chapter/module/section numbers found in the text.",
        "definitions_formulas": "Focus strictly on extracting key definitions, mathematical formulas, algorithms, and strict rules."
    }.get(summary_type, "Provide a comprehensive academic breakdown.")

    prompt = f"""You are CampusAssist AI — an academic summarization specialist.
Analyze the following verified context from {doc_label} and generate a structured summary.
Focus: {type_instructions}

Preserve the exact terminology, course codes, and section numbers from the document.
Structure:
### 📌 Executive Overview
(High-level summary of the document's purpose, scope, and target audience.)

### 📑 Structural Modules / Section Breakdown
(Bullet points covering the main modules, sections, regulations, or syllabus topics present.)

### 💡 Core Academic Concepts, Definitions & Formulas
(Key rules, formulas, definitions, passing marks, or important guidelines.)

### 🎯 Key Action Items for Students
(Actionable takeaways students must adhere to.)

Document Context:
{context}
"""
    response = llm.invoke(prompt)
    return response.content


# ── StudyForge 2: Structured Notes Generator ─────────────
def generate_study_notes(filename: str = None, notes_format: str = "exam_oriented") -> str:
    """Generates revision, exam-oriented, or viva notes."""
    context = get_document_context(filename=filename, max_chunks=8)
    if not context:
        return "⚠️ No document text found for notes generation."

    llm = get_tool_llm(temperature=0.2)
    doc_label = f"'{filename}'" if filename and filename != "All Documents" else "uploaded documents"

    format_desc = {
        "quick_revision": "High-yield bullet points, quick-recall facts, and memory aids.",
        "exam_oriented": "Structured 5-mark and 10-mark potential questions with model answer outlines.",
        "formula_algorithm": "Mathematical formulas, algorithmic steps, flow of logic, and step-by-step procedures.",
        "viva_prep": "Common oral exam questions with concise 1-sentence answers and underlying technical logic."
    }.get(notes_format, "Comprehensive student study notes.")

    prompt = f"""You are an expert university academic mentor for CampusAssist AI.
Generate structured study notes based strictly on the context from {doc_label}.
Format Style: {format_desc}

Notes Context:
{context}
"""
    response = llm.invoke(prompt)
    return response.content


# ── StudyForge 3: Intelligent MCQ Generator ──────────────
def generate_mcq_quiz(filename: str = None, count: int = 5, difficulty: str = "Medium") -> list:
    """
    Generates structured MCQs with 4 options, correct answer, explanation,
    and page reference in structured JSON for interactive mock test execution.
    """
    context = get_document_context(filename=filename, max_chunks=8)
    if not context:
        return []

    llm = get_tool_llm(temperature=0.3)
    doc_label = f"'{filename}'" if filename and filename != "All Documents" else "uploaded documents"

    prompt = f"""You are an examination question architect for CampusAssist AI.
Based strictly on the following context from {doc_label}, formulate exactly {count} {difficulty} difficulty Multiple Choice Questions for university students.

Return ONLY a valid JSON array of objects with the following schema:
[
  {{
    "question": "Question text",
    "options": ["Option A text", "Option B text", "Option C text", "Option D text"],
    "answer_index": 0,
    "correct_option": "Option A text",
    "explanation": "Detailed academic rationale based on the context",
    "page_ref": "Page number if known, or 1"
  }}
]

Context:
{context}
"""
    try:
        response = llm.invoke(prompt)
        content = response.content.strip()
        if content.startswith("```"):
            content = re.sub(r"^```[a-zA-Z]*\n", "", content)
            content = re.sub(r"```$", "", content).strip()
        data = json.loads(content)
        return data if isinstance(data, list) else []
    except Exception as e:
        print(f"[AcademicTools] MCQ generation parsing error: {e}")
        return []


# ── StudyForge 4: Flashcard Deck Generator ───────────────
def generate_flashcard_deck(filename: str = None, count: int = 6) -> list:
    """Generates quick-recall flashcards (term + definition) from context."""
    context = get_document_context(filename=filename, max_chunks=8)
    if not context:
        return []

    llm = get_tool_llm(temperature=0.2)
    prompt = f"""You are a flashcard generator for CampusAssist AI.
Extract {count} high-yield academic concepts, formulas, or regulations from the context below.

Return ONLY a valid JSON array of objects:
[
  {{
    "term": "Concept or Term name",
    "definition": "Clear, concise definition or rule (1-2 sentences)",
    "page": 1
  }}
]

Context:
{context}
"""
    try:
        response = llm.invoke(prompt)
        content = response.content.strip()
        if content.startswith("```"):
            content = re.sub(r"^```[a-zA-Z]*\n", "", content)
            content = re.sub(r"```$", "", content).strip()
        cards = json.loads(content)
        return cards if isinstance(cards, list) else []
    except Exception:
        return []


# ── StudyForge 5: Viva Voce Mode ─────────────────────────
def generate_viva_preparation(filename: str = None) -> str:
    """Generates oral exam questions classified into Basic, Intermediate, Advanced, and Tricky."""
    context = get_document_context(filename=filename, max_chunks=8)
    if not context:
        return "⚠️ No document text found for viva preparation."

    llm = get_tool_llm(temperature=0.3)
    prompt = f"""You are a university viva voce examiner for CampusAssist AI.
Based strictly on the context below, formulate a complete viva voce preparation guide:

### 🟢 Level 1: Fundamental Concept Questions (3 Questions + Model Answers)
### 🟡 Level 2: Intermediate Implementation & Mechanism Questions (3 Questions + Model Answers)
### 🔴 Level 3: Advanced Theoretical & Edge-Case Questions (2 Questions + Model Answers)
### ⚡ Tricky Examiner Questions (2 Questions to test deep comprehension + Model Answers)

Context:
{context}
"""
    response = llm.invoke(prompt)
    return response.content


# ── ResearchPilot 1: Multi-Document Comparison ───────────
def compare_multiple_documents(doc1: str, doc2: str) -> str:
    """Performs deep comparative analysis between two uploaded documents."""
    context1 = get_document_context(filename=doc1, max_chunks=6)
    context2 = get_document_context(filename=doc2, max_chunks=6)

    if not context1 or not context2:
        return "⚠️ Context for one or both selected documents is unavailable. Please ensure both are indexed."

    llm = get_tool_llm(temperature=0.2)
    prompt = f"""You are an academic research comparative analyst for CampusAssist AI.
Compare the following two university documents based on their verified context:

Document 1: '{doc1}'
Context 1:
{context1}

---
Document 2: '{doc2}'
Context 2:
{context2}

Generate a thorough comparative evaluation structured as:
### 📊 Comparative Analysis Matrix
| Evaluation Dimension | '{doc1}' | '{doc2}' |
| :--- | :--- | :--- |
| **Primary Scope & Objective** | ... | ... |
| **Methodology / Regulatory Approach** | ... | ... |
| **Key Policies / Core Topics** | ... | ... |
| **Strict Requirements & Passing Criteria** | ... | ... |
| **Limitations & Exceptions** | ... | ... |

### 🔍 Key Similarities
(Detailed bullet points with citations.)

### ⚖️ Critical Differences & Divergences
(Detailed bullet points highlighting operational or theoretical divergences.)

### 🎓 Academic Synthesis & Recommendations
(Advice for students navigating both documents.)
"""
    response = llm.invoke(prompt)
    return response.content


# ── ResearchPilot 2: Research Evidence Table ─────────────
def generate_research_evidence_table(filename: str = None) -> str:
    """Extracts a structured evidence table with objectives, methodologies, findings, and page citations."""
    context = get_document_context(filename=filename, max_chunks=8)
    if not context:
        return "⚠️ No context available for research evidence table."

    llm = get_tool_llm(temperature=0.1)
    prompt = f"""You are a research synthesis assistant for CampusAssist AI.
Analyze the context below and construct a rigorous Research Evidence Table:

Format as a markdown table:
| Topic / Section | Objective / Regulatory Goal | Methodology / Approach | Key Findings / Provisions | Limitations / Constraints | Page Citation |
| :--- | :--- | :--- | :--- | :--- | :--- |

Followed by a concise **Academic Synthesis** paragraph.

Context:
{context}
"""
    response = llm.invoke(prompt)
    return response.content


# ── ResearchPilot 3: Research Session Persistence ────────
def load_research_sessions() -> list:
    ensure_data_dir()
    if os.path.exists(RESEARCH_FILE):
        try:
            with open(RESEARCH_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def save_research_session(title: str, docs: list, analysis_text: str, notes: str = ""):
    ensure_data_dir()
    sessions = load_research_sessions()
    entry = {
        "id": f"res_{len(sessions)+1}",
        "title": title.strip(),
        "documents": docs,
        "analysis": analysis_text,
        "notes": notes,
        "created_at": import_datetime_now()
    }
    sessions.insert(0, entry)
    try:
        with open(RESEARCH_FILE, "w", encoding="utf-8") as f:
            json.dump(sessions, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[AcademicTools] Error saving research session: {e}")


def import_datetime_now():
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ── Study Mentor: Concept Explainer ──────────────────────
def explain_concept_in_depth(concept: str, filename: str = None) -> str:
    """Explains an academic concept with plain language and campus examples."""
    context = get_document_context(filename=filename, max_chunks=6)
    llm = get_tool_llm(temperature=0.3)

    context_prompt = f"Context from uploaded materials:\n{context}\n\n" if context else ""

    prompt = f"""You are CampusAssist AI — an empathetic, expert university study mentor.
Explain the following academic concept or regulation clearly for a university student:
Concept: "{concept}"

{context_prompt}
Structure your response:
### 💡 Plain-Language Summary
(Explain it simply as if mentoring a second-year student. Avoid heavy jargon without immediate definition.)

### ⚙️ How It Works / Key Mechanisms
(Step-by-step breakdown or regulatory rules.)

### 🏫 Real-World Campus Example
(A concrete university/student scenario illustrating this concept.)

### 🎯 Pro Study Tip
(A piece of practical advice to remember or master this topic.)
"""
    response = llm.invoke(prompt)
    return response.content
