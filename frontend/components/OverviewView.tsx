"use client";

import { useState } from "react";
import {
  FileText,
  Layers,
  MessageSquare,
  Sparkles,
  Send,
  BookOpen,
  CalendarClock,
  GitBranch,
  Microscope,
  ArrowRight,
  BrainCircuit,
} from "lucide-react";
import { apiFetch, isAbortError } from "@/lib/api";
import { useAbortOnUnmount } from "@/lib/useAbortOnUnmount";
import type { ModuleKey } from "@/lib/types";

export interface DashboardData {
  metrics: {
    indexed_documents: number;
    total_pages: number;
    vector_chunks: number;
    questions_asked: number;
    active_workspaces: number;
    study_materials_generated: number;
  };
  recent_documents: Array<{
    id: string;
    filename: string;
    pages: number;
    chunks: number;
    status: string;
    collection: string;
    created_at: string;
  }>;
  recent_conversations: Array<{
    id: string;
    title: string;
    mode: string;
    updated_at: string;
  }>;
  upcoming_deadlines: Array<{
    id: string;
    title: string;
    event_date: string;
    source_filename: string;
  }>;
  my_academic_intelligence: {
    documents_indexed: number;
    notes_created: number;
    conversations_started: number;
    quizzes_attempted: number;
    average_quiz_score: number | null;
    flashcards_total: number;
    flashcards_known: number;
    flashcards_needs_revision: number;
    confirmed_deadlines: number;
    pending_tasks: number;
    recommendations: string[];
  };
}

export default function OverviewView({
  userName,
  data,
  onNavigate,
  onCommandPayload,
}: {
  userName: string;
  data: DashboardData | null;
  onNavigate: (m: ModuleKey) => void;
  onCommandPayload: (payload: { prompt?: string; query?: string; tab?: string }) => void;
}) {
  const [command, setCommand] = useState("");
  const [routingMsg, setRoutingMsg] = useState<string | null>(null);
  const { withSignal } = useAbortOnUnmount();

  async function handleCommand(e: React.FormEvent) {
    e.preventDefault();
    if (!command.trim()) return;
    try {
      const res = await withSignal((signal) =>
        apiFetch<{
          intent: string;
          target_module: ModuleKey;
          message: string;
          prompt?: string;
          query?: string;
          tab?: string;
        }>("/assistant/command-route", {
          method: "POST",
          body: JSON.stringify({ command }),
          signal,
        })
      );
      setRoutingMsg(res.message);
      onCommandPayload({ prompt: res.prompt, query: res.query, tab: res.tab });
      onNavigate(res.target_module);
    } catch (err) {
      if (!isAbortError(err)) setRoutingMsg("Unable to route command right now.");
    }
  }

  const metrics = data?.metrics;
  const intel = data?.my_academic_intelligence;

  return (
    <div className="space-y-6">
      {/* Welcome Hero */}
      <div className="p-6 rounded-2xl bg-gradient-to-br from-[#0d1526] via-[#111c30] to-[#17243a] border border-blue-500/20">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="text-xs font-semibold uppercase tracking-widest text-[#21d4fd]">
              Campus Command Centre
            </div>
            <h2 className="text-2xl font-bold mt-1">
              {userName ? `Welcome to CampusAssist AI, ${userName}` : "Welcome to CampusAssist AI"}
            </h2>
            <p className="text-sm text-[var(--text-secondary)] mt-1">
              Your academic universe, intelligently connected. Search documents, verify evidence,
              generate study assets, and track deadlines in your private workspace.
            </p>
          </div>
          <button
            onClick={() => onNavigate("documents")}
            className="shrink-0 px-4 py-2.5 rounded-xl bg-[#4f8cff] hover:bg-[#3b7aed] text-white text-sm font-semibold flex items-center gap-2 transition cursor-pointer"
          >
            Upload Documents <ArrowRight className="w-4 h-4" />
          </button>
        </div>

        {/* AI Command Bar */}
        <form onSubmit={handleCommand} className="mt-5 flex gap-2">
          <input
            value={command}
            onChange={(e) => setCommand(e.target.value)}
            placeholder="AI Command Centre: e.g. 'Summarize my syllabus', 'Create practice MCQs', 'Extract exam dates', 'Compare papers'..."
            className="flex-1 px-4 py-2.5 rounded-xl bg-[#080d19]/80 border border-blue-400/25 text-sm text-[var(--text-primary)] focus:outline-none focus:border-[#21d4fd]"
          />
          <button
            type="submit"
            className="px-4 py-2.5 rounded-xl bg-[#21d4fd]/15 border border-[#21d4fd]/40 text-[#21d4fd] hover:bg-[#21d4fd]/25 text-sm font-semibold flex items-center gap-1.5 transition cursor-pointer"
          >
            <Send className="w-4 h-4" /> Route
          </button>
        </form>
        {routingMsg && <div className="mt-2 text-xs text-[#21d4fd]">{routingMsg}</div>}
      </div>

      {/* Real Metrics Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
        {[
          { label: "Indexed Docs", val: metrics?.indexed_documents ?? 0 },
          { label: "Total Pages", val: metrics?.total_pages ?? 0 },
          { label: "Vector Chunks", val: metrics?.vector_chunks ?? 0 },
          { label: "Questions Asked", val: metrics?.questions_asked ?? 0 },
          { label: "Workspaces", val: metrics?.active_workspaces ?? 1 },
          { label: "Study Assets", val: metrics?.study_materials_generated ?? 0 },
        ].map((m) => (
          <div key={m.label} className="surface-card p-4">
            <div className="text-2xl font-extrabold text-[#4f8cff]">{m.val}</div>
            <div className="text-[11px] uppercase tracking-wider text-[var(--text-secondary)] font-semibold mt-1">
              {m.label}
            </div>
          </div>
        ))}
      </div>

      {/* Quick Actions */}
      <div>
        <h3 className="text-sm font-semibold uppercase tracking-wider text-[var(--text-secondary)] mb-3">
          Quick Intelligence Actions
        </h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {[
            { label: "Ask CampusAssist", icon: MessageSquare, mod: "assistant" as ModuleKey },
            { label: "Upload Documents", icon: FileText, mod: "documents" as ModuleKey },
            { label: "Generate Study Notes", icon: BookOpen, mod: "studyforge" as ModuleKey, tab: "notes" },
            { label: "Create Practice Quiz", icon: Sparkles, mod: "studyforge" as ModuleKey, tab: "quiz" },
            { label: "Explore Knowledge Graph", icon: GitBranch, mod: "graph" as ModuleKey },
            { label: "Semantic Search", icon: Layers, mod: "campusmind" as ModuleKey },
            { label: "Extract Deadlines", icon: CalendarClock, mod: "radar" as ModuleKey },
            { label: "Research Comparison", icon: Microscope, mod: "research" as ModuleKey },
          ].map((a) => {
            const Icon = a.icon;
            return (
              <button
                key={a.label}
                onClick={() => {
                  if (a.tab) onCommandPayload({ tab: a.tab });
                  onNavigate(a.mod);
                }}
                className="elevated-card p-3.5 text-left hover:border-[#21d4fd]/50 transition flex items-center gap-3 cursor-pointer"
              >
                <Icon className="w-4 h-4 text-[#21d4fd] shrink-0" />
                <span className="text-sm font-medium">{a.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* My Academic Intelligence + Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="surface-card p-5">
          <div className="flex items-center gap-2 mb-3">
            <BrainCircuit className="w-5 h-5 text-[#21d4fd]" />
            <h3 className="font-bold text-base">My Academic Intelligence</h3>
          </div>
          <div className="grid grid-cols-2 gap-3 text-xs mb-4">
            <div className="elevated-card p-3">
              <div className="text-[var(--text-secondary)]">Quizzes Attempted</div>
              <div className="text-lg font-bold mt-0.5">{intel?.quizzes_attempted ?? 0}</div>
            </div>
            <div className="elevated-card p-3">
              <div className="text-[var(--text-secondary)]">Avg Quiz Score</div>
              <div className="text-lg font-bold mt-0.5">
                {intel?.average_quiz_score !== null && intel?.average_quiz_score !== undefined
                  ? `${intel.average_quiz_score}%`
                  : "No attempts"}
              </div>
            </div>
            <div className="elevated-card p-3">
              <div className="text-[var(--text-secondary)]">Flashcards Known / Review</div>
              <div className="text-lg font-bold mt-0.5">
                {intel?.flashcards_known ?? 0} / {intel?.flashcards_needs_revision ?? 0}
              </div>
            </div>
            <div className="elevated-card p-3">
              <div className="text-[var(--text-secondary)]">Confirmed Deadlines</div>
              <div className="text-lg font-bold mt-0.5">{intel?.confirmed_deadlines ?? 0}</div>
            </div>
          </div>
          <div className="space-y-2">
            {(intel?.recommendations || []).map((rec, idx) => (
              <div
                key={idx}
                className="text-xs p-2.5 rounded-lg bg-blue-500/10 border border-blue-400/20 text-[var(--text-primary)]"
              >
                {rec}
              </div>
            ))}
          </div>
        </div>

        <div className="surface-card p-5 space-y-4">
          <h3 className="font-bold text-base">Recent Activity</h3>
          <div>
            <div className="text-xs font-semibold text-[var(--text-secondary)] uppercase mb-2">
              Recent Documents
            </div>
            {data?.recent_documents?.length ? (
              <div className="space-y-2">
                {data.recent_documents.map((d) => (
                  <div key={d.id} className="elevated-card px-3 py-2 flex justify-between items-center text-xs">
                    <span className="font-medium truncate">{d.filename}</span>
                    <span className="font-mono-meta text-[var(--text-secondary)]">
                      {d.pages}p • {d.status}
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-xs text-[var(--text-secondary)]">
                No documents indexed yet. Upload a PDF to begin.
              </div>
            )}
          </div>

          <div>
            <div className="text-xs font-semibold text-[var(--text-secondary)] uppercase mb-2">
              Recent Consultations
            </div>
            {data?.recent_conversations?.length ? (
              <div className="space-y-2">
                {data.recent_conversations.map((c) => (
                  <div key={c.id} className="elevated-card px-3 py-2 flex justify-between items-center text-xs">
                    <span className="font-medium truncate">{c.title}</span>
                    <span className="font-mono-meta text-[#21d4fd] uppercase">{c.mode}</span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-xs text-[var(--text-secondary)]">No conversations yet.</div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
