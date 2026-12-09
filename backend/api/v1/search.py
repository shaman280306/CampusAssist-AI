from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.core.dependencies import get_current_user, require_workspace_access
from backend.db.database import get_db
from backend.db.models import User, Document, Conversation, StudyNote, FlashcardDeck, Workspace
from backend.services.vector_service import vector_service

router = APIRouter(prefix="/search", tags=["CampusMind & Global Search"])


@router.get("/semantic")
def campusmind_semantic_search(
    q: str = Query(..., min_length=1),
    workspace_id: str | None = None,
    document_id: str | None = None,
    top_k: int = Query(default=6, ge=1, le=20),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Tenant-isolated semantic vector search via ChromaDB + CrossEncoder reranking."""
    if workspace_id:
        require_workspace_access(db, workspace_id, current_user)

    doc_ids = [document_id] if document_id else None
    results = vector_service.query_user_vectors(
        owner_id=current_user.id,
        query=q.strip(),
        workspace_id=workspace_id,
        document_ids=doc_ids,
        top_k=max(top_k * 2, 10),
        rerank_top_k=top_k,
    )
    return {"query": q, "count": len(results), "results": results}


@router.get("/global")
def global_search(
    q: str = Query(..., min_length=1),
    scope: str = Query(default="all"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Searches exclusively across the authenticated user's authorized resources."""
    term = f"%{q.strip()}%"
    results = {"documents": [], "conversations": [], "notes": [], "flashcard_decks": [], "workspaces": []}

    if scope in {"all", "documents"}:
        docs = (
            db.query(Document)
            .filter(Document.owner_id == current_user.id, Document.filename.ilike(term))
            .limit(10)
            .all()
        )
        results["documents"] = [{"id": d.id, "filename": d.filename, "workspace_id": d.workspace_id, "status": d.status} for d in docs]

    if scope in {"all", "conversations"}:
        convs = (
            db.query(Conversation)
            .filter(Conversation.owner_id == current_user.id, Conversation.title.ilike(term))
            .limit(10)
            .all()
        )
        results["conversations"] = [{"id": c.id, "title": c.title, "workspace_id": c.workspace_id} for c in convs]

    if scope in {"all", "notes"}:
        notes = (
            db.query(StudyNote)
            .filter(
                StudyNote.owner_id == current_user.id,
                (StudyNote.title.ilike(term) | StudyNote.content.ilike(term) | StudyNote.subject.ilike(term)),
            )
            .limit(10)
            .all()
        )
        results["notes"] = [{"id": n.id, "title": n.title, "subject": n.subject, "workspace_id": n.workspace_id} for n in notes]

    if scope in {"all", "study"}:
        decks = (
            db.query(FlashcardDeck)
            .filter(FlashcardDeck.owner_id == current_user.id, FlashcardDeck.title.ilike(term))
            .limit(10)
            .all()
        )
        results["flashcard_decks"] = [{"id": d.id, "title": d.title, "workspace_id": d.workspace_id} for d in decks]

    if scope in {"all", "workspaces"}:
        wss = (
            db.query(Workspace)
            .filter(Workspace.owner_id == current_user.id, Workspace.name.ilike(term))
            .limit(10)
            .all()
        )
        results["workspaces"] = [{"id": w.id, "name": w.name} for w in wss]

    return results
