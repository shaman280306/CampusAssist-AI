import time
import re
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
from backend.db.models import User, Conversation, Message, MessageCitation, Document
from backend.services.rag_service import answer_with_evidence
from backend.services.academic_service import record_lineage

router = APIRouter(prefix="/assistant", tags=["AI Assistant & Command Centre"])


class CreateConversationRequest(BaseModel):
    workspace_id: str
    title: str = "New Academic Consultation"
    mode: str = "smart"


class RenameConversationRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)


class AskQuestionRequest(BaseModel):
    workspace_id: str
    conversation_id: str | None = None
    question: str = Field(..., min_length=1, max_length=4000)
    mode: str = "smart"
    document_ids: list[str] | None = None


class CommandIntentRequest(BaseModel):
    command: str = Field(..., min_length=1, max_length=1000)


@router.get("/conversations")
def list_conversations(
    workspace_id: str | None = None,
    search: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Conversation).filter(Conversation.owner_id == current_user.id)
    if workspace_id:
        require_workspace_access(db, workspace_id, current_user)
        q = q.filter(Conversation.workspace_id == workspace_id)
    if search:
        q = q.filter(Conversation.title.ilike(f"%{search.strip()}%"))

    convs = q.order_by(Conversation.updated_at.desc()).all()
    items = []
    for c in convs:
        msg_count = db.query(Message).filter(Message.conversation_id == c.id, Message.role == "user").count()
        items.append(
            {
                "id": c.id,
                "workspace_id": c.workspace_id,
                "title": c.title,
                "mode": c.mode,
                "question_count": msg_count,
                "created_at": c.created_at.isoformat(),
                "updated_at": c.updated_at.isoformat(),
            }
        )
    return {"conversations": items}


@router.post("/conversations", status_code=201)
def create_conversation(
    payload: CreateConversationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, payload.workspace_id, current_user)
    conv = Conversation(
        owner_id=current_user.id,
        workspace_id=payload.workspace_id,
        title=payload.title.strip()[:200],
        mode=payload.mode if payload.mode in {"smart", "strict"} else "smart",
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return {"id": conv.id, "title": conv.title, "workspace_id": conv.workspace_id, "mode": conv.mode}


@router.get("/conversations/{conversation_id}")
def get_conversation_detail(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.owner_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    messages = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id, Message.owner_id == current_user.id)
        .order_by(Message.created_at.asc())
        .all()
    )
    serialized = []
    for m in messages:
        cits = (
            db.query(MessageCitation)
            .filter(MessageCitation.message_id == m.id)
            .order_by(MessageCitation.rank_order.asc())
            .all()
        )
        serialized.append(
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "query_category": m.query_category,
                "evidence_status": m.evidence_status,
                "followups": m.followups_json,
                "citations": [
                    {
                        "document_id": c.document_id,
                        "filename": c.filename,
                        "page_number": c.page_number,
                        "snippet": c.snippet,
                        "relevance_score": c.relevance_score,
                        "rank_order": c.rank_order,
                    }
                    for c in cits
                ],
                "created_at": m.created_at.isoformat(),
            }
        )
    return {
        "id": conv.id,
        "workspace_id": conv.workspace_id,
        "title": conv.title,
        "mode": conv.mode,
        "messages": serialized,
    }


@router.patch("/conversations/{conversation_id}")
def rename_conversation(
    conversation_id: str,
    payload: RenameConversationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.owner_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    conv.title = payload.title.strip()[:200]
    db.commit()
    return {"id": conv.id, "title": conv.title}


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.owner_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    db.delete(conv)
    db.commit()
    return {"message": "Conversation deleted."}


@router.get("/conversations/{conversation_id}/export")
def export_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.owner_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    msgs = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id)
        .order_by(Message.created_at.asc())
        .all()
    )
    lines = [
        "=" * 70,
        f"CAMPUSASSIST AI — ACADEMIC CONSULTATION TRANSCRIPT",
        f"Title: {conv.title}",
        f"Mode: {conv.mode.upper()}",
        "=" * 70,
        "",
    ]
    for m in msgs:
        speaker = "USER" if m.role == "user" else f"CAMPUSASSIST AI [{m.evidence_status}]"
        lines.append(f"[{speaker}]")
        lines.append(m.content)
        cits = db.query(MessageCitation).filter(MessageCitation.message_id == m.id).all()
        if cits:
            lines.append("Sources:")
            for c in cits:
                lines.append(f"  - {c.filename} (Page {c.page_number or '?'}): {c.snippet}")
        lines.append("")
    return PlainTextResponse(content="\n".join(lines))


@router.post("/ask")
def ask_question(
    payload: AskQuestionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, payload.workspace_id, current_user)
    check_ai_rate_limit(current_user)
    t0 = time.time()

    mode = payload.mode if payload.mode in {"smart", "strict"} else "smart"

    if payload.conversation_id:
        conv = (
            db.query(Conversation)
            .filter(Conversation.id == payload.conversation_id, Conversation.owner_id == current_user.id)
            .first()
        )
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        conv.mode = mode
    else:
        title = payload.question.strip()[:60]
        if len(payload.question.strip()) > 60:
            title += "..."
        conv = Conversation(
            owner_id=current_user.id,
            workspace_id=payload.workspace_id,
            title=title,
            mode=mode,
        )
        db.add(conv)
        db.flush()

    # Load prior messages for isolated conversation history
    prior_msgs = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id, Message.owner_id == current_user.id)
        .order_by(Message.created_at.asc())
        .all()
    )
    history = [{"role": m.role, "content": m.content} for m in prior_msgs]

    # Auto-update title if default
    if conv.title == "New Academic Consultation" and not prior_msgs:
        q_clean = payload.question.strip()
        conv.title = (q_clean[:60] + "...") if len(q_clean) > 60 else q_clean

    # Verify any filtered document_ids actually belong to current user
    if payload.document_ids:
        valid_docs = (
            db.query(Document.id)
            .filter(Document.owner_id == current_user.id, Document.id.in_(payload.document_ids))
            .all()
        )
        valid_ids = [d[0] for d in valid_docs]
    else:
        valid_ids = None

    user_msg = Message(
        conversation_id=conv.id,
        owner_id=current_user.id,
        role="user",
        content=payload.question.strip(),
    )
    db.add(user_msg)
    db.flush()

    try:
        rag_result = answer_with_evidence(
            owner_id=current_user.id,
            workspace_id=payload.workspace_id,
            question=payload.question.strip(),
            chat_history=history,
            mode=mode,
            document_ids=valid_ids,
        )
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail=str(exc))

    assistant_msg = Message(
        conversation_id=conv.id,
        owner_id=current_user.id,
        role="assistant",
        content=rag_result["answer"],
        query_category=rag_result["query_category"],
        evidence_status=rag_result["evidence_status"],
        followups_json=rag_result["followups"],
    )
    db.add(assistant_msg)
    db.flush()

    lineage_refs = []
    for cit in rag_result["citations"]:
        db.add(
            MessageCitation(
                message_id=assistant_msg.id,
                document_id=cit["document_id"],
                filename=cit["filename"],
                page_number=cit["page_number"],
                snippet=cit["snippet"],
                relevance_score=cit["relevance_score"],
                rank_order=cit["rank_order"],
            )
        )
        lineage_refs.append(
            {
                "document_id": cit["document_id"],
                "filename": cit["filename"],
                "page_number": cit["page_number"],
                "excerpt": cit["snippet"],
            }
        )

    db.commit()

    if lineage_refs:
        record_lineage(
            db,
            current_user.id,
            payload.workspace_id,
            "answer",
            assistant_msg.id,
            payload.question.strip()[:120],
            lineage_refs,
            concepts=[rag_result["query_category"]],
        )

    record_usage(db, current_user.id, "ai_qa", tokens_used=rag_result.get("tokens_used", 0), start_time=t0)

    return {
        "conversation_id": conv.id,
        "conversation_title": conv.title,
        "message_id": assistant_msg.id,
        "answer": rag_result["answer"],
        "evidence_status": rag_result["evidence_status"],
        "query_category": rag_result["query_category"],
        "citations": rag_result["citations"],
        "followups": rag_result["followups"],
    }


@router.post("/command-route")
def route_command(
    payload: CommandIntentRequest,
    current_user: User = Depends(get_current_user),
):
    """AI Command Centre natural-language intent classifier & router."""
    cmd = payload.command.strip().lower()
    if any(k in cmd for k in ["summarize", "summary", "overview of", "breakdown"]):
        return {"intent": "summarize", "target_module": "studyforge", "tab": "summary", "message": "Routing to StudyForge Summarizer."}
    if any(k in cmd for k in ["mcq", "quiz", "mock test", "practice question"]):
        return {"intent": "quiz", "target_module": "studyforge", "tab": "quiz", "message": "Routing to StudyForge Quiz Generator."}
    if any(k in cmd for k in ["flashcard", "flash card", "deck"]):
        return {"intent": "flashcards", "target_module": "studyforge", "tab": "flashcards", "message": "Routing to StudyForge Flashcards."}
    if any(k in cmd for k in ["viva", "oral exam", "defense"]):
        return {"intent": "viva", "target_module": "studyforge", "tab": "viva", "message": "Routing to StudyForge Viva Prep."}
    if any(k in cmd for k in ["note", "notes", "revision sheet"]):
        return {"intent": "notes", "target_module": "studyforge", "tab": "notes", "message": "Routing to StudyForge Notes."}
    if any(k in cmd for k in ["date", "deadline", "calendar", "timeline", "radar", "when is"]):
        return {"intent": "academic_radar", "target_module": "radar", "message": "Routing to Academic Radar."}
    if any(k in cmd for k in ["compare", "research", "methodology", "literature", "matrix"]):
        return {"intent": "research_pilot", "target_module": "research", "message": "Routing to ResearchPilot."}
    if any(k in cmd for k in ["graph", "concept map", "network", "visualize"]):
        return {"intent": "knowledge_graph", "target_module": "graph", "message": "Routing to Knowledge Graph."}
    if any(k in cmd for k in ["find", "search", "which document", "where does"]):
        return {"intent": "semantic_search", "target_module": "campusmind", "query": payload.command.strip(), "message": "Routing to CampusMind Search."}
    if any(k in cmd for k in ["lineage", "trace", "origin"]):
        return {"intent": "knowledge_lineage", "target_module": "lineage", "message": "Routing to Knowledge Lineage."}

    return {"intent": "qa_inquiry", "target_module": "assistant", "prompt": payload.command.strip(), "message": "Routing to Evidence-Linked AI Assistant."}
