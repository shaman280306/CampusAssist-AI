import hashlib
from datetime import datetime, timezone
from fastapi import BackgroundTasks
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy.orm import Session

from backend.core.config import get_settings
from backend.core.security import sanitize_filename, validate_pdf_bytes
from backend.core.dependencies import log_audit_event, record_usage, set_rls_user_context
from backend.db.database import SessionLocal
from backend.db.models import Document, DocumentChunk, DocumentProcessingJob
from backend.services.storage_service import storage_service
from backend.services.vector_service import vector_service


def _infer_collection(filename: str) -> str:
    low = filename.lower()
    if any(k in low for k in ["regulat", "ordinance", "policy", "handbook"]):
        return "Academic Regulations"
    if any(k in low for k in ["syllab", "curricul", "course"]):
        return "Course Syllabi"
    if any(k in low for k in ["experiment", "lab", "practical"]):
        return "Lab & Experiment Manuals"
    if any(k in low for k in ["exam", "date", "notice", "calendar"]):
        return "Examination Guidelines"
    if any(k in low for k in ["paper", "research", "ieee", "journal"]):
        return "Research Papers"
    return "General Academic Material"


def create_and_queue_document(
    db: Session,
    owner_id: str,
    workspace_id: str,
    raw_filename: str,
    raw_bytes: bytes,
    background_tasks: BackgroundTasks | None = None,
    process_sync: bool = False,
) -> tuple[Document, DocumentProcessingJob]:
    """
    Validates upload, deduplicates via SHA-256 within workspace,
    stores file in private object storage, creates DB records,
    and dispatches indexing pipeline.
    """
    settings = get_settings()
    validate_pdf_bytes(raw_bytes)

    doc_count = db.query(Document).filter(Document.owner_id == owner_id).count()
    if doc_count >= settings.MAX_DOCS_PER_USER:
        raise ValueError(f"Document quota limit ({settings.MAX_DOCS_PER_USER}) reached.")

    safe_name = sanitize_filename(raw_filename)
    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()

    existing = (
        db.query(Document)
        .filter(
            Document.owner_id == owner_id,
            Document.workspace_id == workspace_id,
            Document.sha256_hash == sha256_hash,
        )
        .first()
    )
    if existing:
        raise ValueError(f"Duplicate document: '{existing.filename}' is already indexed in this workspace.")

    doc = Document(
        owner_id=owner_id,
        workspace_id=workspace_id,
        filename=safe_name,
        storage_key="",
        mime_type="application/pdf",
        file_size=len(raw_bytes),
        sha256_hash=sha256_hash,
        collection_name=_infer_collection(safe_name),
        status="uploaded",
    )
    db.add(doc)
    db.flush()

    storage_key = storage_service.store_bytes(owner_id, doc.id, safe_name, raw_bytes)
    doc.storage_key = storage_key

    job = DocumentProcessingJob(
        document_id=doc.id,
        owner_id=owner_id,
        status="uploaded",
        stage="queued",
        attempts=0,
    )
    db.add(job)
    db.commit()
    db.refresh(doc)
    db.refresh(job)

    log_audit_event(db, owner_id, "document_uploaded", "document", doc.id, f"Uploaded {safe_name}")
    record_usage(db, owner_id, "document_upload", storage_bytes=len(raw_bytes))

    if process_sync or background_tasks is None:
        process_document_job(str(doc.id), str(job.id), owner_id=str(owner_id))
        db.refresh(doc)
        db.refresh(job)
    else:
        background_tasks.add_task(process_document_job, str(doc.id), str(job.id), str(owner_id))

    return doc, job


def process_document_job(document_id: str, job_id: str, owner_id: str | None = None) -> None:
    """
    Executes the full PDF processing lifecycle with genuine status updates:
    validating -> extracting -> chunking -> embedding -> indexing -> completed (or failed).
    Preserves original PDF page metadata on every chunk.
    """
    db = SessionLocal()
    try:
        if owner_id:
            set_rls_user_context(db, owner_id)
        doc = db.query(Document).filter(Document.id == str(document_id)).first()
        job = db.query(DocumentProcessingJob).filter(DocumentProcessingJob.id == str(job_id)).first()
        if not doc or not job:
            return
        set_rls_user_context(db, doc.owner_id)

        # Idempotency guard: do not double-index completed docs
        if doc.status == "completed" and doc.chunk_count > 0:
            return

        job.attempts += 1
        job.started_at = datetime.now(timezone.utc)

        def set_stage(stage_name: str):
            doc.status = stage_name
            job.status = stage_name
            job.stage = stage_name
            db.commit()

        set_stage("validating")
        pdf_path = storage_service.get_local_path(doc.storage_key)

        set_stage("extracting")
        loader = PyPDFLoader(str(pdf_path))
        pages = loader.load()
        if not pages:
            raise ValueError("No pages could be extracted from this PDF. It may be corrupted or empty.")

        total_text = "".join(p.page_content.strip() for p in pages)
        if not total_text:
            raise ValueError(
                "No extractable text found. This PDF appears to be scanned/image-only or password-protected."
            )

        set_stage("chunking")
        splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=150)
        split_docs = splitter.split_documents(pages)
        if not split_docs:
            raise ValueError("Document produced zero indexable text chunks.")

        chunk_records = []
        for idx, sd in enumerate(split_docs):
            raw_page = sd.metadata.get("page", None)
            try:
                page_idx = int(raw_page) if raw_page is not None else None
            except (ValueError, TypeError):
                page_idx = None

            chunk_records.append(
                {
                    "chunk_index": idx,
                    "page_number": page_idx,
                    "content": sd.page_content,
                }
            )

        set_stage("embedding")
        set_stage("indexing")
        vector_ids = vector_service.index_chunks(
            owner_id=doc.owner_id,
            workspace_id=doc.workspace_id,
            document_id=doc.id,
            filename=doc.filename,
            chunks=chunk_records,
        )

        # Clear any stale partial chunks before saving
        db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete()
        for rec, vec_id in zip(chunk_records, vector_ids):
            page_one_based = (rec["page_number"] + 1) if rec["page_number"] is not None else None
            db.add(
                DocumentChunk(
                    document_id=doc.id,
                    owner_id=doc.owner_id,
                    workspace_id=doc.workspace_id,
                    chunk_index=rec["chunk_index"],
                    page_number=page_one_based,
                    content=rec["content"],
                    vector_id=vec_id,
                )
            )

        doc.page_count = len(pages)
        doc.chunk_count = len(chunk_records)
        doc.error_message = None
        doc.status = "completed"

        job.status = "completed"
        job.stage = "completed"
        job.error_message = None
        job.completed_at = datetime.now(timezone.utc)
        db.commit()

    except Exception as exc:
        db.rollback()
        doc = db.query(Document).filter(Document.id == document_id).first()
        job = db.query(DocumentProcessingJob).filter(DocumentProcessingJob.id == job_id).first()
        err_msg = str(exc)
        if doc:
            doc.status = "failed"
            doc.error_message = err_msg
        if job:
            job.status = "failed"
            job.stage = "failed"
            job.error_message = err_msg
            job.completed_at = datetime.now(timezone.utc)
        db.commit()
    finally:
        db.close()


def delete_document_completely(db: Session, doc: Document) -> int:
    """Safely purges a single document's vectors, private storage file, and DB rows."""
    doc.status = "deleting"
    db.commit()

    deleted_vectors = vector_service.delete_document_vectors(doc.owner_id, doc.id)
    storage_service.delete_object(doc.storage_key)

    doc_id = doc.id
    owner_id = doc.owner_id
    filename = doc.filename

    db.delete(doc)
    db.commit()
    log_audit_event(db, owner_id, "document_deleted", "document", doc_id, f"Deleted {filename}")
    return deleted_vectors
