import os
import sys
import re

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)


def route_natural_language_intent(command: str) -> dict:
    """
    Parses natural language commands from the student and routes them
    to the exact functional intelligence module in CampusAssist AI.
    """
    cmd = command.strip().lower()

    # 1. Summarization Intent
    if any(k in cmd for k in ["summarize", "summary", "overview of", "breakdown of"]):
        return {
            "intent": "summarize",
            "target_view": "StudyForge AI",
            "tool_tab": "📑 Document Summarizer",
            "message": "Routing to StudyForge Document Summarizer..."
        }

    # 2. MCQ & Exam Prep Intent
    elif any(k in cmd for k in ["mcq", "quiz", "practice question", "mock test", "exam prep"]):
        return {
            "intent": "exam_prep",
            "target_view": "StudyForge AI",
            "tool_tab": "🎯 Exam Preparation",
            "message": "Routing to StudyForge Exam Preparation Assistant..."
        }

    # 3. Flashcards Intent
    elif any(k in cmd for k in ["flashcard", "flash card", "recall deck", "cards"]):
        return {
            "intent": "flashcards",
            "target_view": "StudyForge AI",
            "tool_tab": "⚡ Interactive Flashcards",
            "message": "Routing to StudyForge Interactive Flashcards..."
        }

    # 4. Viva Voce Preparation Intent
    elif any(k in cmd for k in ["viva", "oral exam", "interview question", "defense"]):
        return {
            "intent": "viva_prep",
            "target_view": "StudyForge AI",
            "tool_tab": "🎤 Viva Voce Prep",
            "message": "Routing to StudyForge Viva Voce Preparation..."
        }

    # 5. Date & Deadline Extraction Intent
    elif any(k in cmd for k in ["date", "deadline", "schedule", "calendar", "when is", "timeline", "radar"]):
        return {
            "intent": "academic_radar",
            "target_view": "Academic Radar",
            "message": "Routing to Academic Radar for Deadline & Event Extraction..."
        }

    # 6. Multi-Document Research & Comparison Intent
    elif any(k in cmd for k in ["compare", "comparison", "research", "methodology", "literature", "gap"]):
        return {
            "intent": "research_pilot",
            "target_view": "ResearchPilot",
            "message": "Routing to ResearchPilot Comparative Analysis Workspace..."
        }

    # 7. Knowledge Graph Intent
    elif any(k in cmd for k in ["graph", "concept map", "network", "visualize relationships", "nodes"]):
        return {
            "intent": "knowledge_graph",
            "target_view": "Knowledge Graph",
            "message": "Opening Knowledge Graph Visualizer..."
        }

    # 8. Document Search Intent
    elif any(k in cmd for k in ["find", "search", "where does it say", "which document"]):
        return {
            "intent": "search_documents",
            "target_view": "CampusMind",
            "query": command,
            "message": f"Searching CampusMind Knowledge Universe for '{command}'..."
        }

    # 9. Concept Explanation Intent
    elif any(k in cmd for k in ["explain", "what is", "meaning of", "how does"]):
        return {
            "intent": "explain_concept",
            "target_view": "StudyForge AI",
            "tool_tab": "💡 Concept Explainer",
            "concept": re.sub(r"^(explain|what is|meaning of|how does)\s*", "", command, flags=re.IGNORECASE).strip(),
            "message": f"Opening StudyForge Concept Explainer..."
        }

    # 10. Default to Evidence-Linked AI Assistant
    else:
        return {
            "intent": "qa_inquiry",
            "target_view": "AI Assistant",
            "prompt": command,
            "message": "Consulting CampusAssist AI Assistant with document grounding..."
        }
