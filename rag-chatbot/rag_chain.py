import os
import sys

# ── Ensure current script directory is in sys.path ────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from dotenv import load_dotenv, find_dotenv

from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_groq import ChatGroq
from langchain_community.vectorstores import Chroma

from langchain.chains import create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain.chains.history_aware_retriever import create_history_aware_retriever

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.runnables import RunnableLambda

from sentence_transformers import CrossEncoder
import chromadb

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

# Persistent ChromaDB Directory
CHROMA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chroma_db")


def get_groq_api_key() -> str:
    """
    Safely retrieves and validates GROQ_API_KEY from environment variables.
    Does NOT print, expose, or log the key.
    """
    load_environment()
    key = os.getenv("GROQ_API_KEY")
    if not key or not key.strip() or key.strip() in ["your_new_api_key", "your_groq_api_key_here"]:
        raise ValueError(
            "GROQ_API_KEY is missing or unconfigured. Please create a .env file with GROQ_API_KEY=your_key."
        )
    return key.strip()


def get_groq_model_name() -> str:
    """
    Retrieves the Groq model name.
    Defaults to 'openai/gpt-oss-120b', which is active and verified on Groq.
    Can be overridden via GROQ_MODEL environment variable.
    """
    return os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()


# ── Load Heavy AI Models ONCE at Module Level (Thread-Safe) ──
print("[CampusAssist AI] Loading reranker model (BAAI/bge-reranker-base)...")
_RERANKER = CrossEncoder("BAAI/bge-reranker-base")

print("[CampusAssist AI] Loading embedding model (all-MiniLM-L6-v2)...")
_EMBEDDINGS = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")

print("[CampusAssist AI] Models loaded successfully.")


# ── Reranker ─────────────────────────────────────────────
def rerank_documents(query: str, docs: list, top_k: int = 5) -> list:
    """Reranks retrieved candidate chunks using BGE CrossEncoder for higher precision."""
    if not docs:
        return []
    pairs = [(query, doc.page_content) for doc in docs]
    scores = _RERANKER.predict(pairs)
    ranked = sorted(zip(docs, scores), key=lambda x: x[1], reverse=True)
    return [doc for doc, _ in ranked[:top_k]]


def create_rerank_retriever(base_retriever):
    """Wraps base retriever with the cross-encoder reranker in a LangChain RunnableLambda."""
    def rerank_fn(query: str):
        docs = base_retriever.invoke(query)
        return rerank_documents(query, docs) if docs else []
    return RunnableLambda(rerank_fn)


def format_source_citations(sources: list) -> list:
    """
    Formats retrieved documents into clean, transparent citation objects
    with filename, page number, and snippet.
    """
    citations = []
    if not sources:
        return citations

    for rank, doc in enumerate(sources, start=1):
        raw_source = doc.metadata.get("source", "Campus Document")
        file_name = os.path.basename(raw_source)
        raw_page = doc.metadata.get("page", None)
        
        # 0-indexed to 1-indexed conversion if integer
        if raw_page is not None:
            try:
                page_num = int(raw_page) + 1
            except (ValueError, TypeError):
                page_num = str(raw_page)
        else:
            page_num = "N/A"

        snippet = doc.page_content.strip().replace("\n", " ")
        if len(snippet) > 280:
            snippet = snippet[:280] + "..."

        citations.append({
            "rank": rank,
            "filename": file_name,
            "page": page_num,
            "snippet": snippet
        })
    return citations


# ── Main Chain Loader ─────────────────────────────────────
def load_qa_chain(chat_history: list, mode: str = "smart"):
    """
    Initializes the CampusAssist AI RAG chain:
    1. Validates Groq API credentials.
    2. Connects to ChromaDB vector store.
    3. Builds MMR retriever and cross-encoder reranker.
    4. Constructs history-aware conversational query rewriter.
    5. Assembles document QA chain with academic campus prompts.
    """
    # Validate API key securely
    api_key = get_groq_api_key()
    model_name = get_groq_model_name()

    vectordb = Chroma(
        persist_directory=CHROMA_DIR,
        embedding_function=_EMBEDDINGS
    )

    # Dynamic k and fetch_k based on actual vector count to suppress Chroma warnings
    try:
        client = chromadb.PersistentClient(path=CHROMA_DIR)
        col = client.get_collection("langchain")
        total_items = col.count()
    except Exception:
        total_items = 20

    fetch_k = min(40, max(1, total_items))
    k = min(20, max(1, total_items))

    base_retriever = vectordb.as_retriever(
        search_type="mmr",
        search_kwargs={"k": k, "fetch_k": fetch_k}
    )

    retriever = create_rerank_retriever(base_retriever)

    # ── Build chat history for LangChain ──────────────────
    history = []
    for msg in chat_history:
        if msg.get("role") == "user":
            history.append(HumanMessage(content=msg.get("content", "")))
        elif msg.get("role") == "assistant":
            history.append(AIMessage(content=msg.get("content", "")))

    # ── LLM (ChatGroq with verified model and secure key) ──
    try:
        llm = ChatGroq(
            model=model_name,
            temperature=0.2,
            groq_api_key=api_key
        )
    except Exception as e:
        fallback_model = "openai/gpt-oss-120b"
        if model_name != fallback_model:
            llm = ChatGroq(
                model=fallback_model,
                temperature=0.2,
                groq_api_key=api_key
            )
        else:
            raise e

    # ── History-Aware Query Rewriter ──────────────────────
    contextualize_q_prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            "You are an academic query rewriter for CampusAssist AI. "
            "Given a student chat history and the latest question which might reference previous context, "
            "reformulate it into a clear, standalone university inquiry that can be understood without the conversation history. "
            "Do NOT answer the question; only return the reformulated question."
        ),
        MessagesPlaceholder("chat_history"),
        ("human", "{input}")
    ])

    history_aware_retriever = create_history_aware_retriever(
        llm, retriever, contextualize_q_prompt
    )

    # ── Academic Campus Prompts ───────────────────────────
    if mode == "strict":
        system_prompt = (
            "You are CampusAssist AI — an intelligent university companion and academic document assistant.\n\n"
            "STRICT MODE RULES:\n"
            "1. Answer ONLY using the verified context from the uploaded campus documents below "
            "(such as academic regulations, course syllabi, examination guidelines, student handbooks, university notices, and placement guides).\n"
            "2. Do NOT extrapolate, assume, or invent official university policies, deadlines, rules, fees, or requirements.\n"
            "3. If the answer is present in the context, formulate a factual, accurate response grounded directly in the text.\n"
            "4. If the answer cannot be found in the context, you MUST explicitly state:\n"
            "   \"This specific information is not found in the uploaded campus documents. Please consult your official university department or academic advisor for verified policy details.\"\n\n"
            "Query category: {query_type}\n\n"
            "{format_instructions}\n\n"
            "Verified Context from uploaded documents:\n{context}"
        )
    else:
        system_prompt = (
            "You are CampusAssist AI — Your Intelligent University Companion.\n\n"
            "SMART MODE RULES:\n"
            "1. Prioritize the provided context from uploaded campus documents to answer accurately and clearly.\n"
            "2. When answering directly from the documents, deliver a structured and precise explanation.\n"
            "3. If the context is insufficient for a general academic concept, definition, or study tip, you may supplement with general academic guidance, "
            "but you MUST explicitly flag that portion with:\n"
            "   \"*(Note: Based on general academic knowledge — please verify institution-specific rules in your university's official notice.)*\"\n"
            "4. Never invent or guess official university-specific deadlines, examination dates, fee amounts, or institutional rules.\n\n"
            "Query category: {query_type}\n\n"
            "{format_instructions}\n\n"
            "Verified Context from uploaded documents:\n{context}"
        )

    qa_prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        MessagesPlaceholder("chat_history"),
        ("human", "{input}")
    ])

    question_answer_chain = create_stuff_documents_chain(llm, qa_prompt)
    rag_chain = create_retrieval_chain(history_aware_retriever, question_answer_chain)

    return rag_chain, retriever, history
