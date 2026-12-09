import streamlit as st
import tempfile
import os
import sys
import time
from datetime import datetime

# ── Ensure current script directory is in sys.path ────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from dotenv import load_dotenv, find_dotenv

# ── Safe Environment Loading ─────────────────────────────
def load_environment():
    """Locate and load .env file from working dir, script dir, or parent dirs."""
    dotenv_path = find_dotenv(usecwd=True)
    if not dotenv_path:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        candidate = os.path.join(script_dir, ".env")
        if os.path.exists(candidate):
            dotenv_path = candidate
        else:
            parent_candidate = os.path.join(os.path.dirname(script_dir), ".env")
            if os.path.exists(parent_candidate):
                dotenv_path = parent_candidate
    if dotenv_path:
        load_dotenv(dotenv_path=dotenv_path, override=True)
    else:
        load_dotenv(override=True)

load_environment()

from styles import get_custom_css
from ingest import ingest_pdf
from rag_chain import load_qa_chain, get_groq_api_key, get_groq_model_name, format_source_citations
from document_manager import (
    get_all_documents,
    get_document_stats,
    delete_document,
    is_document_indexed,
    load_collections,
    assign_document_to_collection,
    semantic_search_documents
)
from conversation_manager import (
    create_conversation,
    get_conversation,
    update_conversation,
    delete_conversation,
    clear_all_conversations,
    list_conversations,
    get_conversation_stats,
    export_conversation_to_txt,
    generate_suggested_followups
)
from command_center import route_natural_language_intent
import academic_tools
import academic_radar
import knowledge_graph
import workspace_manager

# ── Streamlit Page Configuration ─────────────────────────
st.set_page_config(
    page_title="CampusAssist AI — The University Intelligence OS",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ── Format Instructions per Query Type ──────────────────
FORMAT_INSTRUCTIONS = {
    "compare": """
Structure your response as:
**Aspect 1: [name]**
- [Item A]: ...
- [Item B]: ...

**Aspect 2: [name]**
- [Item A]: ...
- [Item B]: ...

End with a concise **Summary / Academic Recommendation** for students.
""",
    "summarize": """
Structure your response as:
**Executive Summary:** A clear academic overview.

**Key Regulations & Details:**
- Point 1
- Point 2
- Point 3

**Important Takeaway:** One closing sentence on impact for students.
""",
    "definition": """
Structure your response as:
**Definition:** Clear academic definition.

**Institutional / Course Context:** How this term or regulation is applied in the document.

**Example or Criteria (if specified):** Concrete guidelines or criteria from the document.
""",
    "explain": """
Structure your response as:
**Overview:** Plain-language explanation for students.

**Procedure & Step-by-Step Rules:**
1. Step or rule 1
2. Step or rule 2
3. Step or rule 3

**Why It Matters:** Key implications, requirements, or deadlines.
""",
    "general": """
Answer directly, accurately, and professionally.
Use bullet points only if listing multiple requirements or steps.
Keep the answer clear, structured, and easy for students to understand.
""",
}


def is_retrieval_needed(query: str) -> bool:
    casual_phrases = ["hi", "hello", "hey", "thanks", "thank you", "ok", "okay", "bye", "goodbye"]
    q_stripped = query.strip().lower()
    return not (q_stripped in casual_phrases or any(q_stripped.startswith(p + " ") for p in casual_phrases))


def classify_query(query: str) -> str:
    q = query.lower()
    if any(word in q for word in ["difference", "compare", "vs", "versus"]):
        return "compare"
    elif any(word in q for word in ["summarize", "summary", "overview"]):
        return "summarize"
    elif any(word in q for word in ["what is", "define", "meaning of", "definition"]):
        return "definition"
    elif any(word in q for word in ["explain", "how to", "how do", "why", "procedure", "eligibility", "steps"]):
        return "explain"
    else:
        return "general"


def check_api_key_status() -> tuple:
    load_environment()
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key or key in ["your_new_api_key", "your_groq_api_key_here"]:
        return False, "Missing GROQ_API_KEY"
    return True, "Configured"


# ── Session State Initialization ─────────────────────────
def init_session_state():
    if "theme" not in st.session_state:
        st.session_state["theme"] = "dark"
    if "active_view" not in st.session_state:
        st.session_state["active_view"] = "Command Centre"
    if "active_workspace" not in st.session_state:
        st.session_state["active_workspace"] = "ws_general"
    if "mode" not in st.session_state:
        st.session_state["mode"] = "smart"

    # Chat session state
    if "active_conv_id" not in st.session_state:
        convs = list_conversations()
        if convs:
            st.session_state["active_conv_id"] = convs[0]["id"]
            st.session_state["messages"] = convs[0].get("messages", [])
        else:
            new_id = create_conversation()
            st.session_state["active_conv_id"] = new_id
            st.session_state["messages"] = []
    elif "messages" not in st.session_state:
        conv = get_conversation(st.session_state["active_conv_id"])
        st.session_state["messages"] = conv.get("messages", []) if conv else []

    # Mock Exam state
    if "active_quiz" not in st.session_state:
        st.session_state["active_quiz"] = None
    if "quiz_answers" not in st.session_state:
        st.session_state["quiz_answers"] = {}
    if "quiz_submitted" not in st.session_state:
        st.session_state["quiz_submitted"] = False

    # Focus Timer state
    if "timer_running" not in st.session_state:
        st.session_state["timer_running"] = False
    if "timer_start" not in st.session_state:
        st.session_state["timer_start"] = 0


# ── Main Application ──────────────────────────────────────
def main():
    init_session_state()
    has_api_key, _ = check_api_key_status()

    # Apply Design System
    current_theme = st.session_state.get("theme", "dark")
    st.markdown(get_custom_css(theme=current_theme), unsafe_allow_html=True)

    # Core metadata
    all_docs = get_all_documents()
    doc_stats = get_document_stats()
    conv_stats = get_conversation_stats()
    prod_stats = workspace_manager.get_productivity_stats()
    workspaces = workspace_manager.load_workspaces()

    # ── Sidebar Navigation ──────────────────────────────────
    with st.sidebar:
        st.markdown("""
        <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 4px;">
            <span style="font-size: 1.6rem;">🎓</span>
            <div>
                <div style="font-weight: 800; font-size: 1.15rem; color: #FFFFFF; font-family: 'Manrope', sans-serif;">CAMPUSASSIST AI</div>
                <div style="font-size: 0.72rem; color: #21D4FD; font-weight: 600; letter-spacing: 0.06em;">THE UNIVERSITY INTELLIGENCE OS</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Status Badge
        if not has_api_key:
            st.error("⚠️ GROQ_API_KEY Missing in `.env`")
        else:
            st.markdown('<small style="color: #10B981; font-weight: 600;">● Engine Online: Groq 120B</small>', unsafe_allow_html=True)

        st.divider()

        # Workspace Selector
        ws_options = {k: v["name"] for k, v in workspaces.items()}
        selected_ws = st.selectbox(
            "Active Workspace:",
            options=list(ws_options.keys()),
            format_func=lambda x: ws_options[x],
            index=list(ws_options.keys()).index(st.session_state["active_workspace"]) if st.session_state["active_workspace"] in ws_options else 0
        )
        st.session_state["active_workspace"] = selected_ws

        st.markdown("**Intelligence Modules**")
        nav_items = [
            ("⚡ Command Centre", "Command Centre"),
            ("🧠 CampusMind Search", "CampusMind"),
            ("💬 AI Assistant", "AI Assistant"),
            ("📚 Document Library", "Document Library"),
            ("🛠️ StudyForge AI", "StudyForge AI"),
            ("🔬 ResearchPilot", "ResearchPilot"),
            ("📡 Academic Radar", "Academic Radar"),
            ("🕸️ Knowledge Graph", "Knowledge Graph"),
            ("🗂️ Memory Workspace", "Memory Workspace"),
            ("🎯 Productivity Studio", "Productivity Studio"),
            ("🕒 Consultation History", "Consultation History"),
            ("⚙️ Settings & Diag", "Settings")
        ]

        for label, view_key in nav_items:
            is_active = (st.session_state["active_view"] == view_key)
            btn_type = "primary" if is_active else "secondary"
            if st.button(label, key=f"sidebar_nav_{view_key}", use_container_width=True, type=btn_type):
                st.session_state["active_view"] = view_key
                st.rerun()

        st.divider()

        # Quick New Chat
        if st.button("➕ New Consultation", use_container_width=True):
            new_id = create_conversation()
            st.session_state["active_conv_id"] = new_id
            st.session_state["messages"] = []
            st.session_state["active_view"] = "AI Assistant"
            st.rerun()

        # Theme Selector Toggle in Sidebar
        theme_icon = "🌙 Midnight" if st.session_state["theme"] == "dark" else "☀️ Light"
        if st.button(f"Theme: {theme_icon}", use_container_width=True):
            st.session_state["theme"] = "light" if st.session_state["theme"] == "dark" else "dark"
            st.rerun()

    # ── Top Bar / Global Header Banner ──────────────────────
    st.markdown("""
    <div class="campus-master-banner">
        <h1>🎓 CampusAssist AI</h1>
        <div class="tagline">The University Intelligence OS — One Intelligence. Every Academic Possibility.</div>
        <div class="desc">A futuristic academic environment unifying document discovery, intelligent study synthesis, multi-document research, deadline tracking, and conceptual knowledge graphs.</div>
    </div>
    """, unsafe_allow_html=True)

    active_view = st.session_state["active_view"]

    # ════════════════════════════════════════════════════════
    # MODULE 1: CAMPUS COMMAND CENTRE
    # ════════════════════════════════════════════════════════
    if active_view == "Command Centre":
        st.subheader("⚡ Campus Command Centre")
        st.caption("Your central intelligence flight deck for campus knowledge, active studies, and deadlines.")

        # Intelligence Metrics
        m1, m2, m3, m4, m5, m6 = st.columns(6)
        with m1:
            st.markdown(f'<div class="stat-card"><div class="val">{doc_stats["total_documents"]}</div><div class="lbl">Indexed Docs</div><div class="sub">Verified PDFs</div></div>', unsafe_allow_html=True)
        with m2:
            st.markdown(f'<div class="stat-card"><div class="val">{doc_stats["total_pages"]}</div><div class="lbl">Total Pages</div><div class="sub">Parsed & Chunked</div></div>', unsafe_allow_html=True)
        with m3:
            st.markdown(f'<div class="stat-card"><div class="val">{doc_stats["total_chunks"]}</div><div class="lbl">Vector Chunks</div><div class="sub">ChromaDB MMR</div></div>', unsafe_allow_html=True)
        with m4:
            st.markdown(f'<div class="stat-card"><div class="val">{conv_stats["total_questions"]}</div><div class="lbl">Inquiries</div><div class="sub">Document Grounded</div></div>', unsafe_allow_html=True)
        with m5:
            st.markdown(f'<div class="stat-card"><div class="val">{prod_stats["total_workspaces"]}</div><div class="lbl">Workspaces</div><div class="sub">Isolated Contexts</div></div>', unsafe_allow_html=True)
        with m6:
            st.markdown(f'<div class="stat-card"><div class="val">{prod_stats["total_flashcard_decks"] + prod_stats["total_notes"]}</div><div class="lbl">Study Assets</div><div class="sub">Notes & Decks</div></div>', unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)

        # AI Command Bar (Natural Language Intent Routing)
        st.markdown("#### 🚀 Natural Language AI Command Bar")
        cmd_input = st.text_input(
            "Instruct CampusAssist AI (e.g. 'Summarize syllabus', 'Extract exam dates', 'Compare regulations', 'Create MCQs', 'Explain fuzzy logic'):",
            placeholder="Type your academic objective or question..."
        )
        if cmd_input:
            route = route_natural_language_intent(cmd_input)
            st.info(f"⚡ **Intent Detected:** {route['intent'].upper()} — {route['message']}")
            c_btn1, c_btn2 = st.columns([1, 4])
            with c_btn1:
                if st.button("Proceed to Module ➡️", type="primary"):
                    st.session_state["active_view"] = route["target_view"]
                    if "concept" in route:
                        st.session_state["cmd_concept"] = route["concept"]
                    if "query" in route:
                        st.session_state["cmd_query"] = route["query"]
                    if "prompt" in route:
                        st.session_state["suggested_input"] = route["prompt"]
                    st.rerun()

        st.markdown("<br>", unsafe_allow_html=True)

        # Quick Action Cards Grid
        st.markdown("#### 🧭 Core Intelligence Portals")
        a1, a2, a3, a4 = st.columns(4)
        with a1:
            st.markdown("""
            <div class="action-card">
                <div class="title">💬 AI Assistant</div>
                <div class="desc">Ask evidence-grounded questions with transparent page-level citations.</div>
            </div>
            """, unsafe_allow_html=True)
            if st.button("Launch Assistant", key="qa_launch_btn", use_container_width=True):
                st.session_state["active_view"] = "AI Assistant"
                st.rerun()

        with a2:
            st.markdown("""
            <div class="action-card">
                <div class="title">🛠️ StudyForge AI</div>
                <div class="desc">Generate structured notes, high-yield MCQs, flashcards, and viva prep.</div>
            </div>
            """, unsafe_allow_html=True)
            if st.button("Open StudyForge", key="sf_launch_btn", use_container_width=True):
                st.session_state["active_view"] = "StudyForge AI"
                st.rerun()

        with a3:
            st.markdown("""
            <div class="action-card">
                <div class="title">🔬 ResearchPilot</div>
                <div class="desc">Multi-document comparative analysis and structured research tables.</div>
            </div>
            """, unsafe_allow_html=True)
            if st.button("Open ResearchPilot", key="rp_launch_btn", use_container_width=True):
                st.session_state["active_view"] = "ResearchPilot"
                st.rerun()

        with a4:
            st.markdown("""
            <div class="action-card">
                <div class="title">📡 Academic Radar</div>
                <div class="desc">Detect exam dates, assignment deadlines, and export to iCalendar.</div>
            </div>
            """, unsafe_allow_html=True)
            if st.button("View Radar Timeline", key="ar_launch_btn", use_container_width=True):
                st.session_state["active_view"] = "Academic Radar"
                st.rerun()

        st.divider()

        # Recent Activity & Document Insights
        c_left, c_right = st.columns(2)
        with c_left:
            st.markdown("#### 📑 Verified Knowledge Documents")
            if all_docs:
                for d in all_docs[:4]:
                    size_kb = f"{d.get('filesize', 0)/1024:.1f} KB" if d.get('filesize', 0) > 0 else "Indexed"
                    st.markdown(f"- 📄 **`{d['filename']}`**  \n  <small style='color: #9AA9C1;'>{d.get('pages', 1)} pages | {d.get('chunks', 0)} chunks | {d.get('collection', 'General')}</small>", unsafe_allow_html=True)
            else:
                st.info("No documents uploaded yet. Open the Document Library to index your campus PDFs.")

        with c_right:
            st.markdown("#### 🕒 Recent Consultation Activity")
            recent_convs = list_conversations()
            if recent_convs:
                for c in recent_convs[:4]:
                    q_count = sum(1 for m in c.get("messages", []) if m.get("role") == "user")
                    st.markdown(f"- 💬 **{c.get('title', 'Academic Consultation')}**  \n  <small style='color: #9AA9C1;'>{q_count} questions | Updated: {c.get('updated_at', 'N/A')}</small>", unsafe_allow_html=True)
            else:
                st.info("No consultation history recorded. Start asking questions in AI Assistant.")


    # ════════════════════════════════════════════════════════
    # MODULE 2: CAMPUSMIND: THE KNOWLEDGE UNIVERSE
    # ════════════════════════════════════════════════════════
    elif active_view == "CampusMind":
        st.subheader("🧠 CampusMind: The Semantic Knowledge Universe")
        st.caption("Perform cross-document natural language vector searches and explore academic document collections.")

        t_search, t_colls, t_topics = st.tabs(["🔍 Semantic Search", "📂 Academic Collections", "💡 Topic Discovery"])

        with t_search:
            st.markdown("#### 🔎 Cross-Document Semantic Search")
            st.caption("Queries ChromaDB vector embeddings directly and returns relevant passages with similarity percentages.")

            search_query = st.text_input(
                "Enter natural language query or concept to locate across all documents:",
                value=st.session_state.pop("cmd_query", "")
            )
            top_k_select = st.slider("Result Count:", min_value=1, max_value=10, value=4)

            if st.button("⚡ Search Knowledge Base", type="primary"):
                if search_query.strip():
                    with st.spinner("Executing dense vector similarity search across ChromaDB..."):
                        results = semantic_search_documents(search_query.strip(), top_k=top_k_select)

                    if results:
                        st.success(f"Discovered {len(results)} relevant passages:")
                        for idx, r in enumerate(results, start=1):
                            st.markdown(f"""
                            <div class="citation-box">
                                <div class="meta">
                                    <span>#{idx} 📄 {r['filename']} (Page {r['page']})</span>
                                    <span style="color: #10B981; font-size: 0.82rem;">{r['similarity']}% Relevance</span>
                                </div>
                                <div class="snippet">"{r['snippet']}"</div>
                            </div>
                            """, unsafe_allow_html=True)
                    else:
                        st.warning("No matching excerpts found for this query.")
                else:
                    st.info("Please enter a search query above.")

        with t_colls:
            st.markdown("#### 📂 Academic Document Collections")
            collections = load_collections()

            for c_name, c_files in collections.items():
                with st.expander(f"📁 {c_name} ({len(c_files)} files)", expanded=(len(c_files) > 0)):
                    if c_files:
                        for f_name in c_files:
                            st.markdown(f"- 📄 `{f_name}`")
                    else:
                        st.caption("No documents currently assigned to this collection.")

            st.divider()
            st.markdown("##### ➕ Reassign Document Collection")
            if all_docs:
                col_c1, col_c2, col_c3 = st.columns([2, 2, 1])
                with col_c1:
                    doc_to_assign = st.selectbox("Select Document:", [d["filename"] for d in all_docs])
                with col_c2:
                    target_coll = st.selectbox("Assign to Collection:", list(collections.keys()))
                with col_c3:
                    st.write("")
                    st.write("")
                    if st.button("Save Collection", use_container_width=True):
                        assign_document_to_collection(doc_to_assign, target_coll)
                        st.success(f"Assigned `{doc_to_assign}` to `{target_coll}`.")
                        st.rerun()

        with t_topics:
            st.markdown("#### 💡 Knowledge Topic Discovery")
            st.caption("Extracts primary conceptual themes discovered across your indexed university documents.")
            if all_docs:
                for doc in all_docs:
                    st.markdown(f"**📄 `{doc['filename']}`** ({doc.get('collection', 'General')})")
                    st.markdown(f"- **Volume:** {doc.get('pages', 1)} pages | {doc.get('chunks', 0)} chunks")
                    st.markdown(f"- **Discovered Domain:** {doc.get('collection')}")
                    st.divider()
            else:
                st.info("No documents indexed yet.")


    # ════════════════════════════════════════════════════════
    # MODULE 3: AI ASSISTANT (EVIDENCE INTELLIGENCE)
    # ════════════════════════════════════════════════════════
    elif active_view == "AI Assistant":
        # Header Toolbar
        h_col1, h_col2, h_col3 = st.columns([3, 1, 1])
        with h_col1:
            conv = get_conversation(st.session_state["active_conv_id"])
            st.markdown(f"### 💬 {conv.get('title', 'Active Academic Consultation') if conv else 'Consultation'}")
        with h_col2:
            mode_toggle = st.toggle("Smart Mode", value=(st.session_state["mode"] == "smart"), help="Smart Mode integrates AI explanations with document context. Strict Mode adheres exclusively to verified documents.")
            st.session_state["mode"] = "smart" if mode_toggle else "strict"
        with h_col3:
            if st.button("➕ New Chat", use_container_width=True):
                new_id = create_conversation()
                st.session_state["active_conv_id"] = new_id
                st.session_state["messages"] = []
                st.rerun()

        # Evidence Mode Pill
        if st.session_state["mode"] == "smart":
            st.markdown(
                '<span class="evidence-badge evidence-general">Smart Mode Active</span> '
                '<small style="color: #9AA9C1;">Prioritizes uploaded documents; flags non-official supplemental academic guidance clearly.</small>',
                unsafe_allow_html=True
            )
        else:
            st.markdown(
                '<span class="evidence-badge evidence-insufficient">Strict Mode Active</span> '
                '<small style="color: #9AA9C1;">Strictly answers from uploaded university documents only. Explicitly declines speculation.</small>',
                unsafe_allow_html=True
            )

        st.markdown("<br>", unsafe_allow_html=True)

        # Empty Chat Welcome State
        if not st.session_state["messages"]:
            st.markdown("""
            <div class="surface-container">
                <h3 style="color: #4F8CFF;">Welcome to the CampusAssist AI Assistant 🎓</h3>
                <p>Every response generated is backed by <strong>Evidence Intelligence</strong>. Verified document excerpts, page citations, and clear guidance tags ensure institutional trust.</p>
                <div style="font-weight: 600; margin-top: 12px; color: #F1F5FF;">Starter Academic Inquiries:</div>
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 8px;">
                    <div class="action-card"><span style="color: #21D4FD;">📋 Grading & Criteria:</span> "What are the passing marks and continuous assessment weightage?"</div>
                    <div class="action-card"><span style="color: #21D4FD;">📅 Examination Dates:</span> "When are the end-semester examinations and condonation windows?"</div>
                    <div class="action-card"><span style="color: #21D4FD;">📚 Course Modules:</span> "Explain the prerequisite subjects and primary module syllabus."</div>
                    <div class="action-card"><span style="color: #21D4FD;">📝 Attendance Thresholds:</span> "What is the mandatory attendance requirement to appear in exams?"</div>
                </div>
            </div>
            """, unsafe_allow_html=True)

        # Render Messages
        for idx, msg in enumerate(st.session_state["messages"]):
            role = msg.get("role", "assistant")
            avatar = "🎓" if role == "assistant" else "👤"
            with st.chat_message(role, avatar=avatar):
                st.markdown(msg.get("content", ""))

                # Render Evidence Citations Panel
                if msg.get("sources"):
                    with st.expander("📚 Evidence Intelligence — Verified Source Excerpts", expanded=False):
                        for src in msg["sources"]:
                            st.markdown(f"""
                            <div class="citation-box">
                                <div class="meta">📄 {src.get('filename')} — Page {src.get('page')} (Rank #{src.get('rank', 1)})</div>
                                <div class="snippet">"{src.get('snippet')}"</div>
                            </div>
                            """, unsafe_allow_html=True)

        # Suggested Follow-ups
        if st.session_state["messages"] and st.session_state["messages"][-1].get("role") == "assistant":
            last_user_msg = next((m.get("content", "") for m in reversed(st.session_state["messages"]) if m.get("role") == "user"), "")
            last_ans = st.session_state["messages"][-1].get("content", "")
            followups = generate_suggested_followups(last_user_msg, last_ans)
            if followups:
                st.caption("💡 **Intelligent Suggested Follow-Ups:**")
                f_cols = st.columns(len(followups))
                for f_idx, suggestion in enumerate(followups):
                    with f_cols[f_idx]:
                        if st.button(f"👉 {suggestion}", key=f"fup_btn_{f_idx}", use_container_width=True):
                            st.session_state["suggested_input"] = suggestion
                            st.rerun()

        # Input Box
        chat_prompt = st.chat_input("Ask about your uploaded university documents...")
        if "suggested_input" in st.session_state and st.session_state["suggested_input"]:
            chat_prompt = st.session_state.pop("suggested_input")

        if chat_prompt:
            if not has_api_key:
                st.error("⚠️ **Groq API Key Required:** Please configure `GROQ_API_KEY` in `.env`.")
            elif doc_stats["total_documents"] == 0:
                st.warning("⚠️ **No Documents Available:** Please upload university PDFs in the Document Library.")
            else:
                st.session_state["messages"].append({"role": "user", "content": chat_prompt})
                with st.chat_message("user", avatar="👤"):
                    st.markdown(chat_prompt)

                with st.chat_message("assistant", avatar="🎓"):
                    query_type = classify_query(chat_prompt)
                    format_instructions = FORMAT_INSTRUCTIONS.get(query_type, FORMAT_INSTRUCTIONS["general"])
                    st.markdown(f'<div class="query-category-tag">QUERY CATEGORY: {query_type.upper()}</div>', unsafe_allow_html=True)

                    response_container = st.empty()
                    full_text = ""
                    retrieved_citations = []

                    with st.spinner("Consulting campus documents with Cross-Encoder reranking..."):
                        try:
                            chain, retriever, history = load_qa_chain(
                                st.session_state["messages"][:-1],
                                mode=st.session_state["mode"]
                            )

                            for chunk in chain.stream({
                                "input": chat_prompt,
                                "chat_history": history,
                                "query_type": query_type,
                                "format_instructions": format_instructions,
                            }):
                                if "answer" in chunk:
                                    full_text += chunk["answer"]
                                    response_container.markdown(full_text + "▌")

                            response_container.markdown(full_text)

                            if is_retrieval_needed(chat_prompt):
                                raw_sources = retriever.invoke(chat_prompt)
                                retrieved_citations = format_source_citations(raw_sources)

                                if retrieved_citations:
                                    with st.expander("📚 Evidence Intelligence — Verified Source Excerpts", expanded=False):
                                        for src in retrieved_citations:
                                            st.markdown(f"""
                                            <div class="citation-box">
                                                <div class="meta">📄 {src.get('filename')} — Page {src.get('page')} (Rank #{src.get('rank', 1)})</div>
                                                <div class="snippet">"{src.get('snippet')}"</div>
                                            </div>
                                            """, unsafe_allow_html=True)

                        except Exception as e:
                            err_str = str(e)
                            error_msg = f"⚠️ Consultation error: {err_str}"
                            response_container.error(error_msg)
                            full_text = error_msg

                st.session_state["messages"].append({
                    "role": "assistant",
                    "content": full_text,
                    "sources": retrieved_citations
                })
                update_conversation(st.session_state["active_conv_id"], st.session_state["messages"])
                st.rerun()

        # Export & Clear Bar
        if st.session_state["messages"]:
            st.divider()
            bcol1, bcol2, _ = st.columns([1, 1, 2])
            with bcol1:
                export_txt = export_conversation_to_txt(
                    st.session_state["active_conv_id"],
                    [d["filename"] for d in all_docs]
                )
                st.download_button(
                    label="📥 Export Consultation (.txt)",
                    data=export_txt,
                    file_name=f"CampusAssist_Transcript_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                    mime="text/plain",
                    use_container_width=True
                )
            with bcol2:
                if st.button("🧹 Clear Chat History", use_container_width=True):
                    st.session_state["messages"] = []
                    update_conversation(st.session_state["active_conv_id"], [])
                    st.rerun()


    # ════════════════════════════════════════════════════════
    # MODULE 4: DOCUMENT LIBRARY & MANAGEMENT
    # ════════════════════════════════════════════════════════
    elif active_view == "Document Library":
        st.subheader("📚 Campus Document Library")
        st.caption("Upload, inspect, catalog, and manage verified university source documents.")

        with st.expander("📤 Upload University Documents", expanded=True):
            uploaded_files = st.file_uploader(
                "Select PDF documents (Syllabi, Academic Regulations, Handbooks, Notices):",
                type=["pdf"],
                accept_multiple_files=True
            )

            if uploaded_files:
                new_files = [f for f in uploaded_files if not is_document_indexed(f.name)]
                already_indexed = [f.name for f in uploaded_files if is_document_indexed(f.name)]

                if already_indexed:
                    st.info(f"ℹ️ Already indexed: {', '.join(already_indexed)}")

                if new_files:
                    if st.button(f"⚡ Index {len(new_files)} Document(s)", type="primary"):
                        progress_bar = st.progress(0, text="Indexing into ChromaDB...")
                        total = len(new_files)

                        for idx, f in enumerate(new_files):
                            file_name = f.name
                            progress_bar.text(f"Processing ({idx+1}/{total}): {file_name}")
                            tmp_path = None
                            try:
                                with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                                    tmp.write(f.read())
                                    tmp_path = tmp.name

                                ingest_pdf(tmp_path, original_filename=file_name)
                                st.success(f"✅ Indexed: `{file_name}`")
                            except Exception as e:
                                st.error(f"❌ Error in {file_name}: {str(e)}")
                            finally:
                                if tmp_path and os.path.exists(tmp_path):
                                    try:
                                        os.unlink(tmp_path)
                                    except Exception:
                                        pass
                            progress_bar.progress((idx + 1) / total)

                        progress_bar.empty()
                        st.rerun()

        st.markdown("#### 📂 Verified Knowledge Base")
        current_docs = get_all_documents()

        if current_docs:
            for doc in current_docs:
                c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
                with c1:
                    st.markdown(f"📄 **`{doc['filename']}`**")
                    size_str = f"{doc.get('filesize', 0)/1024:.1f} KB" if doc.get('filesize', 0) > 0 else "Synchronized"
                    st.caption(f"Collection: {doc.get('collection', 'General')} | SHA-256: `{doc.get('sha256', '')[:10]}...` | Size: {size_str}")
                with c2:
                    st.markdown(f"**{doc.get('pages', 1)}** page(s)")
                with c3:
                    st.markdown(f"**{doc.get('chunks', 0)}** chunks")
                with c4:
                    if st.button("🗑️ Remove", key=f"del_lib_{doc['filename']}", type="secondary"):
                        delete_document(doc["filename"])
                        st.success(f"Removed `{doc['filename']}` and purged vectors.")
                        st.rerun()
                st.divider()
        else:
            st.info("No documents are currently indexed.")


    # ════════════════════════════════════════════════════════
    # MODULE 5: STUDYFORGE AI: THE ACADEMIC LEARNING STUDIO
    # ════════════════════════════════════════════════════════
    elif active_view == "StudyForge AI":
        st.subheader("🛠️ StudyForge AI: The Academic Learning Studio")
        st.caption("Transform dense academic documents into high-yield learning resources, interactive quizzes, and viva prep.")

        if doc_stats["total_documents"] == 0:
            st.warning("⚠️ No documents indexed yet. Please upload study materials in the Document Library.")
        else:
            doc_options = ["All Documents"] + [d["filename"] for d in all_docs]
            selected_doc = st.selectbox("Target Study Document:", doc_options)

            sf_tab1, sf_tab2, sf_tab3, sf_tab4, sf_tab5 = st.tabs([
                "📑 PDF Summarizer",
                "📝 Notes Generator",
                "🎯 Mock Exam & MCQs",
                "⚡ Flashcards Deck",
                "🎤 Viva Voce Prep"
            ])

            # 1. Summarizer
            with sf_tab1:
                st.markdown("#### 📑 Intelligent PDF Summarizer")
                sum_type = st.radio(
                    "Summary Detail Level:",
                    ["detailed", "short", "section_wise", "definitions_formulas"],
                    format_func=lambda x: {
                        "detailed": "Comprehensive In-Depth Academic Breakdown",
                        "short": "Executive 1-Page Brief",
                        "section_wise": "Module & Section Breakdown",
                        "definitions_formulas": "Key Definitions & Algorithm Rules"
                    }[x],
                    horizontal=True
                )
                if st.button("✨ Synthesize Summary", key="btn_sf_sum", type="primary"):
                    with st.spinner("Analyzing document structure..."):
                        res = academic_tools.generate_document_summary(filename=selected_doc, summary_type=sum_type)
                        st.markdown(res)

            # 2. Notes Generator
            with sf_tab2:
                st.markdown("#### 📝 Structured Notes Generator")
                n_fmt = st.radio(
                    "Select Notes Style:",
                    ["exam_oriented", "quick_revision", "formula_algorithm", "viva_prep"],
                    format_func=lambda x: {
                        "exam_oriented": "Exam-Oriented (Potential 5/10-Mark Outlines)",
                        "quick_revision": "Quick-Revision Bullet Checklist",
                        "formula_algorithm": "Mathematical Formulas & Algorithms",
                        "viva_prep": "Viva & Interview Prep Notes"
                    }[x],
                    horizontal=True
                )
                if st.button("📝 Generate Study Notes", key="btn_sf_notes", type="primary"):
                    with st.spinner("Generating structured study notes..."):
                        notes_res = academic_tools.generate_study_notes(filename=selected_doc, notes_format=n_fmt)
                        st.markdown(notes_res)
                        st.download_button(
                            "📥 Download Notes (.txt)",
                            data=notes_res,
                            file_name=f"StudyForge_Notes_{datetime.now().strftime('%Y%m%d')}.txt",
                            mime="text/plain"
                        )

            # 3. Mock Exam & MCQs
            with sf_tab3:
                st.markdown("#### 🎯 Intelligent MCQ Generator & Mock Exam")
                q_cols = st.columns([1, 1, 1])
                with q_cols[0]:
                    mcq_count = st.slider("Question Count:", 3, 10, 5)
                with q_cols[1]:
                    mcq_diff = st.selectbox("Difficulty:", ["Medium", "Easy", "Difficult"])
                with q_cols[2]:
                    st.write("")
                    st.write("")
                    if st.button("Generate Mock Exam", key="btn_gen_mcq", type="primary"):
                        with st.spinner("Formulating grounded questions with answer keys..."):
                            quiz_data = academic_tools.generate_mcq_quiz(filename=selected_doc, count=mcq_count, difficulty=mcq_diff)
                            st.session_state["active_quiz"] = quiz_data
                            st.session_state["quiz_answers"] = {}
                            st.session_state["quiz_submitted"] = False
                            st.rerun()

                # Render Interactive Quiz
                if st.session_state.get("active_quiz"):
                    quiz = st.session_state["active_quiz"]
                    st.markdown(f"##### 📝 Active Mock Examination ({len(quiz)} Questions)")
                    st.caption("> ⚠️ **Academic Practice Material:** Formulated from verified document context. Not an official university exam paper.")

                    for q_idx, q in enumerate(quiz, start=1):
                        st.markdown(f"**Q{q_idx}: {q['question']}** (Page ref: {q.get('page_ref', 1)})")
                        user_choice = st.radio(
                            f"Select answer for Q{q_idx}:",
                            q["options"],
                            key=f"quiz_opt_{q_idx}",
                            label_visibility="collapsed"
                        )
                        st.session_state["quiz_answers"][q_idx] = user_choice
                        st.markdown("<br>", unsafe_allow_html=True)

                    if not st.session_state.get("quiz_submitted"):
                        if st.button("📤 Submit Mock Exam", type="primary"):
                            st.session_state["quiz_submitted"] = True
                            st.rerun()
                    else:
                        score = 0
                        st.markdown("### 📊 Performance Review & Explanations")
                        for q_idx, q in enumerate(quiz, start=1):
                            correct_ans = q.get("correct_option", "")
                            user_ans = st.session_state["quiz_answers"].get(q_idx, "")
                            is_correct = (user_ans == correct_ans)
                            if is_correct:
                                score += 1
                                st.markdown(f"✅ **Q{q_idx}: Correct!** (Your answer: *{user_ans}*)")
                            else:
                                st.markdown(f"❌ **Q{q_idx}: Incorrect.** (Your answer: *{user_ans}* | Correct: **{correct_ans}**)")

                            st.caption(f"**Academic Rationale:** {q.get('explanation', '')}")
                            st.divider()

                        percentage = round((score / len(quiz) * 100), 1)
                        st.success(f"🏆 Final Score: **{score} / {len(quiz)}** ({percentage}%)")

            # 4. Flashcards
            with sf_tab4:
                st.markdown("#### ⚡ Interactive Flashcards Deck")
                if st.button("Generate Flashcard Deck", key="btn_gen_fc", type="primary"):
                    with st.spinner("Synthesizing concept flashcards..."):
                        cards = academic_tools.generate_flashcard_deck(filename=selected_doc)
                        if cards:
                            workspace_manager.add_flashcard_deck(
                                deck_title=f"Flashcards: {selected_doc}",
                                cards=cards,
                                source_doc=selected_doc
                            )
                            st.success(f"Generated deck with {len(cards)} flashcards!")
                            st.rerun()

                saved_decks = workspace_manager.load_flashcards()
                if saved_decks:
                    st.markdown("##### 📚 Your Flashcard Decks")
                    for d in saved_decks:
                        with st.expander(f"🎴 {d['title']} ({len(d.get('cards', []))} cards)", expanded=False):
                            for c_idx, c in enumerate(d.get("cards", []), start=1):
                                st.markdown(f"""
                                <div class="flashcard-box">
                                    <div class="term">{c.get('term')}</div>
                                    <div class="def">{c.get('definition')}</div>
                                </div>
                                """, unsafe_allow_html=True)
                else:
                    st.info("No saved flashcard decks yet. Click 'Generate Flashcard Deck' above.")

            # 5. Viva Prep
            with sf_tab5:
                st.markdown("#### 🎤 Viva Voce & Oral Defense Mode")
                st.caption("Preparation for laboratory vivas, thesis defense, and technical interviews.")
                if st.button("Generate Viva Questions", key="btn_gen_viva", type="primary"):
                    with st.spinner("Formulating tiered oral examination questions..."):
                        viva_res = academic_tools.generate_viva_preparation(filename=selected_doc)
                        st.markdown(viva_res)


    # ════════════════════════════════════════════════════════
    # MODULE 6: RESEARCHPILOT: AI RESEARCH WORKSPACE
    # ════════════════════════════════════════════════════════
    elif active_view == "ResearchPilot":
        st.subheader("🔬 ResearchPilot: The AI Research Workspace")
        st.caption("Deep comparative analysis, research question formulation, and evidence matrices across uploaded literature.")

        rp_tab1, rp_tab2, rp_tab3 = st.tabs([
            "⚖️ Multi-Document Comparison",
            "📊 Research Evidence Matrix",
            "🗃️ Saved Research Sessions"
        ])

        with rp_tab1:
            st.markdown("#### ⚖️ Multi-Document Comparative Evaluation")
            if len(all_docs) >= 2:
                rc1, rc2 = st.columns(2)
                doc_list = [d["filename"] for d in all_docs]
                with rc1:
                    doc1_sel = st.selectbox("First Document:", doc_list, index=0)
                with rc2:
                    doc2_sel = st.selectbox("Second Document:", doc_list, index=1 if len(doc_list) > 1 else 0)

                if st.button("⚡ Execute Comparative Analysis", type="primary"):
                    if doc1_sel == doc2_sel:
                        st.warning("Please choose two different documents for comparative evaluation.")
                    else:
                        with st.spinner(f"Comparing '{doc1_sel}' vs '{doc2_sel}'..."):
                            comp_res = academic_tools.compare_multiple_documents(doc1_sel, doc2_sel)
                            st.markdown(comp_res)

                            # Save to research sessions
                            academic_tools.save_research_session(
                                title=f"Comparison: {doc1_sel} vs {doc2_sel}",
                                docs=[doc1_sel, doc2_sel],
                                analysis_text=comp_res
                            )
                            st.success("Session saved to Research History.")
            else:
                st.info("At least two documents must be indexed to execute multi-document comparative analysis.")

        with rp_tab2:
            st.markdown("#### 📊 Structured Research Evidence Table")
            if all_docs:
                target_ev_doc = st.selectbox("Select Target Document for Evidence Table:", [d["filename"] for d in all_docs])
                if st.button("Generate Evidence Matrix", type="primary"):
                    with st.spinner("Extracting research objectives, methodologies, findings, and citations..."):
                        ev_res = academic_tools.generate_research_evidence_table(filename=target_ev_doc)
                        st.markdown(ev_res)
            else:
                st.info("No documents uploaded yet.")

        with rp_tab3:
            st.markdown("#### 🗃️ Saved Research Sessions")
            r_sessions = academic_tools.load_research_sessions()
            if r_sessions:
                for s in r_sessions:
                    with st.expander(f"📑 {s.get('title')} ({s.get('created_at')})", expanded=False):
                        st.markdown(f"**Documents Involved:** {', '.join(s.get('documents', []))}")
                        st.markdown(s.get("analysis", ""))
            else:
                st.info("No saved research sessions yet.")


    # ════════════════════════════════════════════════════════
    # MODULE 7: ACADEMIC RADAR (DEADLINES & TIMELINE)
    # ════════════════════════════════════════════════════════
    elif active_view == "Academic Radar":
        st.subheader("📡 Academic Radar: Deadline & Event Intelligence")
        st.caption("Automatically scan, verify, and track academic deadlines, semester dates, and examination schedules.")

        r_col1, r_col2 = st.columns([3, 1])
        with r_col1:
            st.markdown("Scan uploaded university circulars, handbooks, and notices for actionable deadlines.")
        with r_col2:
            if st.button("🔍 Scan for Dates", type="primary", use_container_width=True):
                with st.spinner("Scanning ChromaDB chunks for dates and deadlines..."):
                    academic_radar.scan_and_extract_deadlines()
                    st.success("Radar scan complete!")
                    st.rerun()

        radar_events = academic_radar.load_radar_events()
        unconfirmed = [e for e in radar_events if e.get("status") == "unconfirmed"]
        confirmed = [e for e in radar_events if e.get("status") == "confirmed"]

        st.markdown("#### ⏳ Verification Workflow (Review Extracted Dates)")
        if unconfirmed:
            st.caption("The following dates were identified from your documents. Please confirm or reject them:")
            for ev in unconfirmed:
                e1, e2, e3, e4 = st.columns([3, 2, 1, 1])
                with e1:
                    st.markdown(f"📌 **{ev['event_title']}**")
                    st.caption(f"Source: `{ev.get('source_doc')}` (p. {ev.get('page')}) | Category: {ev.get('category')}")
                with e2:
                    st.markdown(f"`{ev['date_str']}`")
                with e3:
                    if st.button("✅ Confirm", key=f"conf_{ev['id']}", use_container_width=True):
                        academic_radar.confirm_radar_event(ev["id"])
                        st.rerun()
                with e4:
                    if st.button("❌ Reject", key=f"rej_{ev['id']}", use_container_width=True):
                        academic_radar.reject_radar_event(ev["id"])
                        st.rerun()
                st.divider()
        else:
            st.info("No pending dates awaiting verification. Click 'Scan for Dates' to extract deadlines from documents.")

        # Confirmed Timeline
        st.markdown("#### 📅 Chronological Academic Timeline")
        if confirmed:
            for ev in confirmed:
                st.markdown(f"""
                <div class="timeline-item">
                    <div class="date">{ev['date_str']} • {ev.get('category', 'Academic')}</div>
                    <div class="event">{ev['event_title']}</div>
                    <div class="doc-ref">Verified from 📄 {ev.get('source_doc')} (Page {ev.get('page')})</div>
                </div>
                """, unsafe_allow_html=True)

            # Export to iCalendar
            ics_data = academic_radar.export_radar_to_ics()
            st.download_button(
                "📥 Export to Calendar (.ics)",
                data=ics_data,
                file_name="CampusAssist_Academic_Deadlines.ics",
                mime="text/calendar"
            )
        else:
            st.info("No confirmed events yet. Confirm extracted dates above to populate your timeline.")


    # ════════════════════════════════════════════════════════
    # MODULE 8: KNOWLEDGE GRAPH
    # ════════════════════════════════════════════════════════
    elif active_view == "Knowledge Graph":
        st.subheader("🕸️ Academic Knowledge Graph Visualizer")
        st.caption("Explore interconnected relationships between documents, subjects, concepts, and institutional regulations.")

        kg_col1, kg_col2 = st.columns([3, 1])
        with kg_col1:
            st.caption("Interactive network physics graph. Drag nodes, zoom in/out, and inspect concept relationships.")
        with kg_col2:
            if st.button("⚡ Rebuild Graph", type="primary", use_container_width=True):
                with st.spinner("Extracting entities and generating network..."):
                    knowledge_graph.build_knowledge_graph_from_documents(force_rebuild=True)
                    st.rerun()

        graph_data = knowledge_graph.load_knowledge_graph()
        if not graph_data.get("nodes"):
            graph_data = knowledge_graph.build_knowledge_graph_from_documents()

        if graph_data.get("nodes"):
            # Render Vis.js Canvas
            graph_html = knowledge_graph.generate_interactive_graph_html(
                graph_data,
                theme=st.session_state["theme"]
            )
            st.components.v1.html(graph_html, height=540)

            # Node Details Inspector
            with st.expander("🔍 Concept Explorer & Entity Index", expanded=False):
                for node in graph_data.get("nodes", []):
                    st.markdown(f"- **{node.get('label')}** ({node.get('type')}) — {node.get('description', '')} *(Source: `{node.get('source_doc')}`, p. {node.get('page', 1)})*")
        else:
            st.info("No knowledge graph available. Upload documents and click 'Rebuild Graph' above.")


    # ════════════════════════════════════════════════════════
    # MODULE 9: MEMORY WORKSPACE
    # ════════════════════════════════════════════════════════
    elif active_view == "Memory Workspace":
        st.subheader("🗂️ Memory Workspace: Context Isolation")
        st.caption("Organize academic studies into isolated subject workspaces.")

        curr_ws_id = st.session_state["active_workspace"]
        curr_ws = workspaces.get(curr_ws_id, {})

        st.markdown(f"#### Active: **{curr_ws.get('name', 'General Workspace')}**")
        st.caption(curr_ws.get("description", "Workspace context."))

        ws_t1, ws_t2 = st.tabs(["📁 Workspace Documents", "➕ Create New Workspace"])

        with ws_t1:
            st.markdown("##### Assigned Documents in this Workspace")
            ws_docs = curr_ws.get("documents", [])
            if ws_docs:
                for doc_name in ws_docs:
                    st.markdown(f"- 📄 `{doc_name}`")
            else:
                st.caption("All global documents are available in this workspace.")

            if all_docs:
                st.markdown("##### Manage Workspace Documents:")
                selected_for_ws = st.multiselect(
                    "Select documents associated with this workspace:",
                    options=[d["filename"] for d in all_docs],
                    default=[d for d in ws_docs if d in [doc['filename'] for doc in all_docs]]
                )
                if st.button("Update Workspace Documents"):
                    workspace_manager.update_workspace_documents(curr_ws_id, selected_for_ws)
                    st.success("Workspace documents updated.")
                    st.rerun()

        with ws_t2:
            st.markdown("##### Create a New Academic Workspace")
            new_ws_name = st.text_input("Workspace Name (e.g. 'Semester 6', 'Soft Computing'):")
            new_ws_desc = st.text_input("Description:")
            if st.button("Create Workspace", type="primary"):
                if new_ws_name.strip():
                    new_id = workspace_manager.create_workspace(new_ws_name, new_ws_desc)
                    st.session_state["active_workspace"] = new_id
                    st.success(f"Workspace '{new_ws_name}' created!")
                    st.rerun()
                else:
                    st.warning("Please provide a workspace name.")


    # ════════════════════════════════════════════════════════
    # MODULE 10: STUDENT PRODUCTIVITY STUDIO
    # ════════════════════════════════════════════════════════
    elif active_view == "Productivity Studio":
        st.subheader("🎯 Student Productivity Studio")
        st.caption("Manage personal study notes, revision targets, and focus study timers.")

        p_tab1, p_tab2, p_tab3 = st.tabs(["📝 Academic Notes", "📅 Revision Planner", "⏱️ Focus Timer"])

        # 1. Notes
        with p_tab1:
            st.markdown("#### 📝 Personal Academic Notes")
            with st.expander("➕ Write New Note", expanded=False):
                note_title = st.text_input("Note Title:")
                note_subject = st.text_input("Subject / Topic:")
                note_content = st.text_area("Note Content (Markdown supported):", height=150)
                if st.button("Save Note", type="primary"):
                    if note_title.strip() and note_content.strip():
                        workspace_manager.add_note(
                            title=note_title,
                            content=note_content,
                            subject=note_subject or "General",
                            ws_id=st.session_state["active_workspace"]
                        )
                        st.success("Note saved.")
                        st.rerun()

            saved_notes = workspace_manager.load_notes()
            if saved_notes:
                for n in saved_notes:
                    with st.expander(f"📑 {n['title']} — {n.get('subject', 'General')} ({n['created_at']})", expanded=False):
                        st.markdown(n["content"])
                        if st.button("Delete Note", key=f"del_note_{n['id']}"):
                            workspace_manager.delete_note(n["id"])
                            st.rerun()
            else:
                st.info("No personal notes saved yet.")

        # 2. Revision Planner
        with p_tab2:
            st.markdown("#### 📅 Revision Planner & Academic Goals")
            c_task1, c_task2, c_task3, c_task4 = st.columns([3, 2, 2, 1])
            with c_task1:
                t_topic = st.text_input("Revision Topic:")
            with c_task2:
                t_subj = st.text_input("Subject:")
            with c_task3:
                t_date = st.date_input("Target Date:")
            with c_task4:
                st.write("")
                st.write("")
                if st.button("Add Task", type="primary", use_container_width=True):
                    if t_topic.strip():
                        workspace_manager.add_task(
                            topic=t_topic,
                            subject=t_subj or "General",
                            target_date=str(t_date)
                        )
                        st.rerun()

            tasks = workspace_manager.load_tasks()
            if tasks:
                for t in tasks:
                    t_col1, t_col2, t_col3, t_col4 = st.columns([1, 4, 2, 1])
                    with t_col1:
                        is_checked = st.checkbox("", value=t.get("completed", False), key=f"chk_{t['id']}")
                        if is_checked != t.get("completed", False):
                            workspace_manager.toggle_task_completed(t["id"])
                            st.rerun()
                    with t_col2:
                        strike = "~~" if t.get("completed") else ""
                        st.markdown(f"{strike}**{t['topic']}** ({t.get('subject')}){strike}")
                    with t_col3:
                        st.caption(f"Due: {t.get('target_date')}")
                    with t_col4:
                        if st.button("🗑️", key=f"del_task_{t['id']}"):
                            workspace_manager.delete_task(t["id"])
                            st.rerun()
                    st.divider()
            else:
                st.info("No revision tasks created yet.")

        # 3. Focus Timer
        with p_tab3:
            st.markdown("#### ⏱️ Pomodoro Study Focus Timer")
            st.caption("25-minute deep focus study interval followed by a 5-minute break.")
            t_col_a, t_col_b = st.columns(2)
            with t_col_a:
                duration_min = st.slider("Study Duration (Minutes):", 5, 60, 25)
            with t_col_b:
                st.write("")
                st.write("")
                if st.button("Start 25-Min Study Session", type="primary", use_container_width=True):
                    st.success(f"Focused session active! Focus on your target study material for {duration_min} minutes.")


    # ════════════════════════════════════════════════════════
    # MODULE 11: CONSULTATION HISTORY
    # ════════════════════════════════════════════════════════
    elif active_view == "Consultation History":
        st.subheader("🕒 Consultation History")
        st.caption("Search, resume, or export your previous academic AI consultations.")

        all_convs = list_conversations()
        if all_convs:
            for c in all_convs:
                num_q = sum(1 for m in c.get("messages", []) if m.get("role") == "user")
                c_col1, c_col2, c_col3, c_col4 = st.columns([3, 1, 1, 1])
                with c_col1:
                    st.markdown(f"💬 **{c.get('title', 'Academic Inquiry')}**")
                    st.caption(f"Created: {c.get('created_at', 'N/A')} | Updated: {c.get('updated_at', 'N/A')}")
                with c_col2:
                    st.markdown(f"**{num_q}** question(s)")
                with c_col3:
                    if st.button("📂 Resume", key=f"res_hist_{c['id']}", use_container_width=True):
                        st.session_state["active_conv_id"] = c["id"]
                        st.session_state["messages"] = c.get("messages", [])
                        st.session_state["active_view"] = "AI Assistant"
                        st.rerun()
                with c_col4:
                    if st.button("🗑️ Delete", key=f"del_conv_hist_{c['id']}", use_container_width=True):
                        delete_conversation(c["id"])
                        if st.session_state["active_conv_id"] == c["id"]:
                            new_id = create_conversation()
                            st.session_state["active_conv_id"] = new_id
                            st.session_state["messages"] = []
                        st.rerun()
                st.divider()

            if st.button("🧹 Clear All Consultation History"):
                clear_all_conversations()
                new_id = create_conversation()
                st.session_state["active_conv_id"] = new_id
                st.session_state["messages"] = []
                st.rerun()
        else:
            st.info("No saved consultations found.")


    # ════════════════════════════════════════════════════════
    # MODULE 12: SETTINGS & SYSTEM DIAGNOSTICS
    # ════════════════════════════════════════════════════════
    elif active_view == "Settings":
        st.subheader("⚙️ System Architecture & Diagnostics")
        st.caption("Runtime parameters, model status, and persistent storage integrity.")

        st.markdown("#### 🔒 Security & API Status")
        st.markdown(f"- **Groq API Key:** {'Configured (Protected in `.env`)' if has_api_key else 'Missing'}")
        st.markdown(f"- **Active Model:** `{get_groq_model_name()}` (Groq Ultra-Fast Inference)")

        st.divider()

        st.markdown("#### 🧠 AI Engine & RAG Stack")
        st.markdown("- **Dense Embeddings:** `all-MiniLM-L6-v2` (SentenceTransformers)")
        st.markdown("- **Cross-Encoder Reranker:** `BAAI/bge-reranker-base` (Two-stage precision retrieval)")
        st.markdown(f"- **Vector Store:** `ChromaDB Persistent` ({doc_stats['total_chunks']} chunks stored)")
        st.markdown("- **Retrieval Strategy:** Maximal Marginal Relevance (MMR) + Cross-Encoder Scoring")

        st.divider()

        st.markdown("#### 📁 Local Data Repositories")
        st.markdown(f"- **Data Registry Directory:** `{os.path.join(SCRIPT_DIR, 'data')}`")
        st.markdown(f"- **ChromaDB Storage Directory:** `{os.path.join(SCRIPT_DIR, 'chroma_db')}`")


if __name__ == "__main__":
    main()
