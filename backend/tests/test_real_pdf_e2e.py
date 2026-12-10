import os
import tempfile
import unittest

TEST_DB = os.path.join(tempfile.gettempdir(), "campusassist_real_pdf_e2e.db")
if os.path.exists(TEST_DB):
    os.remove(TEST_DB)
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.replace(os.sep, '/')}"
os.environ["APP_ENV"] = "development"

from fastapi.testclient import TestClient
from backend.main import app
from backend.db.database import init_db


EXP6_PATH = os.getenv("TEST_PDF_EXP6", "").strip()
EXP8_PATH = os.getenv("TEST_PDF_EXP8", "").strip()


class TestRealAcademicPDFsE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)

    @unittest.skipUnless(
        bool(EXP6_PATH) and bool(EXP8_PATH) and os.path.exists(EXP6_PATH) and os.path.exists(EXP8_PATH),
        "External PDF paths not configured (set TEST_PDF_EXP6 and TEST_PDF_EXP8 to run this real-PDF E2E test).",
    )
    def test_real_academic_pdfs_all_modules(self):
        # 1. Register User A, verify, onboard, sign in, refresh
        r_a = self.client.post(
            "/api/v1/auth/signup",
            json={"email": "realpdf_a@university.edu", "password": "Password123!", "full_name": "Real Tester A"},
        )
        self.assertEqual(r_a.status_code, 201)
        data_a = r_a.json()
        ws_a = data_a["default_workspace_id"]
        self.client.post("/api/v1/auth/verify-email", json={"token": data_a["dev_verification_token"]})
        self.client.patch(
            "/api/v1/auth/me/profile",
            headers={"Authorization": f"Bearer {data_a['access_token']}"},
            json={"institution": "Chandigarh University", "course_program": "CSE", "onboarded": True},
        )

        r_login = self.client.post(
            "/api/v1/auth/signin",
            json={"email": "realpdf_a@university.edu", "password": "Password123!"},
        )
        self.assertEqual(r_login.status_code, 200)
        tokens_a = r_login.json()
        r_ref = self.client.post("/api/v1/auth/refresh", json={"refresh_token": tokens_a["refresh_token"]})
        self.assertEqual(r_ref.status_code, 200)
        headers_a = {"Authorization": f"Bearer {r_ref.json()['access_token']}"}

        # 2. Upload both real PDFs
        exp6_name = os.path.basename(EXP6_PATH)
        exp8_name = os.path.basename(EXP8_PATH)
        with open(EXP6_PATH, "rb") as f6:
            up6 = self.client.post(
                "/api/v1/documents/upload",
                headers=headers_a,
                data={"workspace_id": ws_a, "sync": "true"},
                files={"file": (exp6_name, f6.read(), "application/pdf")},
            )
        self.assertEqual(up6.status_code, 201, up6.text)
        doc6 = up6.json()
        self.assertEqual(doc6["status"], "completed")
        self.assertGreater(doc6["page_count"], 0)

        with open(EXP8_PATH, "rb") as f8:
            up8 = self.client.post(
                "/api/v1/documents/upload",
                headers=headers_a,
                data={"workspace_id": ws_a, "sync": "true"},
                files={"file": (exp8_name, f8.read(), "application/pdf")},
            )
        self.assertEqual(up8.status_code, 201, up8.text)
        doc8 = up8.json()
        self.assertEqual(doc8["status"], "completed")
        self.assertGreater(doc8["page_count"], 0)

        # 3. CampusMind semantic search on real PDFs
        cm = self.client.get(
            "/api/v1/search/semantic",
            headers=headers_a,
            params={"q": "fuzzy control system tip", "workspace_id": ws_a, "top_k": 4},
        )
        self.assertEqual(cm.status_code, 200)
        self.assertGreater(cm.json()["count"], 0)

        # 4. RAG Q&A + Evidence Citations on Experiment 8
        qa = self.client.post(
            "/api/v1/assistant/ask",
            headers=headers_a,
            json={
                "workspace_id": ws_a,
                "question": "What is the aim and fuzzy control system tip output in Experiment 8?",
                "mode": "strict",
            },
        )
        self.assertEqual(qa.status_code, 200, qa.text)
        qa_json = qa.json()
        self.assertEqual(qa_json["evidence_status"], "DOCUMENT VERIFIED")
        self.assertGreater(len(qa_json["citations"]), 0)
        self.assertIn(exp8_name, [c["filename"] for c in qa_json["citations"]])

        # 5. StudyForge: Summary, Notes, Quiz, Flashcards, Viva
        sum_res = self.client.post(
            "/api/v1/studyforge/summarize",
            headers=headers_a,
            json={"workspace_id": ws_a, "document_id": doc8["id"], "summary_type": "short"},
        )
        self.assertEqual(sum_res.status_code, 200)
        self.assertGreater(len(sum_res.json()["content"]), 50)

        notes_res = self.client.post(
            "/api/v1/studyforge/notes/generate",
            headers=headers_a,
            json={"workspace_id": ws_a, "document_id": doc8["id"], "notes_format": "quick_revision"},
        )
        self.assertEqual(notes_res.status_code, 200)

        fc_res = self.client.post(
            "/api/v1/studyforge/flashcards/generate",
            headers=headers_a,
            json={"workspace_id": ws_a, "document_id": doc8["id"], "count": 3},
        )
        self.assertEqual(fc_res.status_code, 201)
        card_id = fc_res.json()["cards"][0]["id"]
        self.assertEqual(
            self.client.patch(
                f"/api/v1/studyforge/flashcards/cards/{card_id}",
                headers=headers_a,
                json={"status": "known"},
            ).status_code,
            200,
        )

        # 6. ResearchPilot multi-document comparison
        rp = self.client.post(
            "/api/v1/research/compare",
            headers=headers_a,
            json={
                "workspace_id": ws_a,
                "document_ids": [doc6["id"], doc8["id"]],
                "research_question": "Compare objectives and methods across Experiment 6 and Experiment 8",
            },
        )
        self.assertEqual(rp.status_code, 201, rp.text)
        self.assertGreater(len(rp.json()["analysis"]), 100)

        # 7. Workspace isolation check (new workspace has 0 docs)
        ws2 = self.client.post(
            "/api/v1/workspaces",
            headers=headers_a,
            json={"name": "Isolated WS 2", "description": "Empty isolated workspace"},
        ).json()
        ws2_docs = self.client.get("/api/v1/documents", headers=headers_a, params={"workspace_id": ws2["id"]}).json()
        self.assertEqual(len(ws2_docs["documents"]), 0)

        # 8. Delete Experiment 6 and verify Experiment 8 remains intact
        del6 = self.client.delete(f"/api/v1/documents/{doc6['id']}", headers=headers_a)
        self.assertEqual(del6.status_code, 200)
        rem_docs = self.client.get("/api/v1/documents", headers=headers_a, params={"workspace_id": ws_a}).json()["documents"]
        self.assertEqual(len(rem_docs), 1)
        self.assertEqual(rem_docs[0]["id"], doc8["id"])

        # 9. Cross-user isolation with User B
        r_b = self.client.post(
            "/api/v1/auth/signup",
            json={"email": "realpdf_b@university.edu", "password": "Password123!", "full_name": "Real Tester B"},
        )
        headers_b = {"Authorization": f"Bearer {r_b.json()['access_token']}"}
        ws_b = r_b.json()["default_workspace_id"]
        self.assertEqual(len(self.client.get("/api/v1/documents", headers=headers_b).json()["documents"]), 0)
        qa_b = self.client.post(
            "/api/v1/assistant/ask",
            headers=headers_b,
            json={"workspace_id": ws_b, "question": "What is Experiment 8?", "mode": "strict"},
        ).json()
        self.assertEqual(qa_b["evidence_status"], "INSUFFICIENT DOCUMENT EVIDENCE")

        # Cleanup
        self.client.delete("/api/v1/auth/me", headers=headers_a)
        self.client.delete("/api/v1/auth/me", headers=headers_b)


if __name__ == "__main__":
    unittest.main()
