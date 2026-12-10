from fastapi import APIRouter, Depends, UploadFile, File, Form, BackgroundTasks, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.core.dependencies import get_current_user, require_workspace_access, log_audit_event, set_rls_user_context
from backend.core.security import create_signed_file_token, verify_signed_file_token, sanitize_filename
from backend.db.database import get_db
from backend.db.models import User, Document, DocumentChunk, DocumentProcessingJob
from backend.services.document_service import (
    create_and_queue_document,
    process_document_job,
    delete_document_completely,
)
from backend.services.storage_service import storage_service

router = APIRouter(prefix="/documents", tags=["Documents"])


class RenameDocumentRequest(BaseModel):
    filename: str
    collection_name: str | None = None


def _serialize_doc(doc: Document, job: DocumentProcessingJob | None = None) -> dict:
    return {
        "id": doc.id,
        "workspace_id": doc.workspace_id,
        "filename": doc.filename,
        "file_size": doc.file_size,
        "sha256_hash": doc.sha256_hash,
        "page_count": doc.page_count,
        "chunk_count": doc.chunk_count,
        "collection_name": doc.collection_name,
        "status": doc.status,
        "error_message": doc.error_message,
        "job_stage": job.stage if job else doc.status,
        "created_at": doc.created_at.isoformat(),
    }


@router.get("")
def list_documents(
    workspace_id: str | None = None,
    search: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Document).filter(Document.owner_id == current_user.id)
    if workspace_id:
        require_workspace_access(db, workspace_id, current_user)
        q = q.filter(Document.workspace_id == workspace_id)
    if search:
        q = q.filter(Document.filename.ilike(f"%{search.strip()}%"))

    docs = q.order_by(Document.created_at.desc()).all()
    return {"documents": [_serialize_doc(d) for d in docs]}


@router.post("/upload", status_code=201)
async def upload_document(
    background_tasks: BackgroundTasks,
    workspace_id: str = Form(...),
    sync: bool = Form(False),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user, require_write=True)
    raw_bytes = await file.read()
    try:
        doc, job = create_and_queue_document(
            db=db,
            owner_id=current_user.id,
            workspace_id=workspace_id,
            raw_filename=file.filename or "document.pdf",
            raw_bytes=raw_bytes,
            background_tasks=background_tasks,
            process_sync=sync,
        )
        payload = _serialize_doc(doc, job)
        if not sync:
            return JSONResponse(status_code=202, content=payload)
        return payload
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/{document_id}")
def get_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id, Document.owner_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    job = (
        db.query(DocumentProcessingJob)
        .filter(DocumentProcessingJob.document_id == doc.id)
        .order_by(DocumentProcessingJob.created_at.desc())
        .first()
    )
    return _serialize_doc(doc, job)


@router.get("/{document_id}/chunks")
def get_document_chunks(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id, Document.owner_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == doc.id, DocumentChunk.owner_id == current_user.id)
        .order_by(DocumentChunk.chunk_index.asc())
        .all()
    )
    return {
        "document_id": doc.id,
        "filename": doc.filename,
        "chunks": [
            {"chunk_index": c.chunk_index, "page_number": c.page_number, "content": c.content}
            for c in chunks
        ],
    }


@router.post("/{document_id}/signed-url")
def get_signed_download_url(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id, Document.owner_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    token, exp = create_signed_file_token(doc.id, current_user.id)
    return {
        "download_path": f"/api/v1/documents/{doc.id}/download?token={token}&uid={current_user.id}",
        "expires_at": exp,
    }


@router.get("/{document_id}/download")
def download_private_document(
    document_id: str,
    token: str = Query(...),
    uid: str = Query(...),
    db: Session = Depends(get_db),
):
    """Serves private PDF only with valid short-lived HMAC signed token bound to owning user."""
    if not verify_signed_file_token(document_id, uid, token):
        raise HTTPException(status_code=403, detail="Invalid or expired signed document access token.")
    set_rls_user_context(db, uid)
    doc = db.query(Document).filter(Document.id == document_id, Document.owner_id == uid).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    local_path = storage_service.get_local_path(doc.storage_key)
    return FileResponse(path=str(local_path), filename=doc.filename, media_type="application/pdf")


@router.patch("/{document_id}")
def rename_document(
    document_id: str,
    payload: RenameDocumentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id, Document.owner_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    doc.filename = sanitize_filename(payload.filename)
    if payload.collection_name is not None:
        doc.collection_name = payload.collection_name.strip()[:120]
    db.commit()
    db.refresh(doc)
    return _serialize_doc(doc)


@router.post("/{document_id}/retry")
def retry_document_processing(
    document_id: str,
    background_tasks: BackgroundTasks,
    sync: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id, Document.owner_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    job = DocumentProcessingJob(document_id=doc.id, owner_id=current_user.id, status="uploaded", stage="retrying")
    db.add(job)
    doc.status = "uploaded"
    doc.error_message = None
    db.commit()
    db.refresh(job)
    if sync:
        process_document_job(str(doc.id), str(job.id), owner_id=str(current_user.id))
        db.refresh(doc)
        db.refresh(job)
        return _serialize_doc(doc, job)
    background_tasks.add_task(process_document_job, str(doc.id), str(job.id), str(current_user.id))
    return JSONResponse(status_code=202, content=_serialize_doc(doc, job))


@router.delete("/{document_id}")
def delete_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id, Document.owner_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    purged_vectors = delete_document_completely(db, doc)
    return {"message": "Document and its vectors permanently deleted.", "deleted_vectors": purged_vectors}
