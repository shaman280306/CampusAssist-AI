import time
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.core.dependencies import (
    get_current_user,
    require_workspace_access,
    check_ai_rate_limit,
    record_usage,
)
from backend.db.database import get_db
from backend.db.models import User, StudyNote, Quiz, QuizAttempt, FlashcardDeck, Flashcard
from backend.services import academic_service

router = APIRouter(prefix="/studyforge", tags=["StudyForge AI"])


class SummaryRequest(BaseModel):
    workspace_id: str
    document_id: str | None = None
    summary_type: str = "detailed"


class GenerateNotesRequest(BaseModel):
    workspace_id: str
    document_id: str | None = None
    notes_format: str = "exam_oriented"


class CreatePersonalNoteRequest(BaseModel):
    workspace_id: str
    title: str = Field(..., min_length=1, max_length=255)
    subject: str = "General"
    content: str = Field(..., min_length=1)


class GenerateQuizRequest(BaseModel):
    workspace_id: str
    document_id: str | None = None
    count: int = Field(default=5, ge=2, le=15)
    difficulty: str = "Medium"


class SubmitQuizRequest(BaseModel):
    answers: dict[str, int]  # question_index (str) -> chosen option index


class GenerateFlashcardsRequest(BaseModel):
    workspace_id: str
    document_id: str | None = None
    count: int = Field(default=6, ge=2, le=15)


class UpdateFlashcardStatusRequest(BaseModel):
    status: str = Field(..., pattern="^(new|known|needs_revision)$")


class VivaRequest(BaseModel):
    workspace_id: str
    document_id: str | None = None


@router.post("/summarize")
def summarize(
    payload: SummaryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, payload.workspace_id, current_user)
    check_ai_rate_limit(current_user)
    t0 = time.time()
    try:
        res = academic_service.generate_summary(
            db, current_user.id, payload.workspace_id, payload.document_id, payload.summary_type
        )
        record_usage(db, current_user.id, "studyforge_summary", tokens_used=res["tokens_used"], start_time=t0)
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/notes/generate")
def generate_notes(
    payload: GenerateNotesRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, payload.workspace_id, current_user)
    check_ai_rate_limit(current_user)
    t0 = time.time()
    try:
        res = academic_service.generate_notes(
            db, current_user.id, payload.workspace_id, payload.document_id, payload.notes_format
        )
        record_usage(db, current_user.id, "studyforge_notes", tokens_used=res["tokens_used"], start_time=t0)
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/notes")
def list_notes(
    workspace_id: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(StudyNote).filter(StudyNote.owner_id == current_user.id)
    if workspace_id:
        require_workspace_access(db, workspace_id, current_user)
        q = q.filter(StudyNote.workspace_id == workspace_id)
    notes = q.order_by(StudyNote.created_at.desc()).all()
    return {
        "notes": [
            {
                "id": n.id,
                "workspace_id": n.workspace_id,
                "title": n.title,
                "subject": n.subject,
                "content": n.content,
                "note_type": n.note_type,
                "created_at": n.created_at.isoformat(),
            }
            for n in notes
        ]
    }


@router.post("/notes", status_code=201)
def create_personal_note(
    payload: CreatePersonalNoteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, payload.workspace_id, current_user, require_write=True)
    note = StudyNote(
        owner_id=current_user.id,
        workspace_id=payload.workspace_id,
        title=payload.title.strip(),
        subject=payload.subject.strip(),
        content=payload.content.strip(),
        note_type="personal",
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return {"id": note.id, "title": note.title, "subject": note.subject, "content": note.content}


@router.delete("/notes/{note_id}")
def delete_note(
    note_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    note = db.query(StudyNote).filter(StudyNote.id == note_id, StudyNote.owner_id == current_user.id).first()
    if not note:
        raise HTTPException(status_code=404, detail="Note not found.")
    db.delete(note)
    db.commit()
    return {"message": "Note deleted."}


@router.post("/quizzes/generate", status_code=201)
def create_quiz(
    payload: GenerateQuizRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, payload.workspace_id, current_user)
    check_ai_rate_limit(current_user)
    t0 = time.time()
    try:
        res = academic_service.generate_mcq_quiz(
            db, current_user.id, payload.workspace_id, payload.document_id, payload.count, payload.difficulty
        )
        record_usage(db, current_user.id, "studyforge_quiz", tokens_used=res["tokens_used"], start_time=t0)
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/quizzes")
def list_quizzes(
    workspace_id: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Quiz).filter(Quiz.owner_id == current_user.id)
    if workspace_id:
        require_workspace_access(db, workspace_id, current_user)
        q = q.filter(Quiz.workspace_id == workspace_id)
    quizzes = q.order_by(Quiz.created_at.desc()).all()
    items = []
    for qz in quizzes:
        attempts = db.query(QuizAttempt).filter(QuizAttempt.quiz_id == qz.id, QuizAttempt.owner_id == current_user.id).all()
        items.append(
            {
                "id": qz.id,
                "title": qz.title,
                "difficulty": qz.difficulty,
                "questions": qz.questions_json,
                "attempt_count": len(attempts),
                "best_percentage": max((a.percentage for a in attempts), default=None),
                "created_at": qz.created_at.isoformat(),
            }
        )
    return {"quizzes": items}


@router.post("/quizzes/{quiz_id}/submit")
def submit_quiz(
    quiz_id: str,
    payload: SubmitQuizRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id, Quiz.owner_id == current_user.id).first()
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found.")

    questions = quiz.questions_json or []
    score = 0
    review = []
    for idx, q in enumerate(questions):
        chosen = payload.answers.get(str(idx))
        correct_idx = q.get("answer_index", 0)
        is_correct = chosen == correct_idx
        if is_correct:
            score += 1
        review.append(
            {
                "question_index": idx,
                "question": q.get("question"),
                "chosen_index": chosen,
                "correct_index": correct_idx,
                "correct_option": q.get("correct_option"),
                "is_correct": is_correct,
                "explanation": q.get("explanation", ""),
                "page_ref": q.get("page_ref", 1),
            }
        )

    total = len(questions)
    pct = round((score / total) * 100, 1) if total > 0 else 0.0
    attempt = QuizAttempt(
        quiz_id=quiz.id,
        owner_id=current_user.id,
        answers_json=payload.answers,
        score=score,
        total_questions=total,
        percentage=pct,
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return {
        "attempt_id": attempt.id,
        "score": score,
        "total_questions": total,
        "percentage": pct,
        "review": review,
    }


@router.post("/flashcards/generate", status_code=201)
def create_flashcard_deck(
    payload: GenerateFlashcardsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, payload.workspace_id, current_user)
    check_ai_rate_limit(current_user)
    t0 = time.time()
    try:
        res = academic_service.generate_flashcards(
            db, current_user.id, payload.workspace_id, payload.document_id, payload.count
        )
        record_usage(db, current_user.id, "studyforge_flashcards", tokens_used=res["tokens_used"], start_time=t0)
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/flashcards")
def list_flashcard_decks(
    workspace_id: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(FlashcardDeck).filter(FlashcardDeck.owner_id == current_user.id)
    if workspace_id:
        require_workspace_access(db, workspace_id, current_user)
        q = q.filter(FlashcardDeck.workspace_id == workspace_id)
    decks = q.order_by(FlashcardDeck.created_at.desc()).all()
    out = []
    for d in decks:
        cards = db.query(Flashcard).filter(Flashcard.deck_id == d.id, Flashcard.owner_id == current_user.id).all()
        out.append(
            {
                "id": d.id,
                "title": d.title,
                "created_at": d.created_at.isoformat(),
                "cards": [
                    {
                        "id": c.id,
                        "term": c.term,
                        "definition": c.definition,
                        "page_number": c.page_number,
                        "status": c.status,
                        "review_count": c.review_count,
                    }
                    for c in cards
                ],
            }
        )
    return {"decks": out}


@router.patch("/flashcards/cards/{card_id}")
def update_flashcard_status(
    card_id: str,
    payload: UpdateFlashcardStatusRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    card = db.query(Flashcard).filter(Flashcard.id == card_id, Flashcard.owner_id == current_user.id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Flashcard not found.")
    card.status = payload.status
    card.review_count += 1
    card.last_reviewed_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": card.id, "status": card.status, "review_count": card.review_count}


@router.post("/viva")
def generate_viva(
    payload: VivaRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_access(db, payload.workspace_id, current_user)
    check_ai_rate_limit(current_user)
    t0 = time.time()
    try:
        res = academic_service.generate_viva_questions(db, current_user.id, payload.workspace_id, payload.document_id)
        record_usage(db, current_user.id, "studyforge_viva", tokens_used=res["tokens_used"], start_time=t0)
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
