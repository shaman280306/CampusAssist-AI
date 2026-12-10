"use client";

import { useEffect, useRef, useState } from "react";
import {
  Send,
  Plus,
  Trash2,
  Download,
  Copy,
  Check,
  ShieldCheck,
  AlertTriangle,
  Info,
  ChevronDown,
  ChevronUp,
} from "lucide-react";
import { apiFetch, getTokens, isAbortError } from "@/lib/api";
import { useAbortOnUnmount } from "@/lib/useAbortOnUnmount";
import type { ChatMessageItem, ConversationSummary, DocumentItem } from "@/lib/types";

export default function AssistantView({
  workspaceId,
  documents,
  initialPrompt,
  onClearInitialPrompt,
}: {
  workspaceId: string;
  documents: DocumentItem[];
  initialPrompt?: string;
  onClearInitialPrompt: () => void;
}) {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessageItem[]>([]);
  const [mode, setMode] = useState<"smart" | "strict">("smart");
  const [input, setInput] = useState("");
  const [selectedDocIds, setSelectedDocIds] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [openEvidence, setOpenEvidence] = useState<Record<string, boolean>>({});
  const [searchConv, setSearchConv] = useState("");
  const tempIdRef = useRef(0);
  const { withSignal } = useAbortOnUnmount();

  async function loadConversations(signal?: AbortSignal) {
    const res = await apiFetch<{ conversations: ConversationSummary[] }>(
      `/assistant/conversations?workspace_id=${encodeURIComponent(workspaceId)}`,
      { signal }
    );
    if (signal?.aborted) return;
    setConversations(res.conversations);
    if (res.conversations.length > 0 && !activeConvId) {
      await selectConversation(res.conversations[0].id, signal);
    }
  }

  async function selectConversation(convId: string, externalSignal?: AbortSignal) {
    setActiveConvId(convId);
    try {
      const execute = async (signal: AbortSignal) => {
        const detail = await apiFetch<{ messages: ChatMessageItem[]; mode: "smart" | "strict" }>(
          `/assistant/conversations/${convId}`,
          { signal }
        );
        if (signal.aborted) return;
        setMessages(detail.messages || []);
        if (detail.mode) setMode(detail.mode);
      };
      if (externalSignal) {
        await execute(externalSignal);
      } else {
        await withSignal(execute);
      }
    } catch (err) {
      if (!isAbortError(err)) throw err;
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    (async () => {
      try {
        const res = await apiFetch<{ conversations: ConversationSummary[] }>(
          `/assistant/conversations?workspace_id=${encodeURIComponent(workspaceId)}`,
          { signal: controller.signal }
        );
        if (controller.signal.aborted) return;
        setConversations(res.conversations);
        if (res.conversations.length > 0) {
          const firstId = res.conversations[0].id;
          setActiveConvId(firstId);
          const detail = await apiFetch<{ messages: ChatMessageItem[]; mode: "smart" | "strict" }>(
            `/assistant/conversations/${firstId}`,
            { signal: controller.signal }
          );
          if (controller.signal.aborted) return;
          setMessages(detail.messages || []);
          if (detail.mode) setMode(detail.mode);
        } else {
          setActiveConvId(null);
          setMessages([]);
        }
      } catch {
        // ignore initial load or abort error
      }
    })();
    return () => {
      controller.abort();
    };
  }, [workspaceId]);

  useEffect(() => {
    if (!initialPrompt) return;
    const id = setTimeout(() => {
      setInput(initialPrompt);
      onClearInitialPrompt();
    }, 0);
    return () => clearTimeout(id);
  }, [initialPrompt, onClearInitialPrompt]);

  async function handleNewChat() {
    try {
      await withSignal(async (signal) => {
        const created = await apiFetch<{ id: string }>("/assistant/conversations", {
          method: "POST",
          body: JSON.stringify({ workspace_id: workspaceId, mode }),
          signal,
        });
        if (signal.aborted) return;
        setActiveConvId(created.id);
        setMessages([]);
        await loadConversations(signal);
      });
    } catch (err) {
      if (!isAbortError(err)) throw err;
    }
  }

  async function handleDeleteConv(id: string) {
    try {
      await withSignal(async (signal) => {
        await apiFetch(`/assistant/conversations/${id}`, { method: "DELETE", signal });
        if (signal.aborted) return;
        if (activeConvId === id) {
          setActiveConvId(null);
          setMessages([]);
        }
        await loadConversations(signal);
      });
    } catch (err) {
      if (!isAbortError(err)) throw err;
    }
  }

  async function handleAsk(questionText?: string) {
    const q = (questionText ?? input).trim();
    if (!q || loading) return;
    setError(null);
    setLoading(true);
    setInput("");

    // Optimistic user bubble
    tempIdRef.current += 1;
    const tempUser: ChatMessageItem = {
      id: `temp-${tempIdRef.current}`,
      role: "user",
      content: q,
      query_category: "general",
      evidence_status: "N/A",
      followups: [],
      citations: [],
      created_at: "",
    };
    setMessages((prev) => [...prev, tempUser]);

    try {
      await withSignal(async (signal) => {
        const res = await apiFetch<{
          conversation_id: string;
          message_id: string;
          answer: string;
          evidence_status: ChatMessageItem["evidence_status"];
          query_category: string;
          citations: ChatMessageItem["citations"];
          followups: string[];
        }>("/assistant/ask", {
          method: "POST",
          body: JSON.stringify({
            workspace_id: workspaceId,
            conversation_id: activeConvId,
            question: q,
            mode,
            document_ids: selectedDocIds.length > 0 ? selectedDocIds : null,
          }),
          signal,
        });
        if (signal.aborted) return;

        setActiveConvId(res.conversation_id);
        const aiMsg: ChatMessageItem = {
          id: res.message_id,
          role: "assistant",
          content: res.answer,
          query_category: res.query_category,
          evidence_status: res.evidence_status,
          followups: res.followups,
          citations: res.citations,
          created_at: new Date().toISOString(),
        };
        setMessages((prev) => [...prev, aiMsg]);
        await loadConversations(signal);
      });
    } catch (err: unknown) {
      if (!isAbortError(err)) {
        setError(err instanceof Error ? err.message : "Failed to generate response.");
      }
    } finally {
      setLoading(false);
    }
  }

  async function handleExport() {
    if (!activeConvId) return;
    try {
      await withSignal(async (signal) => {
        const { access } = getTokens();
        const apiBase = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";
        const res = await fetch(`${apiBase}/assistant/conversations/${activeConvId}/export`, {
          headers: { Authorization: `Bearer ${access}` },
          signal,
        });
        const text = await res.text();
        if (signal.aborted) return;
        const blob = new Blob([text], { type: "text/plain" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `CampusAssist_Transcript_${activeConvId.slice(0, 8)}.txt`;
        a.click();
        URL.revokeObjectURL(url);
      });
    } catch (err) {
      if (!isAbortError(err)) {
        setError(err instanceof Error ? err.message : "Export failed.");
      }
    }
  }

  function renderEvidenceBadge(status: ChatMessageItem["evidence_status"]) {
    if (status === "DOCUMENT VERIFIED") {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-md bg-emerald-500/15 border border-emerald-500/35 text-emerald-400 text-[11px] font-bold">
          <ShieldCheck className="w-3.5 h-3.5" /> [DOCUMENT VERIFIED]
        </span>
      );
    }
    if (status === "GENERAL ACADEMIC GUIDANCE") {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-md bg-blue-500/15 border border-blue-400/35 text-[#4f8cff] text-[11px] font-bold">
          <Info className="w-3.5 h-3.5" /> [GENERAL ACADEMIC GUIDANCE]
        </span>
      );
    }
    if (status === "INSUFFICIENT DOCUMENT EVIDENCE") {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-md bg-amber-500/15 border border-amber-400/35 text-amber-400 text-[11px] font-bold">
          <AlertTriangle className="w-3.5 h-3.5" /> [INSUFFICIENT DOCUMENT EVIDENCE]
        </span>
      );
    }
    return null;
  }

  const filteredConvs = conversations.filter((c) =>
    c.title.toLowerCase().includes(searchConv.toLowerCase())
  );

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
      {/* Conversations List */}
      <div className="lg:col-span-3 surface-card p-4 flex flex-col max-h-[75vh]">
        <button
          onClick={handleNewChat}
          className="w-full py-2 rounded-lg bg-[#4f8cff] hover:bg-[#3b7aed] text-white text-xs font-semibold flex items-center justify-center gap-1.5 cursor-pointer"
        >
          <Plus className="w-4 h-4" /> New Consultation
        </button>

        <input
          value={searchConv}
          onChange={(e) => setSearchConv(e.target.value)}
          placeholder="Search conversations..."
          className="mt-3 px-3 py-1.5 rounded-lg bg-[#080d19] border border-blue-500/20 text-xs"
        />

        <div className="mt-3 space-y-1.5 overflow-y-auto flex-1">
          {filteredConvs.map((c) => (
            <div
              key={c.id}
              className={`p-2.5 rounded-lg text-xs flex items-center justify-between gap-2 cursor-pointer transition ${
                activeConvId === c.id
                  ? "bg-blue-500/20 border border-[#4f8cff]/50"
                  : "elevated-card hover:border-blue-400/40"
              }`}
              onClick={() => selectConversation(c.id)}
            >
              <div className="truncate font-medium">{c.title}</div>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  handleDeleteConv(c.id);
                }}
                aria-label="Delete conversation"
                className="text-[var(--text-secondary)] hover:text-red-400 shrink-0 cursor-pointer"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          ))}
          {filteredConvs.length === 0 && (
            <div className="text-xs text-[var(--text-secondary)] py-4 text-center">
              No conversations yet.
            </div>
          )}
        </div>
      </div>

      {/* Main Chat Area */}
      <div className="lg:col-span-9 surface-card p-5 flex flex-col min-h-[75vh]">
        <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-blue-500/15">
          <div className="flex items-center gap-2">
            <button
              onClick={() => setMode("smart")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                mode === "smart"
                  ? "bg-[#4f8cff] text-white"
                  : "elevated-card text-[var(--text-secondary)]"
              }`}
            >
              Smart Mode
            </button>
            <button
              onClick={() => setMode("strict")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                mode === "strict"
                  ? "bg-amber-500 text-black"
                  : "elevated-card text-[var(--text-secondary)]"
              }`}
            >
              Strict Document Mode
            </button>
          </div>

          <div className="flex items-center gap-2">
            {documents.length > 0 && (
              <select
                value={selectedDocIds[0] || ""}
                onChange={(e) => setSelectedDocIds(e.target.value ? [e.target.value] : [])}
                className="px-2.5 py-1.5 rounded-lg bg-[#080d19] border border-blue-500/20 text-xs max-w-[200px]"
              >
                <option value="">All workspace documents</option>
                {documents.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.filename}
                  </option>
                ))}
              </select>
            )}
            {activeConvId && (
              <button
                onClick={handleExport}
                className="px-3 py-1.5 rounded-lg elevated-card text-xs font-medium flex items-center gap-1.5 hover:border-[#21d4fd]/40 cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" /> Export TXT
              </button>
            )}
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto py-4 space-y-4 max-h-[55vh]">
          {messages.length === 0 && (
            <div className="p-6 elevated-card text-center">
              <h3 className="font-bold text-base">Evidence-Grounded Academic Assistant</h3>
              <p className="text-xs text-[var(--text-secondary)] mt-1 max-w-lg mx-auto">
                Ask questions about your uploaded PDFs. Every answer is tagged with its evidence state
                and cites exact source filenames and page numbers.
              </p>
            </div>
          )}

          {messages.map((m) => (
            <div
              key={m.id}
              className={`p-4 rounded-xl ${
                m.role === "user"
                  ? "bg-blue-600/15 border border-blue-500/25 ml-8"
                  : "elevated-card mr-4"
              }`}
            >
              <div className="flex items-center justify-between gap-2 mb-2">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-xs font-bold uppercase tracking-wider text-[#21d4fd]">
                    {m.role === "user" ? "You" : "CampusAssist AI"}
                  </span>
                  {m.role === "assistant" && renderEvidenceBadge(m.evidence_status)}
                </div>
                {m.role === "assistant" && (
                  <button
                    onClick={() => {
                      navigator.clipboard.writeText(m.content);
                      setCopiedId(m.id);
                      setTimeout(() => setCopiedId(null), 1500);
                    }}
                    className="text-xs text-[var(--text-secondary)] hover:text-white flex items-center gap-1 cursor-pointer"
                  >
                    {copiedId === m.id ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                    {copiedId === m.id ? "Copied" : "Copy"}
                  </button>
                )}
              </div>

              <div className="text-sm whitespace-pre-wrap leading-relaxed">{m.content}</div>

              {/* Citations Evidence Panel */}
              {m.citations && m.citations.length > 0 && (
                <div className="mt-3 pt-2 border-t border-blue-500/15">
                  <button
                    onClick={() =>
                      setOpenEvidence((prev) => ({ ...prev, [m.id]: !prev[m.id] }))
                    }
                    className="text-xs font-semibold text-[#21d4fd] flex items-center gap-1 cursor-pointer"
                  >
                    {openEvidence[m.id] ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                    Evidence Panel ({m.citations.length} source excerpts)
                  </button>
                  {openEvidence[m.id] && (
                    <div className="mt-2 space-y-2">
                      {m.citations.map((c, idx) => (
                        <div
                          key={idx}
                          className="p-2.5 rounded-lg bg-[#080d19]/70 border-l-2 border-[#21d4fd] text-xs"
                        >
                          <div className="font-semibold text-[#21d4fd]">
                            #{c.rank_order} {c.filename} — Page {c.page_number ?? "Unavailable"}
                          </div>
                          <div className="text-[var(--text-secondary)] italic mt-1">&ldquo;{c.snippet}&rdquo;</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* Suggested Followups */}
              {m.role === "assistant" && m.followups && m.followups.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {m.followups.map((fup, idx) => (
                    <button
                      key={idx}
                      onClick={() => handleAsk(fup)}
                      className="text-[11px] px-2.5 py-1 rounded-full bg-blue-500/10 border border-blue-400/25 hover:border-[#21d4fd] text-[var(--text-primary)] cursor-pointer transition"
                    >
                      {fup}
                    </button>
                  ))}
                </div>
              )}
            </div>
          ))}

          {loading && (
            <div className="p-4 elevated-card text-xs text-[#21d4fd]">
              Retrieving tenant-scoped vectors, reranking evidence, and generating response...
            </div>
          )}
        </div>

        {error && (
          <div className="mb-2 p-2.5 rounded-lg bg-red-500/10 border border-red-500/30 text-red-300 text-xs">
            {error}
          </div>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleAsk();
          }}
          className="pt-3 border-t border-blue-500/15 flex gap-2"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a question grounded in your workspace documents..."
            className="flex-1 px-4 py-2.5 rounded-xl bg-[#080d19] border border-blue-500/25 text-sm focus:outline-none focus:border-[#4f8cff]"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="px-5 py-2.5 rounded-xl bg-[#4f8cff] hover:bg-[#3b7aed] disabled:opacity-50 text-white text-sm font-semibold flex items-center gap-1.5 cursor-pointer"
          >
            <Send className="w-4 h-4" /> Ask
          </button>
        </form>
      </div>
    </div>
  );
}
