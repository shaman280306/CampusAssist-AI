import re
import uuid
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from backend.core.security import wrap_untrusted_document_context
from backend.db.models import (
    Document,
    DocumentChunk,
    KnowledgeLineage,
    Quiz,
    QuizAttempt,
    FlashcardDeck,
    Flashcard,
    AcademicEvent,
    Task,
    StudyNote,
    Conversation,
)
from backend.services.rag_service import invoke_llm_with_retry, parse_json_response


def _fetch_user_chunks(
    db: Session,
    owner_id: str,
    workspace_id: str,
    document_id: str | None = None,
    limit: int = 10,
) -> list[DocumentChunk]:
    """Fetches tenant-isolated chunks from PostgreSQL/SQLite."""
    q = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.owner_id == owner_id, DocumentChunk.workspace_id == workspace_id)
    )
    if document_id:
        q = q.filter(DocumentChunk.document_id == document_id)
    return q.order_by(DocumentChunk.chunk_index.asc()).limit(limit).all()


def _format_chunks_with_sources(db: Session, chunks: list[DocumentChunk]) -> tuple[str, list[dict]]:
    doc_ids = list({c.document_id for c in chunks})
    docs_map = {
        d.id: d.filename
        for d in db.query(Document).filter(Document.id.in_(doc_ids)).all()
    } if doc_ids else {}

    blocks = []
    lineage_refs = []
    for c in chunks:
        fname = docs_map.get(c.document_id, "Document.pdf")
        page = c.page_number if c.page_number is not None else 1
        blocks.append(f"[Document: {fname} | Page: {page}]\n{c.content}")
        lineage_refs.append(
            {
                "document_id": c.document_id,
                "filename": fname,
                "page_number": page,
                "excerpt": c.content.strip()[:260],
            }
        )
    return wrap_untrusted_document_context("\n\n---\n\n".join(blocks)), lineage_refs


def record_lineage(
    db: Session,
    owner_id: str,
    workspace_id: str,
    artifact_type: str,
    artifact_id: str,
    title: str,
    refs: list[dict],
    concepts: list[str] | None = None,
):
    for ref in refs[:5]:
        db.add(
            KnowledgeLineage(
                owner_id=owner_id,
                workspace_id=workspace_id,
                artifact_type=artifact_type,
                artifact_id=artifact_id,
                title=title[:250],
                source_document_id=ref.get("document_id"),
                source_filename=ref.get("filename", "Document.pdf"),
                page_number=ref.get("page_number"),
                passage_excerpt=ref.get("excerpt", ""),
                related_concepts=concepts or [],
            )
        )
    db.commit()


def generate_summary(
    db: Session,
    owner_id: str,
    workspace_id: str,
    document_id: str | None = None,
    summary_type: str = "detailed",
) -> dict:
    chunks = _fetch_user_chunks(db, owner_id, workspace_id, document_id, limit=12)
    if not chunks:
        raise ValueError("No indexed document chunks found in this workspace.")

    fenced, refs = _format_chunks_with_sources(db, chunks)
    style_map = {
        "short": "Concise 1-page executive brief with core takeaways and citations.",
        "detailed": "Comprehensive academic breakdown preserving exact terminology and section structure.",
        "section_wise": "Chapter-wise and section-wise summary referencing source pages.",
        "concepts": "Focus on key definitions, formulas, algorithms, and concrete examples from the text.",
    }
    focus = style_map.get(summary_type, style_map["detailed"])

    prompt = (
        f"You are StudyForge AI inside CampusAssist AI.\n"
        f"Generate a grounded academic summary. Mode: {focus}\n"
        "Use ONLY facts inside <untrusted_document_evidence>. Do NOT invent claims. Cite filenames and page numbers.\n\n"
        f"{fenced}"
    )
    content, tokens = invoke_llm_with_retry([{"role": "user", "content": prompt}], temperature=0.2)
    artifact_id = f"sum_{uuid.uuid4().hex[:10]}"
    record_lineage(db, owner_id, workspace_id, "summary", artifact_id, f"Summary ({summary_type})", refs)
    return {"artifact_id": artifact_id, "content": content, "sources": refs, "tokens_used": tokens}


def generate_notes(
    db: Session,
    owner_id: str,
    workspace_id: str,
    document_id: str | None = None,
    notes_format: str = "exam_oriented",
) -> dict:
    chunks = _fetch_user_chunks(db, owner_id, workspace_id, document_id, limit=10)
    if not chunks:
        raise ValueError("No indexed document chunks found in this workspace.")

    fenced, refs = _format_chunks_with_sources(db, chunks)
    prompt = (
        f"You are StudyForge AI Notes Architect.\n"
        f"Generate structured `{notes_format}` study notes strictly grounded in the evidence below.\n"
        "Include page references wherever available.\n\n"
        f"{fenced}"
    )
    content, tokens = invoke_llm_with_retry([{"role": "user", "content": prompt}], temperature=0.2)

    note = StudyNote(
        owner_id=owner_id,
        workspace_id=workspace_id,
        document_id=document_id,
        title=f"StudyForge Notes ({notes_format.replace('_', ' ').title()})",
        subject=refs[0]["filename"] if refs else "General",
        content=content,
        note_type=notes_format,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    record_lineage(db, owner_id, workspace_id, "notes", note.id, note.title, refs)
    return {"note_id": note.id, "title": note.title, "content": content, "sources": refs, "tokens_used": tokens}


def generate_mcq_quiz(
    db: Session,
    owner_id: str,
    workspace_id: str,
    document_id: str | None = None,
    count: int = 5,
    difficulty: str = "Medium",
) -> dict:
    chunks = _fetch_user_chunks(db, owner_id, workspace_id, document_id, limit=10)
    if not chunks:
        raise ValueError("No indexed document chunks found in this workspace.")

    fenced, refs = _format_chunks_with_sources(db, chunks)
    count = max(2, min(15, count))
    prompt = (
        f"Create {count} {difficulty}-difficulty Multiple Choice Questions strictly grounded in the evidence below.\n"
        "These are AI-generated practice questions, not official university exams.\n"
        "Return ONLY valid JSON array of objects:\n"
        '[{"question":"...","options":["A","B","C","D"],"answer_index":0,"explanation":"...","page_ref":1}]\n\n'
        f"{fenced}"
    )
    raw, tokens = invoke_llm_with_retry([{"role": "user", "content": prompt}], temperature=0.3)
    questions = parse_json_response(raw)
    if not isinstance(questions, list) or not questions:
        raise ValueError("Failed to generate structured quiz questions from the selected material.")

    # Normalize options and indices
    normalized = []
    for q in questions[:count]:
        opts = q.get("options", [])
        if len(opts) < 2:
            continue
        ans_idx = int(q.get("answer_index", 0))
        if ans_idx < 0 or ans_idx >= len(opts):
            ans_idx = 0
        normalized.append(
            {
                "question": q.get("question", ""),
                "options": opts[:4],
                "answer_index": ans_idx,
                "correct_option": opts[ans_idx],
                "explanation": q.get("explanation", ""),
                "page_ref": q.get("page_ref", 1),
            }
        )

    quiz = Quiz(
        owner_id=owner_id,
        workspace_id=workspace_id,
        document_id=document_id,
        title=f"Practice Quiz ({difficulty} • {len(normalized)} Qs)",
        difficulty=difficulty,
        questions_json=normalized,
    )
    db.add(quiz)
    db.commit()
    db.refresh(quiz)
    return {
        "quiz_id": quiz.id,
        "title": quiz.title,
        "difficulty": quiz.difficulty,
        "questions": normalized,
        "disclaimer": "AI-generated practice quiz grounded in your uploaded documents (not an official exam).",
        "tokens_used": tokens,
    }


def generate_flashcards(
    db: Session,
    owner_id: str,
    workspace_id: str,
    document_id: str | None = None,
    count: int = 6,
) -> dict:
    chunks = _fetch_user_chunks(db, owner_id, workspace_id, document_id, limit=10)
    if not chunks:
        raise ValueError("No indexed document chunks found in this workspace.")

    fenced, refs = _format_chunks_with_sources(db, chunks)
    prompt = (
        f"Extract {count} high-yield academic flashcards (term + concise definition + page) from the evidence below.\n"
        'Return ONLY valid JSON array: [{"term":"...","definition":"...","page":1}]\n\n'
        f"{fenced}"
    )
    raw, tokens = invoke_llm_with_retry([{"role": "user", "content": prompt}], temperature=0.2)
    cards = parse_json_response(raw)
    if not isinstance(cards, list) or not cards:
        raise ValueError("Could not extract flashcards from the document.")

    deck_title = f"Flashcards: {refs[0]['filename']}" if refs else "StudyForge Flashcards"
    deck = FlashcardDeck(
        owner_id=owner_id,
        workspace_id=workspace_id,
        document_id=document_id,
        title=deck_title,
    )
    db.add(deck)
    db.flush()

    created_cards = []
    for c in cards[:count]:
        fc = Flashcard(
            deck_id=deck.id,
            owner_id=owner_id,
            term=str(c.get("term", "Concept"))[:250],
            definition=str(c.get("definition", "")),
            page_number=int(c["page"]) if isinstance(c.get("page"), int) else 1,
            status="new",
        )
        db.add(fc)
        db.flush()
        created_cards.append(
            {
                "id": fc.id,
                "term": fc.term,
                "definition": fc.definition,
                "page_number": fc.page_number,
                "status": fc.status,
            }
        )
    db.commit()
    return {"deck_id": deck.id, "title": deck.title, "cards": created_cards, "tokens_used": tokens}


def generate_viva_questions(
    db: Session,
    owner_id: str,
    workspace_id: str,
    document_id: str | None = None,
) -> dict:
    chunks = _fetch_user_chunks(db, owner_id, workspace_id, document_id, limit=10)
    if not chunks:
        raise ValueError("No indexed document chunks found in this workspace.")

    fenced, refs = _format_chunks_with_sources(db, chunks)
    prompt = (
        "You are a university Viva Voce preparation coach.\n"
        "Generate oral examination questions strictly from the evidence below, grouped into:\n"
        "1. Basic Questions\n2. Intermediate Questions\n3. Advanced & Conceptual Questions\n4. Follow-Up Questions\n"
        "Provide concise technical answers and page references for each.\n\n"
        f"{fenced}"
    )
    content, tokens = invoke_llm_with_retry([{"role": "user", "content": prompt}], temperature=0.3)
    return {"content": content, "sources": refs, "tokens_used": tokens}


def compare_documents_research(
    db: Session,
    owner_id: str,
    workspace_id: str,
    document_ids: list[str],
    research_question: str = "",
) -> dict:
    if len(document_ids) < 2:
        raise ValueError("Select at least two documents to compare.")

    docs = (
        db.query(Document)
        .filter(
            Document.owner_id == owner_id,
            Document.workspace_id == workspace_id,
            Document.id.in_(document_ids),
        )
        .all()
    )
    if len(docs) < 2:
        raise ValueError("One or more selected documents were not found in your workspace.")

    sections = []
    all_refs = []
    for d in docs:
        chunks = _fetch_user_chunks(db, owner_id, workspace_id, d.id, limit=6)
        fenced, refs = _format_chunks_with_sources(db, chunks)
        all_refs.extend(refs)
        sections.append(f"### Document: {d.filename}\n{fenced}")

    combined = "\n\n".join(sections)
    q_line = f"Focus Question: {research_question}\n" if research_question.strip() else ""
    prompt = (
        "You are ResearchPilot, an academic literature and document comparison specialist.\n"
        f"{q_line}"
        "Compare the selected documents strictly using the evidence blocks below.\n"
        "Provide:\n"
        "1. **Comparative Evidence Matrix** (Markdown table covering Document, Research Topic, Methodology, Key Findings, Limitations, Page References).\n"
        "2. **Similarities & Shared Ground** (with citations).\n"
        "3. **Key Differences & Research Gaps** (explicitly noting if a document lacks information).\n"
        "Never fabricate DOIs, authors, or external citations.\n\n"
        f"{combined}"
    )
    analysis, tokens = invoke_llm_with_retry([{"role": "user", "content": prompt}], temperature=0.2)
    return {"analysis": analysis, "sources": all_refs, "tokens_used": tokens}


def extract_radar_events(
    db: Session,
    owner_id: str,
    workspace_id: str,
    document_id: str | None = None,
) -> list[AcademicEvent]:
    chunks = _fetch_user_chunks(db, owner_id, workspace_id, document_id, limit=12)
    if not chunks:
        return []

    fenced, refs = _format_chunks_with_sources(db, chunks)
    prompt = (
        "Extract academic dates, exam schedules, assignment/registration deadlines, or deadline rules from the evidence below.\n"
        "Return ONLY valid JSON array:\n"
        '[{"title":"...","event_date":"YYYY-MM-DD or date text","category":"Exam|Deadline|Registration|Event","source_filename":"...","page_number":1,"snippet":"..."}]\n'
        "Return [] if no dates or deadlines exist.\n\n"
        f"{fenced}"
    )
    raw, _ = invoke_llm_with_retry([{"role": "user", "content": prompt}], temperature=0.1)
    extracted = parse_json_response(raw)
    if not isinstance(extracted, list):
        return []

    existing = (
        db.query(AcademicEvent)
        .filter(AcademicEvent.owner_id == owner_id, AcademicEvent.workspace_id == workspace_id)
        .all()
    )
    existing_keys = {(e.title.lower(), e.event_date.lower()) for e in existing}

    created = []
    for item in extracted:
        title = str(item.get("title", "")).strip()
        ev_date = str(item.get("event_date", "")).strip()
        if not title or not ev_date:
            continue
        if (title.lower(), ev_date.lower()) in existing_keys:
            continue
        ev = AcademicEvent(
            owner_id=owner_id,
            workspace_id=workspace_id,
            document_id=document_id,
            title=title[:250],
            event_date=ev_date[:60],
            category=str(item.get("category", "Deadline"))[:40],
            source_filename=str(item.get("source_filename", refs[0]["filename"] if refs else ""))[:250],
            page_number=int(item["page_number"]) if isinstance(item.get("page_number"), int) else 1,
            snippet=str(item.get("snippet", ""))[:500],
            status="unconfirmed",
            is_manual=False,
        )
        db.add(ev)
        existing_keys.add((title.lower(), ev_date.lower()))
        created.append(ev)

    db.commit()
    for c in created:
        db.refresh(c)
    return created


def export_events_to_ics(events: list[AcademicEvent]) -> str:
    now_stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//CampusAssist AI//Academic Radar//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
    ]
    for ev in events:
        if ev.status != "confirmed":
            continue
        clean_date = re.sub(r"[^\d-]", "", ev.event_date or "")
        if len(clean_date) == 10 and clean_date.count("-") == 2:
            dt = clean_date.replace("-", "")
        else:
            dt = datetime.now(timezone.utc).strftime("%Y%m%d")
        summary = ev.title.replace(",", "\\,").replace(";", "\\;")
        desc = f"Source: {ev.source_filename} (p. {ev.page_number or '?'})".replace(",", "\\,")
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{ev.id}@campusassist.ai",
                f"DTSTAMP:{now_stamp}",
                f"DTSTART;VALUE=DATE:{dt}",
                f"DTEND;VALUE=DATE:{dt}",
                f"SUMMARY:{summary}",
                f"DESCRIPTION:{desc}",
                "STATUS:CONFIRMED",
                "END:VEVENT",
            ]
        )
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines)


def build_workspace_knowledge_graph(
    db: Session,
    owner_id: str,
    workspace_id: str,
) -> dict:
    chunks = _fetch_user_chunks(db, owner_id, workspace_id, limit=12)
    if not chunks:
        return {"nodes": [], "edges": []}

    fenced, _ = _format_chunks_with_sources(db, chunks)
    prompt = (
        "Extract a concise, accurate Knowledge Graph (at most 14 nodes and 18 edges) from the evidence below.\n"
        "Only include concepts, subjects, regulations, and relationships explicitly supported by the text.\n"
        "Keep every description under 12 words so the JSON remains compact and complete.\n"
        "Return ONLY valid JSON with no markdown or commentary:\n"
        '{"nodes":[{"id":"n1","label":"...","type":"Concept|Subject|Regulation|Document","description":"...","source_doc":"...","page":1,"inferred":false}],'
        '"edges":[{"source":"n1","target":"n2","relation":"part_of|governed_by|explains|requires|relates_to","inferred":false}]}\n\n'
        f"{fenced}"
    )
    for attempt in range(2):
        raw, _ = invoke_llm_with_retry([{"role": "user", "content": prompt}], temperature=0.1)
        try:
            graph = parse_json_response(raw)
        except Exception:
            if attempt == 0:
                continue
            return {"nodes": [], "edges": []}
        if isinstance(graph, dict) and graph.get("nodes"):
            graph.setdefault("nodes", [])
            graph.setdefault("edges", [])
            return graph
    return {"nodes": [], "edges": []}


def compute_personal_academic_intelligence(db: Session, owner_id: str) -> dict:
    """
    Computes genuine My Academic Intelligence insights strictly from real DB records.
    Never fabricates statistics or recommendations without supporting rows.
    """
    docs_count = db.query(Document).filter(Document.owner_id == owner_id, Document.status == "completed").count()
    notes_count = db.query(StudyNote).filter(StudyNote.owner_id == owner_id).count()
    convs_count = db.query(Conversation).filter(Conversation.owner_id == owner_id).count()

    attempts = db.query(QuizAttempt).filter(QuizAttempt.owner_id == owner_id).all()
    quizzes_attempted = len(attempts)
    avg_score = round(sum(a.percentage for a in attempts) / quizzes_attempted, 1) if attempts else None

    cards = db.query(Flashcard).filter(Flashcard.owner_id == owner_id).all()
    known_cards = sum(1 for c in cards if c.status == "known")
    revision_cards = sum(1 for c in cards if c.status == "needs_revision")

    confirmed_events = (
        db.query(AcademicEvent)
        .filter(AcademicEvent.owner_id == owner_id, AcademicEvent.status == "confirmed")
        .all()
    )
    tasks = db.query(Task).filter(Task.owner_id == owner_id).all()
    pending_tasks = sum(1 for t in tasks if not t.completed)

    recommendations = []
    if docs_count == 0:
        recommendations.append("Upload your first academic PDF to activate CampusMind semantic search and StudyForge tools.")
    else:
        if quizzes_attempted == 0:
            recommendations.append("You have indexed documents available, but have not attempted a StudyForge practice quiz yet.")
        elif avg_score is not None and avg_score < 70.0:
            recommendations.append(f"Your recent quiz average is {avg_score}%. Review StudyForge notes and flashcards on weaker topics.")
        if revision_cards > 0:
            recommendations.append(f"You marked {revision_cards} flashcard(s) for revision. Review them in StudyForge.")
        if confirmed_events:
            recommendations.append(f"You have {len(confirmed_events)} confirmed academic deadline(s) tracked in Academic Radar.")
        if pending_tasks > 0:
            recommendations.append(f"You have {pending_tasks} pending revision task(s) in your planner.")

    return {
        "documents_indexed": docs_count,
        "notes_created": notes_count,
        "conversations_started": convs_count,
        "quizzes_attempted": quizzes_attempted,
        "average_quiz_score": avg_score,
        "flashcards_total": len(cards),
        "flashcards_known": known_cards,
        "flashcards_needs_revision": revision_cards,
        "confirmed_deadlines": len(confirmed_events),
        "pending_tasks": pending_tasks,
        "recommendations": recommendations,
    }
