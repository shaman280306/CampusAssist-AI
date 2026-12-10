"use client";

import { useEffect, useState } from "react";
import { BookOpen, Sparkles, CheckCircle2, XCircle, RotateCw, Download, Mic } from "lucide-react";
import { apiFetch, isAbortError } from "@/lib/api";
import { useAbortOnUnmount } from "@/lib/useAbortOnUnmount";
import type { DocumentItem } from "@/lib/types";

interface QuizQuestion {
  question: string;
  options: string[];
  answer_index: number;
  correct_option: string;
  explanation: string;
  page_ref: number;
}

interface FlashcardItem {
  id: string;
  term: string;
  definition: string;
  page_number: number | null;
  status: "new" | "known" | "needs_revision";
  review_count: number;
}

export default function StudyForgeView({
  workspaceId,
  documents,
  initialTab,
}: {
  workspaceId: string;
  documents: DocumentItem[];
  initialTab?: string;
}) {
  const [tab, setTab] = useState<"summary" | "notes" | "quiz" | "flashcards" | "viva">(
    (initialTab as "summary" | "notes" | "quiz" | "flashcards" | "viva") || "summary"
  );
  const [selectedDocId, setSelectedDocId] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Summary
  const [summaryType, setSummaryType] = useState("detailed");
  const [summaryOut, setSummaryOut] = useState("");

  // Notes
  const [notesFormat, setNotesFormat] = useState("exam_oriented");
  const [notesOut, setNotesOut] = useState("");
  const [savedNotes, setSavedNotes] = useState<Array<{ id: string; title: string; subject: string; content: string }>>([]);

  // Quiz / Mock exam
  const [quizCount, setQuizCount] = useState(5);
  const [quizDiff, setQuizDiff] = useState("Medium");
  const [activeQuiz, setActiveQuiz] = useState<{
    quiz_id: string;
    title: string;
    disclaimer: string;
    questions: QuizQuestion[];
  } | null>(null);
  const [quizIdx, setQuizIdx] = useState(0);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [quizResult, setQuizResult] = useState<{
    score: number;
    total_questions: number;
    percentage: number;
    review: Array<{ question_index: number; is_correct: boolean; correct_option: string; explanation: string }>;
  } | null>(null);

  // Flashcards
  const [decks, setDecks] = useState<Array<{ id: string; title: string; cards: FlashcardItem[] }>>([]);
  const [activeDeckIdx, setActiveDeckIdx] = useState(0);
  const [cardIdx, setCardIdx] = useState(0);
  const [flipped, setFlipped] = useState(false);

  // Viva
  const [vivaOut, setVivaOut] = useState("");
  const { withSignal } = useAbortOnUnmount();

  useEffect(() => {
    if (!initialTab || !["summary", "notes", "quiz", "flashcards", "viva"].includes(initialTab)) return;
    const id = setTimeout(() => setTab(initialTab as typeof tab), 0);
    return () => clearTimeout(id);
  }, [initialTab]);

  async function refreshSavedStudyAssets(signal?: AbortSignal) {
    const [nRes, fRes] = await Promise.all([
      apiFetch<{ notes: typeof savedNotes }>(`/studyforge/notes?workspace_id=${encodeURIComponent(workspaceId)}`, { signal }),
      apiFetch<{ decks: typeof decks }>(`/studyforge/flashcards?workspace_id=${encodeURIComponent(workspaceId)}`, { signal }),
    ]);
    if (signal?.aborted) return;
    setSavedNotes(nRes.notes);
    setDecks(fRes.decks);
  }

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      apiFetch<{ notes: typeof savedNotes }>(`/studyforge/notes?workspace_id=${encodeURIComponent(workspaceId)}`, {
        signal: controller.signal,
      }),
      apiFetch<{ decks: typeof decks }>(`/studyforge/flashcards?workspace_id=${encodeURIComponent(workspaceId)}`, {
        signal: controller.signal,
      }),
    ])
      .then(([nRes, fRes]) => {
        if (controller.signal.aborted) return;
        setSavedNotes(nRes.notes);
        setDecks(fRes.decks);
      })
      .catch(() => {});
    return () => {
      controller.abort();
    };
  }, [workspaceId]);

  async function runAction(fn: (signal: AbortSignal) => Promise<void>) {
    setError(null);
    setLoading(true);
    try {
      await withSignal(fn);
    } catch (err: unknown) {
      if (!isAbortError(err)) {
        setError(err instanceof Error ? err.message : "Operation failed.");
      }
    } finally {
      setLoading(false);
    }
  }

  const currentDeck = decks[activeDeckIdx];
  const currentCard = currentDeck?.cards?.[cardIdx];

  return (
    <div className="space-y-5">
      <div className="surface-card p-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-[#21d4fd] flex items-center gap-1.5">
              <Sparkles className="w-4 h-4" /> StudyForge AI Learning Studio
            </div>
            <h2 className="text-xl font-bold mt-1">Personalized Study &amp; Exam Preparation</h2>
          </div>

          <select
            value={selectedDocId}
            onChange={(e) => setSelectedDocId(e.target.value)}
            className="px-3 py-2 rounded-lg bg-[#080d19] border border-blue-500/25 text-xs max-w-xs"
          >
            <option value="">All workspace documents</option>
            {documents.map((d) => (
              <option key={d.id} value={d.id}>
                {d.filename}
              </option>
            ))}
          </select>
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          {[
            { k: "summary", label: "PDF Summarizer" },
            { k: "notes", label: "Notes Generator" },
            { k: "quiz", label: "Mock Exam & MCQs" },
            { k: "flashcards", label: "Flashcards" },
            { k: "viva", label: "Viva Prep" },
          ].map((t) => (
            <button
              key={t.k}
              onClick={() => setTab(t.k as typeof tab)}
              className={`px-3.5 py-2 rounded-lg text-xs font-semibold cursor-pointer transition ${
                tab === t.k
                  ? "bg-[#4f8cff] text-white"
                  : "elevated-card text-[var(--text-secondary)] hover:text-white"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        {error && (
          <div className="mt-4 p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-300 text-xs">
            {error}
          </div>
        )}
      </div>

      {/* TAB 1: SUMMARIZER */}
      {tab === "summary" && (
        <div className="surface-card p-6 space-y-4">
          <div className="flex flex-wrap items-center gap-3">
            <select
              value={summaryType}
              onChange={(e) => setSummaryType(e.target.value)}
              className="px-3 py-2 rounded-lg bg-[#080d19] border border-blue-500/20 text-xs"
            >
              <option value="short">Short Executive Summary</option>
              <option value="detailed">Detailed Academic Summary</option>
              <option value="section_wise">Chapter / Section-Wise Summary</option>
              <option value="concepts">Key Concepts, Formulas &amp; Algorithms</option>
            </select>
            <button
              disabled={loading}
              onClick={() =>
                runAction(async (signal) => {
                  const res = await apiFetch<{ content: string }>("/studyforge/summarize", {
                    method: "POST",
                    body: JSON.stringify({
                      workspace_id: workspaceId,
                      document_id: selectedDocId || null,
                      summary_type: summaryType,
                    }),
                    signal,
                  });
                  if (!signal.aborted) setSummaryOut(res.content);
                })
              }
              className="px-4 py-2 rounded-lg bg-[#4f8cff] hover:bg-[#3b7aed] text-white text-xs font-semibold cursor-pointer"
            >
              {loading ? "Synthesizing..." : "Generate Grounded Summary"}
            </button>
          </div>
          {summaryOut && (
            <div className="elevated-card p-5 text-sm whitespace-pre-wrap leading-relaxed">{summaryOut}</div>
          )}
        </div>
      )}

      {/* TAB 2: NOTES */}
      {tab === "notes" && (
        <div className="surface-card p-6 space-y-4">
          <div className="flex flex-wrap items-center gap-3">
            <select
              value={notesFormat}
              onChange={(e) => setNotesFormat(e.target.value)}
              className="px-3 py-2 rounded-lg bg-[#080d19] border border-blue-500/20 text-xs"
            >
              <option value="quick_revision">Quick Revision Notes</option>
              <option value="exam_oriented">Exam-Oriented Notes</option>
              <option value="formula_algorithm">Formula &amp; Algorithm Sheet</option>
              <option value="viva_prep">Viva Preparation Notes</option>
            </select>
            <button
              disabled={loading}
              onClick={() =>
                runAction(async (signal) => {
                  const res = await apiFetch<{ content: string }>("/studyforge/notes/generate", {
                    method: "POST",
                    body: JSON.stringify({
                      workspace_id: workspaceId,
                      document_id: selectedDocId || null,
                      notes_format: notesFormat,
                    }),
                    signal,
                  });
                  if (signal.aborted) return;
                  setNotesOut(res.content);
                  await refreshSavedStudyAssets(signal);
                })
              }
              className="px-4 py-2 rounded-lg bg-[#4f8cff] text-white text-xs font-semibold cursor-pointer"
            >
              {loading ? "Generating..." : "Generate & Save Notes"}
            </button>
            {notesOut && (
              <button
                onClick={() => {
                  const blob = new Blob([notesOut], { type: "text/markdown" });
                  const url = URL.createObjectURL(blob);
                  const a = document.createElement("a");
                  a.href = url;
                  a.download = `StudyForge_${notesFormat}.md`;
                  a.click();
                  URL.revokeObjectURL(url);
                }}
                className="px-3 py-2 rounded-lg elevated-card text-xs flex items-center gap-1.5 cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" /> Download Markdown
              </button>
            )}
          </div>
          {notesOut && <div className="elevated-card p-5 text-sm whitespace-pre-wrap">{notesOut}</div>}

          {savedNotes.length > 0 && (
            <div className="pt-4 border-t border-blue-500/15 space-y-2">
              <div className="text-xs font-bold uppercase text-[var(--text-secondary)]">
                Saved Notes ({savedNotes.length})
              </div>
              {savedNotes.map((n) => (
                <details key={n.id} className="elevated-card p-3 text-xs">
                  <summary className="font-semibold cursor-pointer">
                    <BookOpen className="w-3.5 h-3.5 inline mr-1.5 text-[#21d4fd]" />
                    {n.title} — {n.subject}
                  </summary>
                  <div className="mt-2 whitespace-pre-wrap text-[var(--text-secondary)]">{n.content}</div>
                </details>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 3: MOCK EXAM & MCQS */}
      {tab === "quiz" && (
        <div className="surface-card p-6 space-y-4">
          <div className="flex flex-wrap items-center gap-3">
            <select
              value={quizCount}
              onChange={(e) => setQuizCount(Number(e.target.value))}
              className="px-3 py-2 rounded-lg bg-[#080d19] border border-blue-500/20 text-xs"
            >
              {[3, 5, 8, 10].map((c) => (
                <option key={c} value={c}>
                  {c} Questions
                </option>
              ))}
            </select>
            <select
              value={quizDiff}
              onChange={(e) => setQuizDiff(e.target.value)}
              className="px-3 py-2 rounded-lg bg-[#080d19] border border-blue-500/20 text-xs"
            >
              <option value="Easy">Easy</option>
              <option value="Medium">Medium</option>
              <option value="Difficult">Difficult</option>
            </select>
            <button
              disabled={loading}
              onClick={() =>
                runAction(async (signal) => {
                  const res = await apiFetch<typeof activeQuiz>("/studyforge/quizzes/generate", {
                    method: "POST",
                    body: JSON.stringify({
                      workspace_id: workspaceId,
                      document_id: selectedDocId || null,
                      count: quizCount,
                      difficulty: quizDiff,
                    }),
                    signal,
                  });
                  if (signal.aborted) return;
                  setActiveQuiz(res);
                  setQuizIdx(0);
                  setAnswers({});
                  setQuizResult(null);
                })
              }
              className="px-4 py-2 rounded-lg bg-[#4f8cff] text-white text-xs font-semibold cursor-pointer"
            >
              {loading ? "Creating Mock Exam..." : "Generate Practice Quiz"}
            </button>
          </div>

          {activeQuiz && !quizResult && activeQuiz.questions[quizIdx] && (
            <div className="elevated-card p-5 space-y-4">
              <div className="text-xs text-amber-300 bg-amber-500/10 border border-amber-500/25 p-2 rounded-lg">
                {activeQuiz.disclaimer}
              </div>
              <div className="flex justify-between text-xs text-[var(--text-secondary)]">
                <span>
                  Question {quizIdx + 1} of {activeQuiz.questions.length}
                </span>
                <span>Source Page: {activeQuiz.questions[quizIdx].page_ref}</span>
              </div>
              <div className="font-semibold text-base">{activeQuiz.questions[quizIdx].question}</div>
              <div className="space-y-2">
                {activeQuiz.questions[quizIdx].options.map((opt, oIdx) => (
                  <button
                    key={oIdx}
                    onClick={() => setAnswers((p) => ({ ...p, [String(quizIdx)]: oIdx }))}
                    className={`w-full text-left p-3 rounded-lg border text-sm cursor-pointer transition ${
                      answers[String(quizIdx)] === oIdx
                        ? "bg-blue-600/25 border-[#4f8cff]"
                        : "bg-[#080d19]/60 border-blue-500/15 hover:border-blue-400/40"
                    }`}
                  >
                    {opt}
                  </button>
                ))}
              </div>
              <div className="flex justify-between pt-2">
                <button
                  disabled={quizIdx === 0}
                  onClick={() => setQuizIdx((i) => i - 1)}
                  className="px-3 py-1.5 rounded-lg elevated-card text-xs disabled:opacity-40 cursor-pointer"
                >
                  Previous
                </button>
                {quizIdx < activeQuiz.questions.length - 1 ? (
                  <button
                    onClick={() => setQuizIdx((i) => i + 1)}
                    className="px-4 py-1.5 rounded-lg bg-[#4f8cff] text-white text-xs font-semibold cursor-pointer"
                  >
                    Next Question
                  </button>
                ) : (
                  <button
                    onClick={() =>
                      runAction(async (signal) => {
                        const res = await apiFetch<typeof quizResult>(
                          `/studyforge/quizzes/${activeQuiz.quiz_id}/submit`,
                          { method: "POST", body: JSON.stringify({ answers }), signal }
                        );
                        if (!signal.aborted) setQuizResult(res);
                      })
                    }
                    className="px-4 py-1.5 rounded-lg bg-emerald-500 text-black text-xs font-bold cursor-pointer"
                  >
                    Submit Mock Exam
                  </button>
                )}
              </div>
            </div>
          )}

          {quizResult && (
            <div className="elevated-card p-5 space-y-3">
              <div className="text-lg font-bold text-emerald-400">
                Score: {quizResult.score} / {quizResult.total_questions} ({quizResult.percentage}%)
              </div>
              {quizResult.review.map((r) => (
                <div key={r.question_index} className="p-3 rounded-lg bg-[#080d19]/70 text-xs space-y-1">
                  <div className="font-semibold flex items-center gap-1.5">
                    {r.is_correct ? (
                      <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                    ) : (
                      <XCircle className="w-4 h-4 text-red-400" />
                    )}
                    Q{r.question_index + 1}: {r.is_correct ? "Correct" : `Correct Answer: ${r.correct_option}`}
                  </div>
                  <div className="text-[var(--text-secondary)]">{r.explanation}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 4: FLASHCARDS */}
      {tab === "flashcards" && (
        <div className="surface-card p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <button
              disabled={loading}
              onClick={() =>
                runAction(async (signal) => {
                  await apiFetch("/studyforge/flashcards/generate", {
                    method: "POST",
                    body: JSON.stringify({
                      workspace_id: workspaceId,
                      document_id: selectedDocId || null,
                      count: 6,
                    }),
                    signal,
                  });
                  await refreshSavedStudyAssets(signal);
                  if (signal.aborted) return;
                  setActiveDeckIdx(0);
                  setCardIdx(0);
                  setFlipped(false);
                })
              }
              className="px-4 py-2 rounded-lg bg-[#4f8cff] text-white text-xs font-semibold cursor-pointer"
            >
              {loading ? "Generating Deck..." : "Generate Flashcard Deck"}
            </button>

            {decks.length > 0 && (
              <select
                value={activeDeckIdx}
                onChange={(e) => {
                  setActiveDeckIdx(Number(e.target.value));
                  setCardIdx(0);
                  setFlipped(false);
                }}
                className="px-3 py-2 rounded-lg bg-[#080d19] border border-blue-500/20 text-xs"
              >
                {decks.map((d, idx) => (
                  <option key={d.id} value={idx}>
                    {d.title} ({d.cards.length} cards)
                  </option>
                ))}
              </select>
            )}
          </div>

          {currentCard ? (
            <div className="space-y-3">
              <div
                onClick={() => setFlipped((f) => !f)}
                className="elevated-card p-8 min-h-[180px] flex flex-col items-center justify-center text-center cursor-pointer hover:border-[#21d4fd]/50 transition"
              >
                <div className="text-[11px] uppercase tracking-widest text-[#21d4fd] mb-2 flex items-center gap-1">
                  <RotateCw className="w-3 h-3" /> {flipped ? "Definition / Answer" : "Concept / Term (Click to Flip)"}
                </div>
                <div className="text-lg font-bold">
                  {flipped ? currentCard.definition : currentCard.term}
                </div>
                <div className="text-[11px] text-[var(--text-secondary)] mt-3">
                  Card {cardIdx + 1} of {currentDeck.cards.length} • Status: {currentCard.status}
                </div>
              </div>

              <div className="flex flex-wrap justify-between gap-2">
                <div className="flex gap-2">
                  <button
                    disabled={cardIdx === 0}
                    onClick={() => {
                      setCardIdx((i) => i - 1);
                      setFlipped(false);
                    }}
                    className="px-3 py-1.5 rounded-lg elevated-card text-xs disabled:opacity-40 cursor-pointer"
                  >
                    Previous
                  </button>
                  <button
                    disabled={cardIdx >= currentDeck.cards.length - 1}
                    onClick={() => {
                      setCardIdx((i) => i + 1);
                      setFlipped(false);
                    }}
                    className="px-3 py-1.5 rounded-lg elevated-card text-xs disabled:opacity-40 cursor-pointer"
                  >
                    Next
                  </button>
                </div>

                <div className="flex gap-2">
                  <button
                    onClick={() =>
                      runAction(async (signal) => {
                        await apiFetch(`/studyforge/flashcards/cards/${currentCard.id}`, {
                          method: "PATCH",
                          body: JSON.stringify({ status: "needs_revision" }),
                          signal,
                        });
                        await refreshSavedStudyAssets(signal);
                      })
                    }
                    className="px-3 py-1.5 rounded-lg bg-amber-500/15 border border-amber-400/35 text-amber-300 text-xs font-semibold cursor-pointer"
                  >
                    Mark for Revision
                  </button>
                  <button
                    onClick={() =>
                      runAction(async (signal) => {
                        await apiFetch(`/studyforge/flashcards/cards/${currentCard.id}`, {
                          method: "PATCH",
                          body: JSON.stringify({ status: "known" }),
                          signal,
                        });
                        await refreshSavedStudyAssets(signal);
                      })
                    }
                    className="px-3 py-1.5 rounded-lg bg-emerald-500/15 border border-emerald-400/35 text-emerald-300 text-xs font-semibold cursor-pointer"
                  >
                    Mark as Known
                  </button>
                </div>
              </div>
            </div>
          ) : (
            <div className="text-xs text-[var(--text-secondary)] py-6 text-center">
              No flashcards created yet. Generate your first revision deck with StudyForge.
            </div>
          )}
        </div>
      )}

      {/* TAB 5: VIVA PREP */}
      {tab === "viva" && (
        <div className="surface-card p-6 space-y-4">
          <button
            disabled={loading}
            onClick={() =>
              runAction(async (signal) => {
                const res = await apiFetch<{ content: string }>("/studyforge/viva", {
                  method: "POST",
                  body: JSON.stringify({
                    workspace_id: workspaceId,
                    document_id: selectedDocId || null,
                  }),
                  signal,
                });
                if (!signal.aborted) setVivaOut(res.content);
              })
            }
            className="px-4 py-2 rounded-lg bg-[#4f8cff] text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
          >
            <Mic className="w-4 h-4" /> {loading ? "Preparing Viva Questions..." : "Generate Viva Voce Questions"}
          </button>
          {vivaOut && <div className="elevated-card p-5 text-sm whitespace-pre-wrap">{vivaOut}</div>}
        </div>
      )}
    </div>
  );
}
