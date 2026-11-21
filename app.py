import streamlit as st
import tempfile
import os
import sys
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

from ingest import ingest_pdf
from rag_chain import load_qa_chain, get_groq_api_key, get_groq_model_name, format_source_citations
from document_manager import (
    get_all_documents,
    get_document_stats,
    delete_document,
    is_document_indexed,
    sync_registry_with_chroma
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
import academic_tools

# ── Streamlit Page Configuration ─────────────────────────
st.set_page_config(
    page_title="CampusAssist AI — Your Intelligent University Companion",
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


# ── Query Intent Filter ──────────────────────────────────
def is_retrieval_needed(query: str) -> bool:
    casual_phrases = [
        "hi", "hello", "hey", "thanks", "thank you",
        "ok", "okay", "bye", "goodbye", "cool", "great"
    ]
    q_stripped = query.strip().lower()
    return not (q_stripped in casual_phrases or any(q_stripped.startswith(p + " ") for p in casual_phrases))


# ── Query Classifier ─────────────────────────────────────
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


# ── API Key Validation Helper ────────────────────────────
def check_api_key_status() -> tuple:
    """Checks if GROQ_API_KEY is present and configured without leaking secrets."""
    load_environment()
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key or key in ["your_new_api_key", "your_groq_api_key_here"]:
        return False, "Missing GROQ_API_KEY"
    return True, "Configured"


# ── Initialize Session State ─────────────────────────────
def init_session_state():
    if "active_view" not in st.session_state:
        st.session_state["active_view"] = "Dashboard"

    if "active_conv_id" not in st.session_state:
        # Check if existing conversations exist, else create one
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

    if "mode" not in st.session_state:
        st.session_state["mode"] = "smart"


# ── Main Application ──────────────────────────────────────
def main():
    init_session_state()
    has_api_key, _ = check_api_key_status()

    # Sync documents from ChromaDB if needed
    all_docs = get_all_documents()
    doc_stats = get_document_stats()
    conv_stats = get_conversation_stats()

    # CSS Styling
    st.markdown("""
    <style>
        .main .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2rem;
            max-width: 1050px;
        }
        .campus-header {
            background: linear-gradient(135deg, #1E3A8A 0%, #172554 100%);
            color: white !important;
            padding: 20px 24px;
            border-radius: 12px;
            margin-bottom: 20px;
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.08);
        }
        .campus-header h1 {
            color: #FFFFFF !important;
            font-size: 1.85rem;
            font-weight: 700;
            margin: 0;
            letter-spacing: -0.02em;
        }
        .campus-header p {
            color: #E2E8F0 !important;
            font-size: 0.95rem;
            margin: 6px 0 0 0;
        }
        .metric-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 18px 20px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.02);
            text-align: left;
        }
        .metric-card .val {
            font-size: 1.8rem;
            font-weight: 700;
            color: #1E3A8A;
            line-height: 1.2;
        }
        .metric-card .lbl {
            font-size: 0.85rem;
            color: #64748B;
            font-weight: 500;
            margin-top: 4px;
        }
        .welcome-card {
            background-color: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 22px;
            margin-bottom: 20px;
            color: #334155;
        }
        .welcome-card h3 {
            color: #1E3A8A;
            margin-top: 0;
            font-weight: 600;
        }
        .prompt-chip {
            background-color: #FFFFFF;
            border: 1px solid #CBD5E1;
            border-radius: 8px;
            padding: 10px 14px;
            font-size: 0.86rem;
            color: #1E293B;
            margin-bottom: 8px;
        }
        .citation-card {
            background-color: #F8FAFC;
            border-left: 4px solid #1E3A8A;
            padding: 10px 14px;
            margin-top: 8px;
            margin-bottom: 8px;
            border-radius: 4px;
            font-size: 0.9rem;
        }
        .query-tag {
            font-size: 0.76rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            font-weight: 700;
            color: #64748B;
            margin-bottom: 4px;
        }
        .nav-btn {
            width: 100%;
            margin-bottom: 4px;
        }
    </style>
    """, unsafe_allow_html=True)

    # ── Sidebar Navigation ──────────────────────────────────
    with st.sidebar:
        st.markdown("### 🎓 CampusAssist AI")
        st.caption("Your Intelligent University Companion")

        # API Key Status Pill
        if not has_api_key:
            st.error("⚠️ **Groq API Key Missing**\nAdd `GROQ_API_KEY` to `.env` file.")
        else:
            st.success("🔒 Groq API Connected", icon="✅")

        st.divider()

        # View Selector
        st.markdown("**Navigation**")
        views = [
            ("📊 Dashboard", "Dashboard"),
            ("📚 Document Hub", "Campus Document Hub"),
            ("💬 AI Assistant", "AI Assistant"),
            ("🎓 Study Tools", "Study Tools"),
            ("🕒 Chat History", "Chat History"),
            ("⚙️ Settings", "Settings")
        ]

        for label, view_key in views:
            is_active = (st.session_state["active_view"] == view_key)
            btn_type = "primary" if is_active else "secondary"
            if st.button(label, key=f"nav_{view_key}", use_container_width=True, type=btn_type):
                st.session_state["active_view"] = view_key
                st.rerun()

        st.divider()

        # Quick Stats in Sidebar
        st.caption(f"📁 **Indexed Documents:** {doc_stats['total_documents']}")
        st.caption(f"📄 **Total Pages:** {doc_stats['total_pages']}")
        st.caption(f"💬 **Active Queries:** {conv_stats['total_questions']}")

        st.divider()

        # Quick Action: New Chat
        if st.button("➕ New Chat Session", use_container_width=True):
            new_id = create_conversation()
            st.session_state["active_conv_id"] = new_id
            st.session_state["messages"] = []
            st.session_state["active_view"] = "AI Assistant"
            st.rerun()

    # Application Header Banner
    st.markdown("""
    <div class="campus-header">
        <h1>🎓 CampusAssist AI</h1>
        <p>Your Intelligent University Companion — Syllabi, Academic Regulations, Handbooks & Guidelines</p>
    </div>
    """, unsafe_allow_html=True)

    active_view = st.session_state["active_view"]

    # ════════════════════════════════════════════════════════
    # VIEW 1: DASHBOARD
    # ════════════════════════════════════════════════════════
    if active_view == "Dashboard":
        st.subheader("📊 Academic Intelligence Dashboard")
        st.caption("Overview of your indexed campus knowledge base and consultation activity.")

        # Metric Cards
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.markdown(f"""
            <div class="metric-card">
                <div class="val">{doc_stats['total_documents']}</div>
                <div class="lbl">Indexed Documents</div>
            </div>
            """, unsafe_allow_html=True)
        with col2:
            st.markdown(f"""
            <div class="metric-card">
                <div class="val">{doc_stats['total_pages']}</div>
                <div class="lbl">Total Document Pages</div>
            </div>
            """, unsafe_allow_html=True)
        with col3:
            st.markdown(f"""
            <div class="metric-card">
                <div class="val">{doc_stats['total_chunks']}</div>
                <div class="lbl">Vector Chunks</div>
            </div>
            """, unsafe_allow_html=True)
        with col4:
            st.markdown(f"""
            <div class="metric-card">
                <div class="val">{conv_stats['total_questions']}</div>
                <div class="lbl">Questions Asked</div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)

        # Quick Actions Grid
        st.markdown("#### ⚡ Quick Actions")
        qa1, qa2, qa3 = st.columns(3)
        with qa1:
            if st.button("💬 Start AI Consultation", use_container_width=True, type="primary"):
                st.session_state["active_view"] = "AI Assistant"
                st.rerun()
        with qa2:
            if st.button("📚 Manage Document Hub", use_container_width=True):
                st.session_state["active_view"] = "Campus Document Hub"
                st.rerun()
        with qa3:
            if st.button("📝 Open Exam Prep Tools", use_container_width=True):
                st.session_state["active_view"] = "Study Tools"
                st.rerun()

        st.divider()

        # Recent Documents & Recent Conversations
        col_docs, col_convs = st.columns(2)

        with col_docs:
            st.markdown("#### 📑 Registered Documents")
            if all_docs:
                for doc in all_docs[:5]:
                    size_kb = f"{doc.get('filesize', 0) / 1024:.1f} KB" if doc.get('filesize', 0) > 0 else "Ready"
                    st.markdown(f"- 📄 **`{doc['filename']}`**  \n  <small style='color: #64748B;'>{doc.get('pages', 1)} page(s) | {doc.get('chunks', 0)} chunks | {size_kb}</small>", unsafe_allow_html=True)
            else:
                st.info("No documents uploaded yet. Go to the Document Hub to index PDFs.")

        with col_convs:
            st.markdown("#### 🕒 Recent Consultations")
            recent_convs = list_conversations()
            if recent_convs:
                for c in recent_convs[:5]:
                    num_msgs = sum(1 for m in c.get("messages", []) if m.get("role") == "user")
                    st.markdown(f"- 💬 **{c.get('title', 'Academic Inquiry')}**  \n  <small style='color: #64748B;'>{num_msgs} question(s) | Updated: {c.get('updated_at', 'N/A')}</small>", unsafe_allow_html=True)
            else:
                st.info("No conversations yet. Start a chat in the AI Assistant.")


    # ════════════════════════════════════════════════════════
    # VIEW 2: CAMPUS DOCUMENT HUB
    # ════════════════════════════════════════════════════════
    elif active_view == "Campus Document Hub":
        st.subheader("📚 Campus Document Hub")
        st.caption("Upload, manage, and inspect your university knowledge base documents.")

        # Multi-file Uploader
        with st.expander("📤 Upload University Documents", expanded=True):
            uploaded_files = st.file_uploader(
                "Choose PDF files (syllabi, academic regulations, handbooks, notices, exam guidelines)",
                type=["pdf"],
                accept_multiple_files=True
            )

            if uploaded_files:
                new_files = [f for f in uploaded_files if not is_document_indexed(f.name)]
                already_indexed = [f.name for f in uploaded_files if is_document_indexed(f.name)]

                if already_indexed:
                    st.info(f"ℹ️ Already indexed: {', '.join(already_indexed)}")

                if new_files:
                    if st.button(f"⚡ Index {len(new_files)} New Document(s)", type="primary"):
                        progress_bar = st.progress(0, text="Indexing documents into ChromaDB...")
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
                            except ValueError as ve:
                                st.error(f"⚠️ {file_name}: {str(ve)}")
                            except Exception as e:
                                st.error(f"❌ Error processing {file_name}: {str(e)}")
                            finally:
                                if tmp_path and os.path.exists(tmp_path):
                                    try:
                                        os.unlink(tmp_path)
                                    except Exception:
                                        pass
                            progress_bar.progress((idx + 1) / total)

                        progress_bar.empty()
                        st.rerun()

        st.markdown("#### 📂 Document Library")
        current_docs = get_all_documents()

        if current_docs:
            for doc in current_docs:
                c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
                with c1:
                    st.markdown(f"📄 **`{doc['filename']}`**")
                    size_str = f"{doc.get('filesize', 0)/1024:.1f} KB" if doc.get('filesize', 0) > 0 else "Synchronized"
                    st.caption(f"Indexed: {doc.get('indexed_at', 'N/A')} | Size: {size_str}")
                with c2:
                    st.markdown(f"**{doc.get('pages', 1)}** page(s)")
                with c3:
                    st.markdown(f"**{doc.get('chunks', 0)}** chunks")
                with c4:
                    if st.button("🗑️ Remove", key=f"del_{doc['filename']}", type="secondary"):
                        deleted = delete_document(doc["filename"])
                        if deleted:
                            st.success(f"Removed `{doc['filename']}` and purged vectors.")
                            st.rerun()
                        else:
                            st.error(f"Could not remove `{doc['filename']}`.")
                st.divider()
        else:
            st.info("No documents are currently indexed. Upload university PDFs above to get started.")


    # ════════════════════════════════════════════════════════
    # VIEW 3: AI ASSISTANT (CONVERSATIONAL RAG)
    # ════════════════════════════════════════════════════════
    elif active_view == "AI Assistant":
        # Mode & Session Bar
        top_col1, top_col2, top_col3 = st.columns([2, 1, 1])
        with top_col1:
            conv = get_conversation(st.session_state["active_conv_id"])
            conv_title = conv.get("title", "Active Consultation") if conv else "Active Consultation"
            st.markdown(f"### 💬 {conv_title}")
        with top_col2:
            mode_toggle = st.toggle("Smart Mode", value=(st.session_state["mode"] == "smart"), help="Smart Mode combines document context with general guidance. Strict Mode limits answers strictly to documents.")
            st.session_state["mode"] = "smart" if mode_toggle else "strict"
        with top_col3:
            if st.button("➕ New Chat", use_container_width=True):
                new_id = create_conversation()
                st.session_state["active_conv_id"] = new_id
                st.session_state["messages"] = []
                st.rerun()

        # Mode explanation banner
        if st.session_state["mode"] == "smart":
            st.markdown(
                '<small style="color: #1E40AF; background: #DBEAFE; padding: 4px 10px; border-radius: 12px; font-weight: 600;">Smart Mode Active</small> '
                '<small style="color: #64748B;">Prioritizes uploaded documents; supplements with general academic explanations where necessary.</small>',
                unsafe_allow_html=True
            )
        else:
            st.markdown(
                '<small style="color: #92400E; background: #FEF3C7; padding: 4px 10px; border-radius: 12px; font-weight: 600;">Strict Mode Active</small> '
                '<small style="color: #64748B;">Answers strictly from uploaded university documents only. Refuses questions outside documents.</small>',
                unsafe_allow_html=True
            )

        st.markdown("<br>", unsafe_allow_html=True)

        # Empty Chat Welcome State
        if not st.session_state["messages"]:
            st.markdown("""
            <div class="welcome-card">
                <h3>Welcome to CampusAssist AI! 🎓</h3>
                <p>Your intelligent university companion is here to help you understand academic documents, explore learning resources, summarize study materials, and get answers to your questions.</p>
                <p><strong>Upload your documents and start exploring.</strong></p>
            </div>
            """, unsafe_allow_html=True)

            st.markdown("#### 💡 Example Academic Questions:")
            qcol1, qcol2 = st.columns(2)
            with qcol1:
                st.markdown('<div class="prompt-chip">📋 <strong>Grading & Passing:</strong> "Summarize the key grading policy and passing criteria."</div>', unsafe_allow_html=True)
                st.markdown('<div class="prompt-chip">📅 <strong>Deadlines & Calendar:</strong> "What are the important dates and examination deadlines?"</div>', unsafe_allow_html=True)
            with qcol2:
                st.markdown('<div class="prompt-chip">📚 <strong>Course Syllabus:</strong> "Explain the prerequisites and main modules covered."</div>', unsafe_allow_html=True)
                st.markdown('<div class="prompt-chip">📝 <strong>Attendance & Eligibility:</strong> "What are the rules regarding minimum attendance?"</div>', unsafe_allow_html=True)

        # Render Conversation Messages
        for idx, msg in enumerate(st.session_state["messages"]):
            role = msg.get("role", "assistant")
            avatar = "🎓" if role == "assistant" else "👤"
            with st.chat_message(role, avatar=avatar):
                st.markdown(msg.get("content", ""))

                # Display Citations if stored with message
                if msg.get("sources"):
                    with st.expander("📚 Verified Source Citations & References", expanded=False):
                        for src in msg["sources"]:
                            st.markdown(
                                f'<div class="citation-card">'
                                f'<strong>📄 {src.get("filename")} — Page {src.get("page")}:</strong><br>'
                                f'<em>"{src.get("snippet")}"</em>'
                                f'</div>',
                                unsafe_allow_html=True
                            )

        # Suggested follow-ups if last message was assistant
        if st.session_state["messages"] and st.session_state["messages"][-1].get("role") == "assistant":
            last_user_msg = next((m.get("content", "") for m in reversed(st.session_state["messages"]) if m.get("role") == "user"), "")
            last_ans = st.session_state["messages"][-1].get("content", "")
            followups = generate_suggested_followups(last_user_msg, last_ans)
            if followups:
                st.caption("💡 **Suggested Follow-Up Inquiries:**")
                f_cols = st.columns(len(followups))
                for f_idx, suggestion in enumerate(followups):
                    with f_cols[f_idx]:
                        if st.button(f"👉 {suggestion}", key=f"fup_{f_idx}", use_container_width=True):
                            st.session_state["suggested_input"] = suggestion
                            st.rerun()

        # Handle Suggested Input
        chat_prompt = st.chat_input("Ask a question about your uploaded university documents...")
        if "suggested_input" in st.session_state and st.session_state["suggested_input"]:
            chat_prompt = st.session_state.pop("suggested_input")

        # Chat Processing
        if chat_prompt:
            if not has_api_key:
                st.error("⚠️ **Groq API Key Missing:** Please add `GROQ_API_KEY=your_key` to your `.env` file before querying.")
            elif doc_stats["total_documents"] == 0:
                st.warning("⚠️ **No Documents Uploaded:** Please upload at least one university PDF document in the Document Hub.")
            else:
                # Append user question
                st.session_state["messages"].append({"role": "user", "content": chat_prompt})
                with st.chat_message("user", avatar="👤"):
                    st.markdown(chat_prompt)

                with st.chat_message("assistant", avatar="🎓"):
                    query_type = classify_query(chat_prompt)
                    format_instructions = FORMAT_INSTRUCTIONS.get(query_type, FORMAT_INSTRUCTIONS["general"])
                    st.markdown(f'<div class="query-tag">Query Category: {query_type.upper()}</div>', unsafe_allow_html=True)

                    response_container = st.empty()
                    full_text = ""
                    error_occurred = False
                    retrieved_citations = []

                    with st.spinner("Analyzing university documents..."):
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

                            # Fetch source citations
                            if is_retrieval_needed(chat_prompt):
                                raw_sources = retriever.invoke(chat_prompt)
                                retrieved_citations = format_source_citations(raw_sources)

                                if retrieved_citations:
                                    with st.expander("📚 Verified Source Citations & References", expanded=False):
                                        for src in retrieved_citations:
                                            st.markdown(
                                                f'<div class="citation-card">'
                                                f'<strong>📄 {src["filename"]} — Page {src["page"]}:</strong><br>'
                                                f'<em>"{src["snippet"]}"</em>'
                                                f'</div>',
                                                unsafe_allow_html=True
                                            )

                        except ValueError as ve:
                            error_msg = f"⚠️ Configuration Error: {str(ve)}"
                            response_container.error(error_msg)
                            full_text = error_msg
                            error_occurred = True
                        except Exception as e:
                            err_str = str(e)
                            if "401" in err_str or "invalid_api_key" in err_str:
                                error_msg = "⚠️ Authentication Failed: Invalid Groq API Key."
                            elif "429" in err_str:
                                error_msg = "⚠️ Rate Limit Reached: Groq API limit reached. Please wait a moment."
                            else:
                                error_msg = f"⚠️ Generation error: {err_str}"
                            response_container.error(error_msg)
                            full_text = error_msg
                            error_occurred = True

                # Save assistant message with citations
                st.session_state["messages"].append({
                    "role": "assistant",
                    "content": full_text,
                    "sources": retrieved_citations
                })

                # Persist updated conversation
                update_conversation(st.session_state["active_conv_id"], st.session_state["messages"])
                st.rerun()

        # Chat Action Bar
        if st.session_state["messages"]:
            st.divider()
            bcol1, bcol2, bcol3 = st.columns([1, 1, 2])
            with bcol1:
                export_txt = export_conversation_to_txt(
                    st.session_state["active_conv_id"],
                    [d["filename"] for d in all_docs]
                )
                st.download_button(
                    label="📥 Export Transcript (.txt)",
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
    # VIEW 4: STUDY TOOLS
    # ════════════════════════════════════════════════════════
    elif active_view == "Study Tools":
        st.subheader("🎓 Smart Academic & Exam Preparation Tools")
        st.caption("AI-powered study aids grounded directly in your uploaded university documents.")

        if doc_stats["total_documents"] == 0:
            st.warning("⚠️ No documents found. Please upload university documents in the Document Hub to use study tools.")
        else:
            # Document Selector
            doc_options = ["All Documents"] + [d["filename"] for d in all_docs]
            selected_doc = st.selectbox("Select Target Document:", doc_options)

            tab_summary, tab_exam, tab_extract, tab_mentor = st.tabs([
                "📑 Document Summarizer",
                "🎯 Exam Preparation",
                "🔍 Key Info Extractor",
                "💡 Concept Explainer"
            ])

            # Tab A: Document Summarizer
            with tab_summary:
                st.markdown("#### 📑 Academic Document Summarizer")
                st.caption("Generate structured executive summaries, module breakdowns, and core policies.")
                if st.button("✨ Generate Summary", key="btn_summary", type="primary"):
                    with st.spinner("Analyzing document structure and synthesizing summary..."):
                        summary_res = academic_tools.generate_document_summary(filename=selected_doc)
                        st.markdown(summary_res)

            # Tab B: Exam Preparation Assistant
            with tab_exam:
                st.markdown("#### 🎯 Exam Preparation Assistant")
                st.caption("Generate practice questions, revision sheets, and MCQs grounded in uploaded study material.")
                prep_kind = st.radio(
                    "Select Practice Mode:",
                    ["Multiple Choice Questions (MCQs)", "Short & Long Answer Questions", "Quick Revision Sheet / Flashcards"],
                    horizontal=True
                )
                prep_map = {
                    "Multiple Choice Questions (MCQs)": "mcq",
                    "Short & Long Answer Questions": "short_long",
                    "Quick Revision Sheet / Flashcards": "revision_notes"
                }
                if st.button("📝 Generate Practice Material", key="btn_exam", type="primary"):
                    with st.spinner("Formulating grounded practice questions and marking keys..."):
                        exam_res = academic_tools.generate_exam_preparation(
                            filename=selected_doc,
                            prep_type=prep_map[prep_kind]
                        )
                        st.markdown(exam_res)

            # Tab C: Key Information Extractor
            with tab_extract:
                st.markdown("#### 🔍 Key Academic Information Extractor")
                st.caption("Extract important dates, deadlines, course details, and examination eligibility rules.")
                if st.button("📌 Extract Key Information", key="btn_extract", type="primary"):
                    with st.spinner("Extracting structured deadlines and academic guidelines..."):
                        info_res = academic_tools.extract_key_information(filename=selected_doc)
                        st.markdown(info_res)

            # Tab D: Concept Explainer
            with tab_mentor:
                st.markdown("#### 💡 Study Mentor & Concept Explainer")
                st.caption("Get step-by-step explanations and real-world campus examples for complex concepts.")
                concept_input = st.text_input("Enter the academic term, theory, or regulation to explain:")
                if st.button("🧠 Explain Concept", key="btn_explain", type="primary"):
                    if concept_input.strip():
                        with st.spinner(f"Formulating plain-language explanation for '{concept_input}'..."):
                            explain_res = academic_tools.explain_concept_in_depth(
                                concept=concept_input.strip(),
                                filename=selected_doc
                            )
                            st.markdown(explain_res)
                    else:
                        st.warning("Please enter a concept or term to explain.")


    # ════════════════════════════════════════════════════════
    # VIEW 5: CHAT HISTORY
    # ════════════════════════════════════════════════════════
    elif active_view == "Chat History":
        st.subheader("🕒 Previous Consultations")
        st.caption("Browse, resume, or export your past academic sessions.")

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
                    if st.button("📂 Resume", key=f"res_{c['id']}", use_container_width=True):
                        st.session_state["active_conv_id"] = c["id"]
                        st.session_state["messages"] = c.get("messages", [])
                        st.session_state["active_view"] = "AI Assistant"
                        st.rerun()
                with c_col4:
                    if st.button("🗑️ Delete", key=f"del_conv_{c['id']}", use_container_width=True):
                        delete_conversation(c["id"])
                        if st.session_state["active_conv_id"] == c["id"]:
                            new_id = create_conversation()
                            st.session_state["active_conv_id"] = new_id
                            st.session_state["messages"] = []
                        st.rerun()
                st.divider()

            if st.button("🧹 Clear All Stored History", type="secondary"):
                clear_all_conversations()
                new_id = create_conversation()
                st.session_state["active_conv_id"] = new_id
                st.session_state["messages"] = []
                st.rerun()
        else:
            st.info("No saved consultations found. Start a new chat in the AI Assistant.")


    # ════════════════════════════════════════════════════════
    # VIEW 6: SETTINGS & SYSTEM DIAGNOSTICS
    # ════════════════════════════════════════════════════════
    elif active_view == "Settings":
        st.subheader("⚙️ System Architecture & Configuration")
        st.caption("Inspect runtime parameters and component status.")

        st.markdown("#### 🔒 Security & API Status")
        st.markdown(f"- **Groq API Key:** {'Configured (Protected in `.env`)' if has_api_key else 'Missing'}")
        st.markdown(f"- **LLM Engine:** `{get_groq_model_name()}` (Groq High-Speed Inference)")

        st.divider()

        st.markdown("#### 🧠 RAG & AI Components")
        st.markdown("- **Dense Embeddings:** `all-MiniLM-L6-v2` (HuggingFace SentenceTransformers)")
        st.markdown("- **Cross-Encoder Reranker:** `BAAI/bge-reranker-base`")
        st.markdown(f"- **Vector Store:** `ChromaDB Persistent` ({doc_stats['total_chunks']} chunks stored)")
        st.markdown("- **Retrieval Strategy:** Maximal Marginal Relevance (MMR) + Cross-Encoder Precision Reranker")

        st.divider()

        st.markdown("#### 📁 File Paths & Storage")
        st.markdown(f"- **Storage Directory:** `{os.path.join(SCRIPT_DIR, 'data')}`")
        st.markdown(f"- **Vector Database Directory:** `{os.path.join(SCRIPT_DIR, 'chroma_db')}`")


if __name__ == "__main__":
    main()
