import os
import sys
import tempfile
import unittest

# Ensure rag-chatbot directory is in sys.path
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
RAG_DIR = os.path.join(SCRIPT_DIR, "rag-chatbot")
if RAG_DIR not in sys.path:
    sys.path.insert(0, RAG_DIR)

from dotenv import load_dotenv
load_dotenv(os.path.join(RAG_DIR, ".env"))

from ingest import ingest_pdf, CHROMA_DIR
from rag_chain import load_qa_chain, get_groq_api_key, get_groq_model_name, format_source_citations
from document_manager import (
    add_document_to_registry,
    get_all_documents,
    get_document_stats,
    delete_document,
    is_document_indexed,
    sync_registry_with_chroma
)
from conversation_manager import (
    create_conversation,
    get_conversation,
    update_conversation,
    delete_conversation,
    list_conversations,
    get_conversation_stats,
    export_conversation_to_txt,
    generate_suggested_followups
)
import academic_tools
from app import classify_query, is_retrieval_needed

def create_sample_pdf(filepath: str, title: str = "CHANDIGARH UNIVERSITY - ACADEMIC REGULATIONS 2026"):
    """Generates a minimal valid PDF containing university regulations."""
    content = f"""%PDF-1.4
1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj
2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj
3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj
4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj
5 0 obj << /Length 520 >> stream
BT
/F1 14 Tf
50 720 Td
({title}) Tj
/F1 11 Tf
0 -30 Td
(Section 1. Attendance Requirements: A minimum of 75 percent attendance is mandatory) Tj
0 -18 Td
(in every registered course to be eligible to appear for the End Semester Examinations.) Tj
0 -18 Td
(Students with attendance between 65 and 74 percent may request condonation on valid) Tj
0 -18 Td
(medical grounds certified by the university health center.) Tj
0 -30 Td
(Section 2. Grading and Passing Criteria: The minimum passing mark in any theoretical) Tj
0 -18 Td
(course is 40 percent. Continuous Internal Assessment contributes 40 percent and End) Tj
0 -18 Td
(Semester Examination contributes 60 percent to the final composite score.) Tj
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
880
%%EOF""".encode("latin-1")
    with open(filepath, "wb") as f:
        f.write(content)


class TestCampusAssistAIAdvanced(unittest.TestCase):

    def test_01_secure_env_and_groq(self):
        """Phase 7: Security check for Groq API key and model resolution."""
        key = get_groq_api_key()
        self.assertTrue(bool(key))
        self.assertNotIn(" ", key)
        model = get_groq_model_name()
        self.assertTrue(bool(model))
        print(f"[TEST 1 PASS] Groq API securely configured. Model: {model}")

    def test_02_document_manager_and_duplicate_prevention(self):
        """Phase 1: Ingestion, registry persistence, duplicate detection, and safe deletion."""
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp_path = tmp.name

        test_doc_name = "Test_Syllabus_CS2026.pdf"
        try:
            create_sample_pdf(tmp_path, "TEST SYLLABUS COMPUTER SCIENCE 2026")
            ingest_pdf(tmp_path, original_filename=test_doc_name)

            # Check duplicate detection
            self.assertTrue(is_document_indexed(test_doc_name), "Document should be recorded as indexed")
            with self.assertRaises(ValueError):
                ingest_pdf(tmp_path, original_filename=test_doc_name, check_duplicate=True)

            # Verify stats
            stats = get_document_stats()
            self.assertGreaterEqual(stats["total_documents"], 1)

            # Safe deletion: remove only test document
            deleted = delete_document(test_doc_name)
            self.assertTrue(deleted, "Document should be deleted successfully")
            self.assertFalse(is_document_indexed(test_doc_name), "Document should no longer be indexed")
            print("[TEST 2 PASS] Document ingestion, duplicate prevention, and safe deletion verified.")
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    def test_03_rag_chain_smart_and_strict_modes(self):
        """Phase 2: RAG answer generation, Smart/Strict modes, and transparent citations."""
        chat_history = []
        q = "What is the minimum attendance requirement for examinations?"

        # Smart Mode
        chain_smart, retriever, _ = load_qa_chain(chat_history, mode="smart")
        sources = retriever.invoke(q)
        citations = format_source_citations(sources)
        self.assertGreater(len(citations), 0)
        self.assertTrue(bool(citations[0]["filename"]))
        self.assertTrue(bool(citations[0]["page"]))

        res_smart = chain_smart.invoke({
            "input": q,
            "chat_history": [],
            "query_type": "general",
            "format_instructions": "Answer concisely."
        })
        self.assertIn("75", res_smart.get("answer", ""))

        # Strict Mode
        chain_strict, _, _ = load_qa_chain(chat_history, mode="strict")
        res_strict = chain_strict.invoke({
            "input": q,
            "chat_history": [],
            "query_type": "general",
            "format_instructions": "Answer concisely."
        })
        self.assertIn("75", res_strict.get("answer", ""))
        print(f"[TEST 3 PASS] RAG Smart & Strict modes working with citations: {citations[0]['filename']} (Page {citations[0]['page']})")

    def test_04_conversation_management(self):
        """Phase 3: Conversation creation, auto-titling, follow-ups, and export."""
        cid = create_conversation()
        self.assertTrue(cid.startswith("conv_"))

        update_conversation(cid, [
            {"role": "user", "content": "What are the rules regarding attendance condonation?"},
            {"role": "assistant", "content": "Medical condonation is available between 65% and 74%."}
        ])

        conv = get_conversation(cid)
        self.assertIn("attendance", conv["title"].lower())

        followups = generate_suggested_followups("attendance rules", "75 percent required")
        self.assertGreaterEqual(len(followups), 1)

        txt = export_conversation_to_txt(cid, ["CU_Academic_Regulations_2026.pdf"])
        self.assertIn("CAMPUSASSIST AI", txt)
        self.assertIn("attendance condonation", txt.lower())

        delete_conversation(cid)
        print("[TEST 4 PASS] Conversation management, auto-titling, follow-ups, and TXT export verified.")

    def test_05_academic_dashboard_metrics(self):
        """Phase 4: Dashboard data verification (real authentic metrics)."""
        doc_stats = get_document_stats()
        self.assertIn("total_documents", doc_stats)
        self.assertIn("total_pages", doc_stats)
        self.assertIn("total_chunks", doc_stats)

        conv_stats = get_conversation_stats()
        self.assertIn("total_conversations", conv_stats)
        self.assertIn("total_questions", conv_stats)
        print(f"[TEST 5 PASS] Dashboard metrics verified: {doc_stats['total_documents']} docs, {doc_stats['total_pages']} pages, {conv_stats['total_questions']} questions.")

    def test_06_smart_academic_tools(self):
        """Phase 5: Document summarizer, exam prep generator, info extractor, concept explainer."""
        # 1. Summary
        summary = academic_tools.generate_document_summary(filename="CU_Academic_Regulations_2026.pdf")
        self.assertGreater(len(summary), 100)

        # 2. Key Info Extractor
        info = academic_tools.extract_key_information(filename="CU_Academic_Regulations_2026.pdf")
        self.assertGreater(len(info), 100)

        # 3. Concept Explainer
        concept = academic_tools.explain_concept_in_depth("attendance condonation", filename="CU_Academic_Regulations_2026.pdf")
        self.assertGreater(len(concept), 100)
        print("[TEST 6 PASS] Smart academic study tools (Summarizer, Extractor, Explainer) verified.")


if __name__ == "__main__":
    unittest.main()
