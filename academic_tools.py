import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from rag_chain import _EMBEDDINGS, get_groq_api_key, get_groq_model_name, CHROMA_DIR
from langchain_groq import ChatGroq
from langchain_community.vectorstores import Chroma
import chromadb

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
        if not documents:
            return ""
        return "\n\n---\n\n".join(documents[:max_chunks])
    except Exception as e:
        print(f"[AcademicTools] Context retrieval error: {e}")
        return ""


# ── Feature A: Document Summarizer ───────────────────────
def generate_document_summary(filename: str = None) -> str:
    """Generates an executive, section-wise, and conceptual summary of campus material."""
    context = get_document_context(filename=filename, max_chunks=10)
    if not context:
        return "⚠️ No document text found in the vector database to summarize. Please ensure documents are uploaded."

    llm = get_tool_llm(temperature=0.2)
    doc_label = f"'{filename}'" if filename and filename != "All Documents" else "the uploaded campus documents"

    prompt = f"""You are CampusAssist AI — an academic summarization specialist.
Analyze the following context from {doc_label} and generate a structured, professional academic summary:

Structure the response as:
### 📌 Executive Overview
(A clear, comprehensive 2-3 sentence overview of the document's purpose, scope, and target audience.)

### 📑 Key Modules & Section Breakdown
(Bullet points covering the main modules, sections, regulations, or syllabus topics present in the document.)

### 💡 Core Academic Concepts & Policies
(Key rules, formulas, definitions, passing marks, or important guidelines students need to know.)

### 🎯 Key Takeaways for Students
(3-4 high-impact action items or summary points.)

Document Context:
{context}
"""
    response = llm.invoke(prompt)
    return response.content


# ── Feature B: Exam Preparation Assistant ─────────────────
def generate_exam_preparation(filename: str = None, prep_type: str = "mcq") -> str:
    """
    Generates practice questions, revision flashcards, or MCQs with answer keys.
    Clearly stamps all material as AI-generated practice.
    """
    context = get_document_context(filename=filename, max_chunks=8)
    if not context:
        return "⚠️ No study content found in the vector database. Please upload a syllabus or study document first."

    llm = get_tool_llm(temperature=0.3)
    doc_label = f"'{filename}'" if filename and filename != "All Documents" else "uploaded study materials"

    disclaimer = (
        "> ⚠️ **Academic Notice:** The following practice questions are AI-generated based on "
        f"verified excerpts from {doc_label}. These are designed for self-assessment and revision, "
        "not official university examination papers.\n\n"
    )

    if prep_type == "mcq":
        prompt = f"""You are an academic examination specialist for CampusAssist AI.
Based strictly on the following study context from {doc_label}, create 5 high-yield Multiple Choice Questions (MCQs) for student revision.

For EACH question, follow this exact structure:
**Q[Number]: [Question Text]**
- A) [Option]
- B) [Option]
- C) [Option]
- D) [Option]

**Correct Answer:** [Option Letter and Value]
**Academic Rationale:** [Clear explanation referencing the context]

Context:
{context}
"""
    elif prep_type == "short_long":
        prompt = f"""You are an academic examination specialist for CampusAssist AI.
Based strictly on the study context from {doc_label}, generate:

### 📝 Part A: Short Answer Conceptual Questions (3 Questions)
(Include question and concise model answer key with key marking points.)

### 📚 Part B: Long Analytical / Descriptive Questions (2 Questions)
(Include question, key concepts to cover in the answer, and structure of a full-mark response.)

Context:
{context}
"""
    else:  # Revision Notes
        prompt = f"""You are an academic study specialist for CampusAssist AI.
Create a high-yield "Quick Revision Sheet / Flashcard Guide" based strictly on the following context from {doc_label}:

Structure:
### ⚡ Quick-Recall Flashcards (5 High-Yield Terms/Concepts)
- **Term:** Definition & Significance
### ⚠️ Common Pitfalls & Mistakes to Avoid
### 📋 Formulae / Regulations / Essential Points Checklist

Context:
{context}
"""

    response = llm.invoke(prompt)
    return disclaimer + response.content


# ── Feature C: Key Information Extractor ──────────────────
def extract_key_information(filename: str = None) -> str:
    """Extracts deadlines, course info, exam instructions, and eligibility rules."""
    context = get_document_context(filename=filename, max_chunks=10)
    if not context:
        return "⚠️ No document text available for information extraction. Please upload university documents."

    llm = get_tool_llm(temperature=0.1)
    prompt = f"""You are CampusAssist AI — an academic information extractor.
Analyze the following context from uploaded campus documents and extract verified structured details.
If a category is not mentioned in the context, explicitly indicate "Not specified in document".

Format strictly as:
### 📅 Important Dates & Deadlines
(Semester dates, submission deadlines, exam windows, condonation dates)

### 📘 Subject & Course Details
(Course codes, subject names, credits, prerequisites)

### 📝 Examination & Attendance Eligibility Criteria
(Mandatory attendance thresholds, passing percentages, continuous assessment breakdown)

### 📌 Official Guidelines & Procedural Steps
(Steps students must follow for requests, forms, or approvals)

Context:
{context}
"""
    response = llm.invoke(prompt)
    return response.content


# ── Feature D: Study Assistant (Concept Explainer) ─────────
def explain_concept_in_depth(concept: str, filename: str = None) -> str:
    """Explains a complex academic concept with plain language and campus examples."""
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
(Step-by-step breakdown or rules.)

### 🏫 Real-World Campus Example
(A concrete university/student scenario illustrating this concept.)

### 🎯 Pro Study Tip
(A piece of practical advice to remember or master this topic.)
"""
    response = llm.invoke(prompt)
    return response.content
