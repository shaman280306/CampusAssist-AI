import os
import sys
import json
import uuid
from datetime import datetime

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

DATA_DIR = os.path.join(SCRIPT_DIR, "data")
WORKSPACES_FILE = os.path.join(DATA_DIR, "workspaces.json")
NOTES_FILE = os.path.join(DATA_DIR, "notes.json")
TASKS_FILE = os.path.join(DATA_DIR, "revision_tasks.json")
FLASHCARDS_FILE = os.path.join(DATA_DIR, "flashcards.json")


def ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)


# ── Workspace Management ──────────────────────────────────
def load_workspaces() -> dict:
    ensure_data_dir()
    if os.path.exists(WORKSPACES_FILE):
        try:
            with open(WORKSPACES_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    # Default workspaces
    default_ws = {
        "ws_general": {
            "id": "ws_general",
            "name": "General University Workspace",
            "description": "Default workspace containing all university materials.",
            "documents": [],
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
    }
    save_workspaces(default_ws)
    return default_ws


def save_workspaces(workspaces: dict):
    ensure_data_dir()
    try:
        with open(WORKSPACES_FILE, "w", encoding="utf-8") as f:
            json.dump(workspaces, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[WorkspaceManager] Error saving workspaces: {e}")


def create_workspace(name: str, description: str = "", documents: list = None) -> str:
    ws = load_workspaces()
    ws_id = f"ws_{uuid.uuid4().hex[:8]}"
    ws[ws_id] = {
        "id": ws_id,
        "name": name.strip(),
        "description": description.strip(),
        "documents": documents or [],
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    save_workspaces(ws)
    return ws_id


def delete_workspace(ws_id: str) -> bool:
    """Deletes a workspace without deleting underlying documents."""
    ws = load_workspaces()
    if ws_id in ws and ws_id != "ws_general":
        del ws[ws_id]
        save_workspaces(ws)
        return True
    return False


def update_workspace_documents(ws_id: str, documents: list):
    ws = load_workspaces()
    if ws_id in ws:
        ws[ws_id]["documents"] = documents
        save_workspaces(ws)


# ── Notes Management ──────────────────────────────────────
def load_notes() -> list:
    ensure_data_dir()
    if os.path.exists(NOTES_FILE):
        try:
            with open(NOTES_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def save_notes(notes: list):
    ensure_data_dir()
    try:
        with open(NOTES_FILE, "w", encoding="utf-8") as f:
            json.dump(notes, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[WorkspaceManager] Error saving notes: {e}")


def add_note(title: str, content: str, subject: str = "General", ws_id: str = "ws_general") -> dict:
    notes = load_notes()
    note_id = f"note_{uuid.uuid4().hex[:8]}"
    entry = {
        "id": note_id,
        "title": title.strip(),
        "content": content.strip(),
        "subject": subject.strip(),
        "workspace_id": ws_id,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    notes.insert(0, entry)
    save_notes(notes)
    return entry


def delete_note(note_id: str) -> bool:
    notes = load_notes()
    new_notes = [n for n in notes if n["id"] != note_id]
    if len(new_notes) != len(notes):
        save_notes(new_notes)
        return True
    return False


# ── Revision Planner & Tasks ─────────────────────────────
def load_tasks() -> list:
    ensure_data_dir()
    if os.path.exists(TASKS_FILE):
        try:
            with open(TASKS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def save_tasks(tasks: list):
    ensure_data_dir()
    try:
        with open(TASKS_FILE, "w", encoding="utf-8") as f:
            json.dump(tasks, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[WorkspaceManager] Error saving tasks: {e}")


def add_task(topic: str, subject: str = "General", target_date: str = "", priority: str = "Medium", ws_id: str = "ws_general") -> dict:
    tasks = load_tasks()
    task_id = f"task_{uuid.uuid4().hex[:8]}"
    entry = {
        "id": task_id,
        "topic": topic.strip(),
        "subject": subject.strip(),
        "target_date": target_date.strip() or datetime.now().strftime("%Y-%m-%d"),
        "priority": priority,
        "completed": False,
        "workspace_id": ws_id,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    tasks.append(entry)
    save_tasks(tasks)
    return entry


def toggle_task_completed(task_id: str) -> bool:
    tasks = load_tasks()
    for t in tasks:
        if t["id"] == task_id:
            t["completed"] = not t.get("completed", False)
            save_tasks(tasks)
            return True
    return False


def delete_task(task_id: str) -> bool:
    tasks = load_tasks()
    new_tasks = [t for t in tasks if t["id"] != task_id]
    if len(new_tasks) != len(tasks):
        save_tasks(new_tasks)
        return True
    return False


# ── Flashcard Decks Persistence ──────────────────────────
def load_flashcards() -> list:
    ensure_data_dir()
    if os.path.exists(FLASHCARDS_FILE):
        try:
            with open(FLASHCARDS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def save_flashcards(flashcards: list):
    ensure_data_dir()
    try:
        with open(FLASHCARDS_FILE, "w", encoding="utf-8") as f:
            json.dump(flashcards, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[WorkspaceManager] Error saving flashcards: {e}")


def add_flashcard_deck(deck_title: str, cards: list, source_doc: str = "") -> dict:
    """Adds a generated flashcard deck."""
    decks = load_flashcards()
    deck_id = f"deck_{uuid.uuid4().hex[:8]}"
    entry = {
        "id": deck_id,
        "title": deck_title.strip(),
        "source_doc": source_doc,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "cards": cards
    }
    decks.insert(0, entry)
    save_flashcards(decks)
    return entry


# ── Progress Statistics ──────────────────────────────────
def get_productivity_stats() -> dict:
    """Calculates live study progress from actual student actions."""
    tasks = load_tasks()
    notes = load_notes()
    decks = load_flashcards()
    workspaces = load_workspaces()

    total_tasks = len(tasks)
    completed_tasks = sum(1 for t in tasks if t.get("completed", False))
    completion_rate = round((completed_tasks / total_tasks * 100), 1) if total_tasks > 0 else 0.0

    total_cards = sum(len(d.get("cards", [])) for d in decks)

    return {
        "total_workspaces": len(workspaces),
        "total_notes": len(notes),
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "task_completion_rate": completion_rate,
        "total_flashcard_decks": len(decks),
        "total_flashcards": total_cards
    }
