import time
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.core.dependencies import (
    get_current_user,
    require_workspace_access,
    check_ai_rate_limit,
    record_usage,
)
from backend.db.database import get_db
from backend.db.models import (
    User,
    Document,
    Conversation,
    Message,
    Workspace,
    StudyNote,
    FlashcardDeck,
    QuizAttempt,
    ResearchSession,
    AcademicEvent,
    Task,
    KnowledgeGraphCache,
    KnowledgeLineage,
)
from backend.services import academic_service

router = APIRouter(tags=["Research, Radar, Graph, Lineage & Productivity"])


class ResearchCompareRequest(BaseModel):
    workspace_id: str
    document_ids: list[str] = Field(..., min_length=2)
    research_question: str = ""
    title: str = "Comparative Research Analysis"


class RadarScanRequest(BaseModel):
    workspace_id: str
    document_id: str | None = None


class CreateEventRequest(BaseModel):
    workspace_id: str
    title: str = Field(..., min_length=1, max_length=255)
    event_date: str = Field(..., min_length=1, max_length=64)
    category: str = "Event"


class UpdateEventRequest(BaseModel):
    title: str | None = None
    event_date: str | None = None
    status: str | None = Field(default=None, pattern="^(unconfirmed|confirmed|rejected)$")


class CreateTaskRequest(BaseModel):
    workspace_id: str
    topic: str = Field(..., min_length=1, max_length=255)
    subject: str = "General"
    target_date: str
    priority: str = "Medium"


# ── Dashboard & My Academic Intelligence ──────────────────
@router.get("/dashboard/overview")
def get_dashboard_overview(
    workspace_id: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns genuine user-scoped dashboard metrics and recent activity."""
    docs_q = db.query(Document).filter(Document.owner_id == current_user.id)
    if workspace_id:
        require_workspace_access(db, workspace_id, current_user)
        docs_q = docs_q.filter(Document.workspace_id == workspace_id)

    docs = docs_q.order_by(Document.created_at.desc()).all()
    total_docs = len(docs)
    total_pages = sum(d.page_count for d in docs)
    total_chunks = sum(d.chunk_count for d in docs)

    questions_count = db.query(Message).filter(Message.owner_id == current_user.id, Message.role == "user").count()
    workspaces_count = db.query(Workspace).filter(Workspace.owner_id == current_user.id).count()
    study_assets = (
        db.query(StudyNote).filter(StudyNote.owner_id == current_user.id).count()
        + db.query(FlashcardDeck).filter(FlashcardDeck.owner_id == current_user.id).count()
    )

    recent_convs = (
        db.query(Conversation)
        .filter(Conversation.owner_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .limit(5)
        .all()
    )
    upcoming_events = (
        db.query(AcademicEvent)
        .filter(AcademicEvent.owner_id == current_user.id, AcademicEvent.status == "confirmed")
        .order_by(AcademicEvent.event_date.asc())
        .limit(5)
        .all()
    )

    intelligence = academic_service.compute_personal_academic_intelligence(db, current_user.id)

    return {
        "metrics": {
            "indexed_documents": total_docs,
            "total_pages": total_pages,
            "vector_chunks": total_chunks,
            "questions_asked": questions_count,
            "active_workspaces": workspaces_count,
            "study_materials_generated": study_assets,
        },
        "recent_documents": [
            {
                "id": d.id,
                "filename": d.filename,
                "pages": d.page_count,
                "chunks": d.chunk_count,
                "status": d.status,
                "collection": d.collection_name,
                "created_at": d.created_at.isoformat(),
            }
            for d in docs[:5]
        ],
        "recent_conversations": [
            {"id": c.id, "title": c.title, "mode": c.mode, "updated_at": c.updated_at.isoformat()}
            for c in recent_convs
        ],
        "upcoming_deadlines": [
            {"id": e.id, "title": e.title, "event_date": e.event_date, "source_filename": e.source_filename}
            for e in upcoming_events
        ],
        "my_academic_intelligence": intelligence,
    }


# ── ResearchPilot ─────────────────────────────────────────
@router.post("/research/compare", status_code=201)
def research_compare(
    payload: ResearchCompareRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, payload.workspace_id, current_user)
    check_ai_rate_limit(current_user)
    t0 = time.time()
    try:
        res = academic_service.compare_documents_research(
            db, current_user.id, payload.workspace_id, payload.document_ids, payload.research_question
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    session = ResearchSession(
        owner_id=current_user.id,
        workspace_id=payload.workspace_id,
        title=payload.title.strip()[:250],
        research_question=payload.research_question.strip(),
        document_ids=payload.document_ids,
        analysis_markdown=res["analysis"],
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    academic_service.record_lineage(
        db, current_user.id, payload.workspace_id, "research", session.id, session.title, res["sources"]
    )
    record_usage(db, current_user.id, "research_compare", tokens_used=res["tokens_used"], start_time=t0)
    return {
        "session_id": session.id,
        "title": session.title,
        "analysis": res["analysis"],
        "sources": res["sources"],
        "created_at": session.created_at.isoformat(),
    }


@router.get("/research/sessions")
def list_research_sessions(
    workspace_id: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(ResearchSession).filter(ResearchSession.owner_id == current_user.id)
    if workspace_id:
        require_workspace_access(db, workspace_id, current_user)
        q = q.filter(ResearchSession.workspace_id == workspace_id)
    rows = q.order_by(ResearchSession.created_at.desc()).all()
    return {
        "sessions": [
            {
                "id": r.id,
                "title": r.title,
                "research_question": r.research_question,
                "document_ids": r.document_ids,
                "analysis": r.analysis_markdown,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


# ── Academic Radar ────────────────────────────────────────
@router.post("/academic-radar/scan")
def scan_radar(
    payload: RadarScanRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, payload.workspace_id, current_user)
    check_ai_rate_limit(current_user)
    t0 = time.time()
    created = academic_service.extract_radar_events(db, current_user.id, payload.workspace_id, payload.document_id)
    record_usage(db, current_user.id, "radar_scan", start_time=t0)
    return {"extracted_count": len(created)}


@router.get("/academic-radar/events")
def list_radar_events(
    workspace_id: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(AcademicEvent).filter(AcademicEvent.owner_id == current_user.id)
    if workspace_id:
        require_workspace_access(db, workspace_id, current_user)
        q = q.filter(AcademicEvent.workspace_id == workspace_id)
    events = q.order_by(AcademicEvent.event_date.asc()).all()
    return {
        "events": [
            {
                "id": e.id,
                "workspace_id": e.workspace_id,
                "title": e.title,
                "event_date": e.event_date,
                "category": e.category,
                "source_filename": e.source_filename,
                "page_number": e.page_number,
                "snippet": e.snippet,
                "status": e.status,
                "is_manual": e.is_manual,
            }
            for e in events
        ]
    }


@router.post("/academic-radar/events", status_code=201)
def create_manual_event(
    payload: CreateEventRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, payload.workspace_id, current_user, require_write=True)
    ev = AcademicEvent(
        owner_id=current_user.id,
        workspace_id=payload.workspace_id,
        title=payload.title.strip(),
        event_date=payload.event_date.strip(),
        category=payload.category.strip(),
        status="confirmed",
        is_manual=True,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return {"id": ev.id, "title": ev.title, "event_date": ev.event_date, "status": ev.status}


@router.patch("/academic-radar/events/{event_id}")
def update_radar_event(
    event_id: str,
    payload: UpdateEventRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ev = db.query(AcademicEvent).filter(AcademicEvent.id == event_id, AcademicEvent.owner_id == current_user.id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Academic event not found.")
    if payload.status == "rejected":
        db.delete(ev)
        db.commit()
        return {"message": "Event rejected and removed."}
    if payload.title is not None:
        ev.title = payload.title.strip()
    if payload.event_date is not None:
        ev.event_date = payload.event_date.strip()
    if payload.status is not None:
        ev.status = payload.status
    db.commit()
    return {"id": ev.id, "title": ev.title, "event_date": ev.event_date, "status": ev.status}


@router.get("/academic-radar/export.ics")
def export_radar_ics(
    workspace_id: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(AcademicEvent).filter(AcademicEvent.owner_id == current_user.id, AcademicEvent.status == "confirmed")
    if workspace_id:
        require_workspace_access(db, workspace_id, current_user)
        q = q.filter(AcademicEvent.workspace_id == workspace_id)
    events = q.all()
    ics = academic_service.export_events_to_ics(events)
    return PlainTextResponse(content=ics, media_type="text/calendar")


# ── Knowledge Graph ───────────────────────────────────────
@router.get("/knowledge-graph")
def get_knowledge_graph(
    workspace_id: str,
    rebuild: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, workspace_id, current_user)
    cache = (
        db.query(KnowledgeGraphCache)
        .filter(KnowledgeGraphCache.owner_id == current_user.id, KnowledgeGraphCache.workspace_id == workspace_id)
        .first()
    )
    if cache and not rebuild and cache.graph_json.get("nodes"):
        return cache.graph_json

    if rebuild:
        check_ai_rate_limit(current_user)

    graph = academic_service.build_workspace_knowledge_graph(db, current_user.id, workspace_id)
    if cache:
        cache.graph_json = graph
    else:
        cache = KnowledgeGraphCache(owner_id=current_user.id, workspace_id=workspace_id, graph_json=graph)
        db.add(cache)
    db.commit()
    return graph


# ── Knowledge Lineage (Differentiator) ────────────────────
@router.get("/lineage")
def get_knowledge_lineage(
    workspace_id: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(KnowledgeLineage).filter(KnowledgeLineage.owner_id == current_user.id)
    if workspace_id:
        require_workspace_access(db, workspace_id, current_user)
        q = q.filter(KnowledgeLineage.workspace_id == workspace_id)
    rows = q.order_by(KnowledgeLineage.created_at.desc()).limit(50).all()
    return {
        "lineage": [
            {
                "id": r.id,
                "artifact_type": r.artifact_type,
                "artifact_id": r.artifact_id,
                "title": r.title,
                "source_document_id": r.source_document_id,
                "source_filename": r.source_filename,
                "page_number": r.page_number,
                "passage_excerpt": r.passage_excerpt,
                "related_concepts": r.related_concepts,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


# ── Productivity Tasks / Revision Planner ─────────────────
@router.get("/tasks")
def list_tasks(
    workspace_id: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Task).filter(Task.owner_id == current_user.id)
    if workspace_id:
        require_workspace_access(db, workspace_id, current_user)
        q = q.filter(Task.workspace_id == workspace_id)
    tasks = q.order_by(Task.created_at.desc()).all()
    return {
        "tasks": [
            {
                "id": t.id,
                "workspace_id": t.workspace_id,
                "topic": t.topic,
                "subject": t.subject,
                "target_date": t.target_date,
                "priority": t.priority,
                "completed": t.completed,
            }
            for t in tasks
        ]
    }


@router.post("/tasks", status_code=201)
def create_task(
    payload: CreateTaskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, payload.workspace_id, current_user, require_write=True)
    task = Task(
        owner_id=current_user.id,
        workspace_id=payload.workspace_id,
        topic=payload.topic.strip(),
        subject=payload.subject.strip(),
        target_date=payload.target_date.strip(),
        priority=payload.priority,
        completed=False,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return {"id": task.id, "topic": task.topic, "completed": task.completed}


@router.patch("/tasks/{task_id}/toggle")
def toggle_task(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.query(Task).filter(Task.id == task_id, Task.owner_id == current_user.id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    task.completed = not task.completed
    db.commit()
    return {"id": task.id, "completed": task.completed}


@router.delete("/tasks/{task_id}")
def delete_task(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.query(Task).filter(Task.id == task_id, Task.owner_id == current_user.id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    db.delete(task)
    db.commit()
    return {"message": "Task deleted."}
