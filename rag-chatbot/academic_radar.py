import os
import sys
import json
import uuid
import re
from datetime import datetime

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

DATA_DIR = os.path.join(SCRIPT_DIR, "data")
RADAR_FILE = os.path.join(DATA_DIR, "academic_radar.json")
CHROMA_DIR = os.path.join(SCRIPT_DIR, "chroma_db")


def ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)


def load_radar_events() -> list:
    """Loads all extracted academic dates and events."""
    ensure_data_dir()
    if os.path.exists(RADAR_FILE):
        try:
            with open(RADAR_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def save_radar_events(events: list):
    """Saves radar events to disk."""
    ensure_data_dir()
    try:
        with open(RADAR_FILE, "w", encoding="utf-8") as f:
            json.dump(events, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[AcademicRadar] Error saving events: {e}")


def scan_and_extract_deadlines(max_chunks: int = 12) -> list:
    """
    Scans indexed ChromaDB chunks using LLM and date regex to discover
    academic dates, submission deadlines, exam windows, and regulations.
    """
    import chromadb
    from academic_tools import get_tool_llm

    events = load_radar_events()
    existing_keys = set((e.get("event_title"), e.get("date_str")) for e in events)

    try:
        client = chromadb.PersistentClient(path=CHROMA_DIR)
        col = client.get_collection("langchain")
        res = col.get(limit=max_chunks)
        documents = res.get("documents", [])
        metadatas = res.get("metadatas", [])
    except Exception as e:
        print(f"[AcademicRadar] Error accessing ChromaDB: {e}")
        return events

    if not documents:
        return events

    llm = get_tool_llm(temperature=0.1)
    
    # Process batches of chunks
    combined_samples = []
    for doc_text, meta in zip(documents[:max_chunks], metadatas[:max_chunks]):
        src = os.path.basename(meta.get("source", "Campus Document"))
        page = meta.get("page", 0)
        page_num = page + 1 if isinstance(page, int) else 1
        combined_samples.append(f"[File: {src} | Page: {page_num}]\n{doc_text[:600]}")

    full_context = "\n\n---\n\n".join(combined_samples)

    prompt = f"""You are an academic date and event extraction engine for CampusAssist AI.
Analyze the following excerpts from uploaded university documents and identify all specific academic dates, windows, deadlines, examination periods, semester registrations, or condonation submission dates.

If no exact dates appear, extract any relative deadline rules (e.g. "within 7 days of medical leave", "prior to end semester exam").
Return ONLY a valid JSON array of objects with the following schema:
[
  {{
    "event_title": "Short descriptive event title",
    "date_str": "YYYY-MM-DD or readable date string",
    "category": "Exam" | "Deadline" | "Registration" | "Regulation",
    "source_doc": "Filename from context",
    "page": 1,
    "snippet": "Short excerpt where date/rule appears"
  }}
]

If no academic dates or deadlines are present, return an empty array: []

Document Excerpts:
{full_context}
"""
    try:
        response = llm.invoke(prompt)
        content = response.content.strip()
        # Clean markdown codeblocks if LLM returned ```json ... ```
        if content.startswith("```"):
            content = re.sub(r"^```[a-zA-Z]*\n", "", content)
            content = re.sub(r"```$", "", content).strip()

        extracted = json.loads(content)
        if isinstance(extracted, list):
            for item in extracted:
                title = item.get("event_title", "").strip()
                d_str = item.get("date_str", "").strip()
                if not title or not d_str:
                    continue
                if (title, d_str) in existing_keys:
                    continue

                event_obj = {
                    "id": f"radar_{uuid.uuid4().hex[:8]}",
                    "event_title": title,
                    "date_str": d_str,
                    "category": item.get("category", "Deadline"),
                    "source_doc": item.get("source_doc", "Campus Document"),
                    "page": item.get("page", 1),
                    "snippet": item.get("snippet", ""),
                    "status": "unconfirmed",
                    "extracted_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
                events.append(event_obj)
                existing_keys.add((title, d_str))

            save_radar_events(events)
    except Exception as e:
        print(f"[AcademicRadar] Extraction parsing warning: {e}")

    return events


def confirm_radar_event(event_id: str, new_date: str = None, new_title: str = None):
    """Confirms or edits an unconfirmed date."""
    events = load_radar_events()
    for e in events:
        if e.get("id") == event_id:
            e["status"] = "confirmed"
            if new_date:
                e["date_str"] = new_date.strip()
            if new_title:
                e["event_title"] = new_title.strip()
            break
    save_radar_events(events)


def reject_radar_event(event_id: str):
    """Rejects or removes an event."""
    events = load_radar_events()
    events = [e for e in events if e.get("id") != event_id]
    save_radar_events(events)


def export_radar_to_ics() -> str:
    """
    Exports confirmed academic radar events into standard iCalendar (.ics) format
    compatible with Apple Calendar, Google Calendar, and Microsoft Outlook.
    """
    events = [e for e in load_radar_events() if e.get("status") == "confirmed"]
    now_stamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//CampusAssist AI//Academic Radar//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:CampusAssist Academic Deadlines"
    ]

    for ev in events:
        ev_id = ev.get("id", str(uuid.uuid4()))
        title = ev.get("event_title", "Academic Event").replace(",", "\\,").replace(";", "\\;")
        doc_src = ev.get("source_doc", "CampusAssist")
        snippet = ev.get("snippet", "").replace("\n", " ").replace(",", "\\,")

        # Parse date if standard YYYY-MM-DD
        d_str = ev.get("date_str", "")
        clean_date = re.sub(r"[^\d-]", "", d_str)
        if len(clean_date) == 10 and clean_date.count("-") == 2:
            dt_start = clean_date.replace("-", "")
            date_line = f"DTSTART;VALUE=DATE:{dt_start}\nDTEND;VALUE=DATE:{dt_start}"
        else:
            # Fallback to today
            today_str = datetime.utcnow().strftime("%Y%m%d")
            date_line = f"DTSTART;VALUE=DATE:{today_str}\nDTEND;VALUE=DATE:{today_str}"

        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{ev_id}@campusassist.ai",
            f"DTSTAMP:{now_stamp}",
            date_line,
            f"SUMMARY:{title}",
            f"DESCRIPTION:Extracted from {doc_src} (Page {ev.get('page')}). {snippet}",
            "STATUS:CONFIRMED",
            "END:VEVENT"
        ])

    lines.append("END:VCALENDAR")
    return "\r\n".join(lines)
