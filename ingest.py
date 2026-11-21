import os
import sys

# ── Ensure current script directory is in sys.path ────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from dotenv import load_dotenv, find_dotenv
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma

from document_manager import add_document_to_registry, is_document_indexed, compute_file_hash

# ── Safe Environment Loading ─────────────────────────────
def load_environment():
    """Locate and load .env from current working dir, script dir, or parent dirs."""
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

# Consistent persistent directory for ChromaDB
CHROMA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chroma_db")

# Cache embeddings locally in ingest module if needed
_INGEST_EMBEDDINGS = None

def get_ingest_embeddings():
    """Reuses HuggingFaceEmbeddings instance to avoid redundant model loading."""
    global _INGEST_EMBEDDINGS
    if _INGEST_EMBEDDINGS is None:
        try:
            from rag_chain import _EMBEDDINGS
            _INGEST_EMBEDDINGS = _EMBEDDINGS
        except Exception:
            _INGEST_EMBEDDINGS = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
    return _INGEST_EMBEDDINGS


def ingest_pdf(pdf_path: str, original_filename: str = None, embeddings=None, check_duplicate: bool = False):
    """
    Ingests a university PDF document:
    1. Validates file existence and size.
    2. Computes SHA-256 hash and checks for duplicates if requested.
    3. Extracts text using PyPDFLoader.
    4. Preserves original document filename in metadata.
    5. Chunks text using RecursiveCharacterTextSplitter.
    6. Indexes embeddings into ChromaDB vector store.
    7. Registers metadata into the persistent document registry.
    """
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF file not found at path: {pdf_path}")

    file_size = os.path.getsize(pdf_path)
    if file_size == 0:
        raise ValueError("The uploaded PDF file is empty (0 bytes).")

    display_name = original_filename or os.path.basename(pdf_path)
    file_hash = compute_file_hash(pdf_path)

    # Check for duplicate indexing
    if check_duplicate and is_document_indexed(display_name, file_hash=file_hash):
        raise ValueError(f"'{display_name}' is already indexed in the Campus Document Hub.")

    print(f"[CampusAssist AI] Loading document: {display_name} ({file_size} bytes, SHA-256: {file_hash[:8]})...")

    try:
        loader = PyPDFLoader(pdf_path)
        documents = loader.load()
    except Exception as e:
        raise ValueError(f"Failed to read or parse PDF '{display_name}': {str(e)}")

    if not documents:
        raise ValueError(f"No pages could be extracted from '{display_name}'. The file may be empty or corrupted.")

    # Check for extractable text content across all pages
    total_text = "".join(doc.page_content.strip() for doc in documents)
    if not total_text:
        raise ValueError(
            f"'{display_name}' does not contain extractable text. "
            "It may be a scanned or image-only PDF without OCR, or password-protected."
        )

    # Preserve the original filename in document metadata for accurate citations
    for doc in documents:
        doc.metadata["source"] = display_name
        if "page" in doc.metadata:
            try:
                doc.metadata["page"] = int(doc.metadata["page"])
            except (ValueError, TypeError):
                doc.metadata["page"] = 0

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=150
    )
    chunks = splitter.split_documents(documents)
    print(f"[CampusAssist AI] Split '{display_name}' into {len(chunks)} chunks across {len(documents)} pages")

    if not chunks:
        raise ValueError(f"No text chunks could be generated for '{display_name}'.")

    # Use shared embeddings if not provided
    embedding_func = embeddings or get_ingest_embeddings()

    os.makedirs(CHROMA_DIR, exist_ok=True)
    vectordb = Chroma.from_documents(
        documents=chunks,
        embedding=embedding_func,
        persist_directory=CHROMA_DIR
    )

    # Add to persistent registry
    add_document_to_registry(
        filename=display_name,
        filesize=file_size,
        page_count=len(documents),
        chunk_count=len(chunks),
        file_hash=file_hash
    )

    print(f"[CampusAssist AI] Successfully indexed '{display_name}' into ChromaDB at {CHROMA_DIR}")
    return vectordb


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        ingest_pdf(sys.argv[1])
    else:
        print("Usage: python ingest.py <path_to_pdf>")
