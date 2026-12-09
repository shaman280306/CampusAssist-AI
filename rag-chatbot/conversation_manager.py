import os
import sys
import json
import uuid
from datetime import datetime

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

DATA_DIR = os.path.join(SCRIPT_DIR, "data")
CONVERSATIONS_PATH = os.path.join(DATA_DIR, "conversations.json")


def ensure_data_dir():
    """Ensure data storage directory exists."""
    os.makedirs(DATA_DIR, exist_ok=True)


def load_conversations() -> dict:
    """Loads all conversations from local JSON storage."""
    ensure_data_dir()
    if os.path.exists(CONVERSATIONS_PATH):
        try:
            with open(CONVERSATIONS_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[ConversationManager] Error reading conversations: {e}")
    return {}


def save_conversations(conversations: dict):
    """Saves conversations to local JSON storage."""
    ensure_data_dir()
    try:
        with open(CONVERSATIONS_PATH, "w", encoding="utf-8") as f:
            json.dump(conversations, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[ConversationManager] Error saving conversations: {e}")


def create_conversation(title: str = "New Academic Inquiry") -> str:
    """Creates a new conversation session and returns its unique ID."""
    convs = load_conversations()
    conv_id = f"conv_{int(datetime.now().timestamp())}_{uuid.uuid4().hex[:6]}"
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    convs[conv_id] = {
        "id": conv_id,
        "title": title,
        "created_at": now_str,
        "updated_at": now_str,
        "messages": []
    }
    save_conversations(convs)
    return conv_id


def get_conversation(conv_id: str) -> dict:
    """Retrieves a specific conversation by ID."""
    convs = load_conversations()
    return convs.get(conv_id)


def update_conversation(conv_id: str, messages: list, title: str = None) -> bool:
    """Updates messages and timestamp for an active conversation."""
    convs = load_conversations()
    if conv_id not in convs:
        # Create if not present
        convs[conv_id] = {
            "id": conv_id,
            "title": title or "Academic Inquiry",
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "messages": messages
        }
    else:
        convs[conv_id]["messages"] = messages
        convs[conv_id]["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Auto-generate title from first human message if title is default
        if (not title or convs[conv_id]["title"] == "New Academic Inquiry") and messages:
            first_user_msg = next((m["content"] for m in messages if m.get("role") == "user"), None)
            if first_user_msg:
                clean_title = first_user_msg.strip()
                if len(clean_title) > 60:
                    clean_title = clean_title[:60] + "..."
                convs[conv_id]["title"] = clean_title
        elif title:
            convs[conv_id]["title"] = title

    save_conversations(convs)
    return True


def delete_conversation(conv_id: str) -> bool:
    """Deletes a conversation from storage."""
    convs = load_conversations()
    if conv_id in convs:
        del convs[conv_id]
        save_conversations(convs)
        return True
    return False


def clear_all_conversations() -> bool:
    """Clears all conversations from storage."""
    save_conversations({})
    return True


def list_conversations() -> list:
    """Lists all stored conversations sorted by updated_at descending."""
    convs = load_conversations()
    items = list(convs.values())
    items.sort(key=lambda x: x.get("updated_at", ""), reverse=True)
    return items


def get_conversation_stats() -> dict:
    """Computes total inquiries and questions across stored conversations."""
    convs = load_conversations()
    total_convs = len(convs)
    total_questions = 0
    for c in convs.values():
        total_questions += sum(1 for m in c.get("messages", []) if m.get("role") == "user")
    return {
        "total_conversations": total_convs,
        "total_questions": total_questions
    }


def export_conversation_to_txt(conv_id: str, indexed_files: list = None) -> str:
    """Generates an academic consultation transcript in plain text."""
    conv = get_conversation(conv_id)
    if not conv:
        return "Conversation not found."

    lines = []
    lines.append("=" * 72)
    lines.append("CAMPUSASSIST AI — OFFICIAL ACADEMIC CONSULTATION TRANSCRIPT")
    lines.append(f"Session Title: {conv.get('title', 'Academic Inquiry')}")
    lines.append(f"Date Created: {conv.get('created_at', 'Unknown')}")
    lines.append(f"Last Updated: {conv.get('updated_at', 'Unknown')}")
    docs_str = ", ".join(indexed_files) if indexed_files else "None registered"
    lines.append(f"Indexed University Documents: {docs_str}")
    lines.append("=" * 72)
    lines.append("")

    for idx, msg in enumerate(conv.get("messages", []), start=1):
        role = "Student / Scholar" if msg.get("role") == "user" else "CampusAssist AI"
        lines.append(f"[{role} - Step {idx}]")
        lines.append(msg.get("content", "").strip())
        
        # Include sources if attached to message
        if msg.get("sources"):
            lines.append("--- Cited Document References ---")
            for src in msg["sources"]:
                lines.append(f"  • {src.get('filename')} (Page {src.get('page')}): {src.get('snippet')}")
        lines.append("")

    lines.append("=" * 72)
    lines.append("Transcript generated by CampusAssist AI — Your Intelligent University Companion")
    return "\n".join(lines)


def generate_suggested_followups(query: str, answer: str) -> list:
    """
    Generates intelligent, context-aware follow-up question suggestions
    for students based on the query pattern and topic.
    """
    q_low = query.lower()
    ans_low = answer.lower()
    suggestions = []

    if any(k in q_low for k in ["attendance", "present", "absent", "condonation"]):
        suggestions.extend([
            "What is the procedure to submit a medical certificate for attendance condonation?",
            "What happens if attendance falls below the minimum required percentage?",
            "Are there attendance exemptions for sports or university cultural events?"
        ])
    elif any(k in q_low for k in ["exam", "marks", "grade", "passing", "cgpa", "sgpa"]):
        suggestions.extend([
            "What is the re-evaluation and paper-checking procedure?",
            "How is the internal continuous assessment calculated?",
            "What are the rules regarding supplementary / backlog examinations?"
        ])
    elif any(k in q_low for k in ["syllabus", "module", "topic", "subject", "credit"]):
        suggestions.extend([
            "What are the prescribed textbooks and reference materials?",
            "Summarize the practical lab experiments for this course.",
            "What are the prerequisites required before taking this subject?"
        ])
    elif any(k in q_low for k in ["deadline", "calendar", "date", "holiday", "schedule"]):
        suggestions.extend([
            "What is the last date for semester registration or fee submission?",
            "When are the mid-term evaluations scheduled?",
            "What is the academic schedule for the upcoming semester break?"
        ])
    else:
        # Default smart academic follow-ups
        suggestions.extend([
            "Can you explain this regulation in simpler terms?",
            "What are the key deadlines associated with this policy?",
            "Summarize the main action items students must follow."
        ])

    return suggestions[:3]
