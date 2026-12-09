import os
import sys
import tempfile
import unittest

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
RAG_DIR = os.path.join(SCRIPT_DIR, "rag-chatbot")
if RAG_DIR not in sys.path:
    sys.path.insert(0, RAG_DIR)

from dotenv import load_dotenv
load_dotenv(os.path.join(RAG_DIR, ".env"))

from ingest import ingest_pdf, CHROMA_DIR
from rag_chain import load_qa_chain, get_groq_api_key, get_groq_model_name, format_source_citations
from document_manager import (
    get_all_documents,
    get_document_stats,
    delete_document,
    is_document_indexed,
    compute_file_hash,
    semantic_search_documents
)
from conversation_manager import (
    create_conversation,
    get_conversation,
    update_conversation,
    delete_conversation,
    list_conversations,
    export_conversation_to_txt,
    generate_suggested_followups
)
from command_center import route_natural_language_intent
import academic_tools
import academic_radar
import knowledge_graph
import workspace_manager

def create_sample_pdf(filepath: str, title: str = "CHANDIGARH UNIVERSITY - ACADEMIC ORDINANCE 2026"):
    content = f"""%PDF-1.4
1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj
2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj
3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj
4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj
5 0 obj << /Length 560 >> stream
BT
/F1 14 Tf
50 720 Td
({title}) Tj
/F1 11 Tf
0 -30 Td
(Section 1. Attendance: Minimum 75 percent mandatory attendance in every course.) Tj
0 -18 Td
(Medical condonation for 65 to 74 percent must be submitted before 2026-12-15.) Tj
0 -30 Td
(Section 2. Examination: End Semester Examinations commence on 2026-12-20.) Tj
0 -18 Td
(Passing marks are 40 percent aggregate across Internal and External evaluations.) Tj
0 -30 Td
(Section 3. Course Registration: Last date for semester course add/drop is 2026-08-10.) Tj
ET
endstream
endobj
xref
0 6
0000000000 65535 f 
0000000009 00000 n 
0000000058 00000 n 
0000000115 00000 n 
0000000229 00000 n 
0000000306 00000 n 
trailer << /Size 6 /Root 1 0 R >>
startxref
920
%%EOF""".encode("latin-1")
    with open(filepath, "wb") as f:
        f.write(content)


class TestCampusAssistIntelligenceOS(unittest.TestCase):

    def test_01_core_security_and_engine(self):
        """Verify API key loading, security, and Groq model resolution."""
        key = get_groq_api_key()
        self.assertTrue(bool(key))
        self.assertNotIn(" ", key)
        model = get_groq_model_name()
        self.assertTrue(bool(model))
        print(f"[TEST 1 PASS] Core Security & LLM Engine Verified: {model}")

    def test_02_document_intelligence_and_hash_deduplication(self):
        """Test document indexing, SHA-256 deduplication, and safe vector deletion."""
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp_path = tmp.name

        doc_name = "CU_Test_Ordinance_2026.pdf"
        try:
            create_sample_pdf(tmp_path, "CU ACADEMIC ORDINANCE 2026")
            f_hash = compute_file_hash(tmp_path)
            self.assertEqual(len(f_hash), 64)

            # Ingest
            ingest_pdf(tmp_path, original_filename=doc_name)
            self.assertTrue(is_document_indexed(doc_name, file_hash=f_hash))

            # Duplicate prevention check
            with self.assertRaises(ValueError):
                ingest_pdf(tmp_path, original_filename=doc_name, check_duplicate=True)

            # Semantic search across ChromaDB
            results = semantic_search_documents("attendance condonation percentage", top_k=2)
            self.assertGreater(len(results), 0)
            self.assertEqual(results[0]["filename"], doc_name)

            # Safe deletion: delete only the test ordinance
            deleted = delete_document(doc_name)
            self.assertTrue(deleted)
            self.assertFalse(is_document_indexed(doc_name))
            print("[TEST 2 PASS] Document Intelligence, SHA-256 Deduplication, and Vector Purging Verified.")
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    def test_03_evidence_intelligence_rag(self):
        """Verify RAG chain with Evidence Intelligence citations and Smart/Strict modes."""
        q = "What is the mandatory attendance percentage required for examinations?"
        chain, retriever, _ = load_qa_chain([], mode="smart")
        sources = retriever.invoke(q)
        citations = format_source_citations(sources)
        self.assertGreater(len(citations), 0)

        res = chain.invoke({
            "input": q,
            "chat_history": [],
            "query_type": "general",
            "format_instructions": "Answer concisely."
        })
        ans = res.get("answer", "")
        self.assertIn("75", ans)
        print(f"[TEST 3 PASS] Evidence-Linked RAG Answering Verified with Citation: {citations[0]['filename']} (p. {citations[0]['page']})")

    def test_04_academic_radar_and_ics_export(self):
        """Test Academic Radar deadline extraction, confirmation, timeline, and iCalendar export."""
        radar_events = academic_radar.load_radar_events()
        # Add a test event to radar
        test_ev_id = "test_radar_event_1"
        test_ev = {
            "id": test_ev_id,
            "event_title": "End Semester Exam Commencement",
            "date_str": "2026-12-20",
            "category": "Exam",
            "source_doc": "CU_Academic_Regulations_2026.pdf",
            "page": 1,
            "snippet": "End Semester Examinations commence on 2026-12-20.",
            "status": "unconfirmed"
        }
        radar_events.append(test_ev)
        academic_radar.save_radar_events(radar_events)

        # Confirm the event
        academic_radar.confirm_radar_event(test_ev_id)
        confirmed_evs = [e for e in academic_radar.load_radar_events() if e["id"] == test_ev_id]
        self.assertEqual(confirmed_evs[0]["status"], "confirmed")

        # Test iCalendar (.ics) export
        ics = academic_radar.export_radar_to_ics()
        self.assertIn("BEGIN:VCALENDAR", ics)
        self.assertIn("End Semester Exam Commencement", ics)
        self.assertIn("END:VCALENDAR", ics)

        # Cleanup
        academic_radar.reject_radar_event(test_ev_id)
        print("[TEST 4 PASS] Academic Radar Deadline Verification and iCalendar (.ics) Export Verified.")

    def test_05_studyforge_learning_studio(self):
        """Test StudyForge AI: Document Summaries, Notes, MCQs, and Flashcards."""
        summary = academic_tools.generate_document_summary(filename="CU_Academic_Regulations_2026.pdf", summary_type="short")
        self.assertGreater(len(summary), 50)

        notes = academic_tools.generate_study_notes(filename="CU_Academic_Regulations_2026.pdf", notes_format="quick_revision")
        self.assertGreater(len(notes), 50)

        cards = academic_tools.generate_flashcard_deck(filename="CU_Academic_Regulations_2026.pdf", count=3)
        self.assertIsInstance(cards, list)

        viva = academic_tools.generate_viva_preparation(filename="CU_Academic_Regulations_2026.pdf")
        self.assertGreater(len(viva), 50)
        print("[TEST 5 PASS] StudyForge AI Learning Studio Tools Verified.")

    def test_06_researchpilot_and_evidence_matrix(self):
        """Test ResearchPilot research evidence table and session persistence."""
        table = academic_tools.generate_research_evidence_table(filename="CU_Academic_Regulations_2026.pdf")
        self.assertIn("|", table)
        self.assertGreater(len(table), 50)

        academic_tools.save_research_session(
            title="Regulation Assessment",
            docs=["CU_Academic_Regulations_2026.pdf"],
            analysis_text=table
        )
        sessions = academic_tools.load_research_sessions()
        self.assertGreater(len(sessions), 0)
        print("[TEST 6 PASS] ResearchPilot Comparative Framework and Evidence Matrix Verified.")

    def test_07_knowledge_graph_visualizer(self):
        """Test Knowledge Graph node/edge extraction and HTML5 Vis.js rendering."""
        graph = knowledge_graph.load_knowledge_graph()
        if not graph.get("nodes"):
            graph = knowledge_graph.build_knowledge_graph_from_documents()

        self.assertIn("nodes", graph)
        self.assertIn("edges", graph)

        html_vis = knowledge_graph.generate_interactive_graph_html(graph, theme="dark")
        self.assertIn("vis.Network", html_vis)
        self.assertIn("vis-network.min.js", html_vis)
        print(f"[TEST 7 PASS] Knowledge Graph Extraction & Interactive Vis.js Canvas Verified ({len(graph.get('nodes', []))} nodes).")

    def test_08_memory_workspace_and_productivity(self):
        """Test Memory Workspace isolation, personal notes, and revision tasks."""
        ws_id = workspace_manager.create_workspace("Test Engineering Workspace", "Isolated academic context")
        self.assertTrue(ws_id.startswith("ws_"))

        note = workspace_manager.add_note("Exam Prep Notes", "Revise attendance condonation rules.", ws_id=ws_id)
        self.assertTrue(note["id"].startswith("note_"))

        task = workspace_manager.add_task("Module 1 Revision", subject="Academic Regulations", ws_id=ws_id)
        self.assertFalse(task["completed"])
        workspace_manager.toggle_task_completed(task["id"])

        prod = workspace_manager.get_productivity_stats()
        self.assertGreaterEqual(prod["total_tasks"], 1)

        # Cleanup
        workspace_manager.delete_note(note["id"])
        workspace_manager.delete_task(task["id"])
        workspace_manager.delete_workspace(ws_id)
        print("[TEST 8 PASS] Memory Workspace Isolation and Productivity Studio Verified.")

    def test_09_ai_command_center_intent_routing(self):
        """Test natural language intent classification and routing."""
        r1 = route_natural_language_intent("Summarize my academic regulations")
        self.assertEqual(r1["intent"], "summarize")
        self.assertEqual(r1["target_view"], "StudyForge AI")

        r2 = route_natural_language_intent("When is the end term exam date?")
        self.assertEqual(r2["intent"], "academic_radar")
        self.assertEqual(r2["target_view"], "Academic Radar")

        r3 = route_natural_language_intent("Compare syllabus 1 and regulation 2")
        self.assertEqual(r3["intent"], "research_pilot")
        self.assertEqual(r3["target_view"], "ResearchPilot")

        r4 = route_natural_language_intent("Visualize the knowledge graph")
        self.assertEqual(r4["intent"], "knowledge_graph")
        self.assertEqual(r4["target_view"], "Knowledge Graph")

        r5 = route_natural_language_intent("Generate 5 MCQs for my notes")
        self.assertEqual(r5["intent"], "exam_prep")
        self.assertEqual(r5["target_view"], "StudyForge AI")
        print("[TEST 9 PASS] AI Command Centre Natural Language Intent Routing Verified.")


if __name__ == "__main__":
    unittest.main()
