"use client";

import { useEffect, useState } from "react";
import {
  Microscope,
  CalendarClock,
  Check,
  X,
  Download,
  GitBranch,
  History,
  FolderKanban,
  Timer,
  Trash2,
  Shield,
  Pencil,
} from "lucide-react";
import { apiFetch, getTokens, clearTokens, isAbortError } from "@/lib/api";
import { useAbortOnUnmount } from "@/lib/useAbortOnUnmount";
import type { DocumentItem, WorkspaceItem, UserAccount } from "@/lib/types";

export function ResearchPilotView({
  workspaceId,
  documents,
}: {
  workspaceId: string;
  documents: DocumentItem[];
}) {
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [question, setQuestion] = useState("");
  const [analysis, setAnalysis] = useState("");
  const [sessions, setSessions] = useState<Array<{ id: string; title: string; analysis: string; created_at: string }>>([]);
  const [loading, setLoading] = useState(false);
  const { withSignal } = useAbortOnUnmount();

  async function loadSessions(signal?: AbortSignal) {
    const res = await apiFetch<{ sessions: typeof sessions }>(
      `/research/sessions?workspace_id=${encodeURIComponent(workspaceId)}`,
      { signal }
    );
    if (!signal?.aborted) setSessions(res.sessions);
  }

  useEffect(() => {
    const controller = new AbortController();
    apiFetch<{ sessions: typeof sessions }>(
      `/research/sessions?workspace_id=${encodeURIComponent(workspaceId)}`,
      { signal: controller.signal }
    )
      .then((res) => {
        if (!controller.signal.aborted) setSessions(res.sessions);
      })
      .catch(() => {});
    return () => {
      controller.abort();
    };
  }, [workspaceId]);

  async function handleCompare() {
    if (selectedIds.length < 2) return;
    setLoading(true);
    try {
      await withSignal(async (signal) => {
        const res = await apiFetch<{ analysis: string }>("/research/compare", {
          method: "POST",
          body: JSON.stringify({
            workspace_id: workspaceId,
            document_ids: selectedIds,
            research_question: question,
            title: `Comparison (${selectedIds.length} documents)`,
          }),
          signal,
        });
        if (signal.aborted) return;
        setAnalysis(res.analysis);
        await loadSessions(signal);
      });
    } catch (err) {
      if (!isAbortError(err)) throw err;
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-5">
      <div className="surface-card p-6 space-y-4">
        <div className="text-xs font-semibold uppercase tracking-wider text-[#21d4fd] flex items-center gap-1.5">
          <Microscope className="w-4 h-4" /> ResearchPilot Workspace
        </div>
        <h2 className="text-xl font-bold">Multi-Document Comparison &amp; Evidence Matrices</h2>
        <div className="flex flex-wrap gap-2">
          {documents.map((d) => {
            const active = selectedIds.includes(d.id);
            return (
              <button
                key={d.id}
                onClick={() =>
                  setSelectedIds((prev) =>
                    prev.includes(d.id) ? prev.filter((id) => id !== d.id) : [...prev, d.id]
                  )
                }
                className={`px-3 py-1.5 rounded-lg text-xs cursor-pointer border ${
                  active
                    ? "bg-blue-600/25 border-[#4f8cff] text-white"
                    : "elevated-card text-[var(--text-secondary)]"
                }`}
              >
                {d.filename}
              </button>
            );
          })}
        </div>
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Optional research focus (e.g., Compare methodologies, datasets, and limitations)"
          className="w-full px-3.5 py-2 rounded-lg bg-[#080d19] border border-blue-500/20 text-sm"
        />
        <button
          disabled={loading || selectedIds.length < 2}
          onClick={handleCompare}
          className="px-4 py-2 rounded-lg bg-[#4f8cff] disabled:opacity-50 text-white text-xs font-semibold cursor-pointer"
        >
          {loading ? "Synthesizing Evidence Matrix..." : "Compare Selected Documents"}
        </button>
        {analysis && <div className="elevated-card p-5 text-sm whitespace-pre-wrap">{analysis}</div>}
      </div>

      {sessions.length > 0 && (
        <div className="surface-card p-5 space-y-2">
          <h3 className="font-bold text-sm">Saved Research Sessions</h3>
          {sessions.map((s) => (
            <details key={s.id} className="elevated-card p-3 text-xs">
              <summary className="font-semibold cursor-pointer">
                {s.title} ({new Date(s.created_at).toLocaleDateString()})
              </summary>
              <div className="mt-2 whitespace-pre-wrap text-[var(--text-secondary)]">{s.analysis}</div>
            </details>
          ))}
        </div>
      )}
    </div>
  );
}

export function AcademicRadarView({ workspaceId }: { workspaceId: string }) {
  const [events, setEvents] = useState<
    Array<{
      id: string;
      title: string;
      event_date: string;
      category: string;
      source_filename: string;
      page_number: number | null;
      snippet: string;
      status: string;
    }>
  >([]);
  const [scanning, setScanning] = useState(false);
  const [manualTitle, setManualTitle] = useState("");
  const [manualDate, setManualDate] = useState("");
  const [editingEvId, setEditingEvId] = useState<string | null>(null);
  const [editEvTitle, setEditEvTitle] = useState("");
  const [editEvDate, setEditEvDate] = useState("");
  const { withSignal } = useAbortOnUnmount();

  async function loadEvents(signal?: AbortSignal) {
    const res = await apiFetch<{ events: typeof events }>(
      `/academic-radar/events?workspace_id=${encodeURIComponent(workspaceId)}`,
      { signal }
    );
    if (!signal?.aborted) setEvents(res.events);
  }

  useEffect(() => {
    const controller = new AbortController();
    apiFetch<{ events: typeof events }>(
      `/academic-radar/events?workspace_id=${encodeURIComponent(workspaceId)}`,
      { signal: controller.signal }
    )
      .then((res) => {
        if (!controller.signal.aborted) setEvents(res.events);
      })
      .catch(() => {});
    return () => {
      controller.abort();
    };
  }, [workspaceId]);

  async function handleScan() {
    setScanning(true);
    try {
      await withSignal(async (signal) => {
        await apiFetch("/academic-radar/scan", {
          method: "POST",
          body: JSON.stringify({ workspace_id: workspaceId }),
          signal,
        });
        await loadEvents(signal);
      });
    } catch (err) {
      if (!isAbortError(err)) throw err;
    } finally {
      setScanning(false);
    }
  }

  async function handleExportIcs() {
    const { access } = getTokens();
    const apiBase = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";
    const res = await fetch(`${apiBase}/academic-radar/export.ics?workspace_id=${encodeURIComponent(workspaceId)}`, {
      headers: { Authorization: `Bearer ${access}` },
    });
    const text = await res.text();
    const blob = new Blob([text], { type: "text/calendar" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "CampusAssist_Academic_Radar.ics";
    a.click();
    URL.revokeObjectURL(url);
  }

  const unconfirmed = events.filter((e) => e.status === "unconfirmed");
  const confirmed = events.filter((e) => e.status === "confirmed");

  return (
    <div className="space-y-5">
      <div className="surface-card p-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="text-xs font-semibold uppercase tracking-wider text-[#21d4fd] flex items-center gap-1.5">
            <CalendarClock className="w-4 h-4" /> Academic Radar
          </div>
          <h2 className="text-xl font-bold mt-1">Deadline Extraction &amp; Verification Timeline</h2>
        </div>
        <div className="flex gap-2">
          <button
            disabled={scanning}
            onClick={handleScan}
            className="px-4 py-2 rounded-lg bg-[#4f8cff] text-white text-xs font-semibold cursor-pointer"
          >
            {scanning ? "Scanning Documents..." : "Scan PDFs for Dates"}
          </button>
          <button
            onClick={handleExportIcs}
            className="px-4 py-2 rounded-lg elevated-card text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" /> Export .ICS
          </button>
        </div>
      </div>

      {/* Verification Queue */}
      {unconfirmed.length > 0 && (
        <div className="surface-card p-5 space-y-3">
          <h3 className="font-bold text-sm text-amber-300">Pending Review ({unconfirmed.length})</h3>
          {unconfirmed.map((ev) => (
            <div key={ev.id} className="elevated-card p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
              {editingEvId === ev.id ? (
                <div className="flex flex-wrap gap-2 items-center w-full">
                  <input
                    value={editEvTitle}
                    onChange={(e) => setEditEvTitle(e.target.value)}
                    className="flex-1 px-2.5 py-1.5 rounded bg-[#080d19] border border-blue-500/30 text-xs"
                  />
                  <input
                    value={editEvDate}
                    onChange={(e) => setEditEvDate(e.target.value)}
                    className="px-2.5 py-1.5 rounded bg-[#080d19] border border-blue-500/30 text-xs font-mono-meta"
                  />
                  <button
                    onClick={async () => {
                      await apiFetch(`/academic-radar/events/${ev.id}`, {
                        method: "PATCH",
                        body: JSON.stringify({ title: editEvTitle, event_date: editEvDate, status: "confirmed" }),
                      });
                      setEditingEvId(null);
                      await loadEvents();
                    }}
                    className="px-3 py-1.5 rounded bg-emerald-500/20 text-emerald-300 font-semibold cursor-pointer"
                  >
                    Save &amp; Confirm
                  </button>
                  <button
                    onClick={() => setEditingEvId(null)}
                    className="px-2.5 py-1.5 rounded elevated-card cursor-pointer"
                  >
                    Cancel
                  </button>
                </div>
              ) : (
                <>
                  <div>
                    <div className="font-semibold text-sm">{ev.title}</div>
                    <div className="text-[#21d4fd] font-mono-meta">{ev.event_date}</div>
                    <div className="text-[var(--text-secondary)] mt-0.5">
                      Source: {ev.source_filename} (p. {ev.page_number ?? "?"})
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <button
                      onClick={() => {
                        setEditingEvId(ev.id);
                        setEditEvTitle(ev.title);
                        setEditEvDate(ev.event_date);
                      }}
                      className="px-3 py-1.5 rounded-lg elevated-card text-xs font-semibold flex items-center gap-1 cursor-pointer"
                    >
                      <Pencil className="w-3.5 h-3.5" /> Edit
                    </button>
                    <button
                      onClick={async () => {
                        await apiFetch(`/academic-radar/events/${ev.id}`, {
                          method: "PATCH",
                          body: JSON.stringify({ status: "confirmed" }),
                        });
                        await loadEvents();
                      }}
                      className="px-3 py-1.5 rounded-lg bg-emerald-500/20 text-emerald-300 font-semibold flex items-center gap-1 cursor-pointer"
                    >
                      <Check className="w-3.5 h-3.5" /> Confirm
                    </button>
                    <button
                      onClick={async () => {
                        await apiFetch(`/academic-radar/events/${ev.id}`, {
                          method: "PATCH",
                          body: JSON.stringify({ status: "rejected" }),
                        });
                        await loadEvents();
                      }}
                      className="px-3 py-1.5 rounded-lg bg-red-500/20 text-red-300 font-semibold flex items-center gap-1 cursor-pointer"
                    >
                      <X className="w-3.5 h-3.5" /> Reject
                    </button>
                  </div>
                </>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Confirmed Timeline + Manual Add */}
      <div className="surface-card p-5 space-y-4">
        <h3 className="font-bold text-base">Confirmed Academic Timeline ({confirmed.length})</h3>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!manualTitle || !manualDate) return;
            await apiFetch("/academic-radar/events", {
              method: "POST",
              body: JSON.stringify({
                workspace_id: workspaceId,
                title: manualTitle,
                event_date: manualDate,
                category: "Deadline",
              }),
            });
            setManualTitle("");
            setManualDate("");
            await loadEvents();
          }}
          className="flex flex-wrap gap-2"
        >
          <input
            value={manualTitle}
            onChange={(e) => setManualTitle(e.target.value)}
            placeholder="Add manual deadline..."
            className="flex-1 px-3 py-2 rounded-lg bg-[#080d19] border border-blue-500/20 text-xs"
          />
          <input
            type="date"
            value={manualDate}
            onChange={(e) => setManualDate(e.target.value)}
            className="px-3 py-2 rounded-lg bg-[#080d19] border border-blue-500/20 text-xs"
          />
          <button type="submit" className="px-4 py-2 rounded-lg bg-[#4f8cff] text-white text-xs font-semibold cursor-pointer">
            Add Event
          </button>
        </form>

        <div className="space-y-3 border-l-2 border-[#4f8cff]/40 pl-4">
          {confirmed.map((ev) => (
            <div key={ev.id} className="elevated-card p-3.5 text-xs">
              <div className="font-mono-meta text-[#21d4fd] font-bold">{ev.event_date}</div>
              <div className="font-semibold text-sm mt-0.5">{ev.title}</div>
              {ev.source_filename && (
                <div className="text-[var(--text-secondary)] mt-0.5">
                  Source: {ev.source_filename} (p. {ev.page_number ?? "?"})
                </div>
              )}
            </div>
          ))}
          {confirmed.length === 0 && (
            <div className="text-xs text-[var(--text-secondary)]">No confirmed deadlines yet.</div>
          )}
        </div>
      </div>
    </div>
  );
}

export function KnowledgeGraphView({ workspaceId }: { workspaceId: string }) {
  const [graph, setGraph] = useState<{
    nodes: Array<{ id: string; label: string; type: string; description: string; source_doc: string; page: number }>;
    edges: Array<{ source: string; target: string; relation: string }>;
  }>({ nodes: [], edges: [] });
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState("");
  const { withSignal } = useAbortOnUnmount();
  const [loading, setLoading] = useState(false);

  async function loadGraph(rebuild = false) {
    setLoading(true);
    try {
      await withSignal(async (signal) => {
        const res = await apiFetch<typeof graph>(
          `/knowledge-graph?workspace_id=${encodeURIComponent(workspaceId)}&rebuild=${rebuild}`,
          { signal }
        );
        if (signal.aborted) return;
        setGraph(res);
        if (res.nodes?.length) setSelectedNodeId(res.nodes[0].id);
      });
    } catch (err) {
      if (!isAbortError(err)) throw err;
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    apiFetch<typeof graph>(
      `/knowledge-graph?workspace_id=${encodeURIComponent(workspaceId)}&rebuild=false`,
      { signal: controller.signal }
    )
      .then((res) => {
        if (controller.signal.aborted) return;
        setGraph(res);
        if (res.nodes?.length) setSelectedNodeId(res.nodes[0].id);
      })
      .catch(() => {});
    return () => {
      controller.abort();
    };
  }, [workspaceId]);

  const nodes = (graph.nodes || []).filter((n) =>
    n.label.toLowerCase().includes(searchTerm.toLowerCase())
  );
  const nodePositions = new Map<string, { x: number; y: number }>();
  const cx = 360;
  const cy = 220;
  nodes.forEach((n, idx) => {
    const angle = (idx / Math.max(1, nodes.length)) * 2 * Math.PI;
    const radius = idx % 2 === 0 ? 155 : 95;
    nodePositions.set(n.id, {
      x: cx + radius * Math.cos(angle),
      y: cy + radius * Math.sin(angle),
    });
  });

  const selectedNode = nodes.find((n) => n.id === selectedNodeId) || null;

  return (
    <div className="space-y-5">
      <div className="surface-card p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="text-xs font-semibold uppercase tracking-wider text-[#21d4fd] flex items-center gap-1.5">
            <GitBranch className="w-4 h-4" /> Academic Knowledge Graph
          </div>
          <h2 className="text-xl font-bold mt-1">Interactive Concept &amp; Document Network</h2>
        </div>
        <div className="flex gap-2">
          <input
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search nodes..."
            className="px-3 py-1.5 rounded-lg bg-[#080d19] border border-blue-500/20 text-xs"
          />
          <button
            disabled={loading}
            onClick={() => loadGraph(true)}
            className="px-4 py-1.5 rounded-lg bg-[#4f8cff] text-white text-xs font-semibold cursor-pointer"
          >
            {loading ? "Building Graph..." : "Rebuild Graph"}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-8 surface-card p-4">
          {nodes.length > 0 ? (
            <svg viewBox="0 0 720 440" className="w-full h-[420px] rounded-xl bg-[#080d19]">
              {(graph.edges || []).map((e, idx) => {
                const p1 = nodePositions.get(e.source);
                const p2 = nodePositions.get(e.target);
                if (!p1 || !p2) return null;
                return (
                  <g key={idx}>
                    <line
                      x1={p1.x}
                      y1={p1.y}
                      x2={p2.x}
                      y2={p2.y}
                      stroke="rgba(79, 140, 255, 0.35)"
                      strokeWidth="1.5"
                    />
                  </g>
                );
              })}
              {nodes.map((n) => {
                const pos = nodePositions.get(n.id)!;
                const active = n.id === selectedNodeId;
                const fill =
                  n.type === "Document"
                    ? "#4f8cff"
                    : n.type === "Regulation"
                    ? "#f59e0b"
                    : "#21d4fd";
                return (
                  <g
                    key={n.id}
                    className="cursor-pointer"
                    onClick={() => setSelectedNodeId(n.id)}
                  >
                    <circle
                      cx={pos.x}
                      cy={pos.y}
                      r={active ? 16 : 12}
                      fill={fill}
                      stroke={active ? "#ffffff" : "rgba(255,255,255,0.4)"}
                      strokeWidth={active ? 3 : 1.5}
                    />
                    <text
                      x={pos.x}
                      y={pos.y + 26}
                      textAnchor="middle"
                      fill="#f1f5ff"
                      fontSize="10"
                      fontWeight="600"
                    >
                      {n.label.length > 22 ? n.label.slice(0, 20) + "…" : n.label}
                    </text>
                  </g>
                );
              })}
            </svg>
          ) : (
            <div className="h-[300px] flex items-center justify-center text-xs text-[var(--text-secondary)]">
              Upload documents and click &ldquo;Rebuild Graph&rdquo; to visualize concept relationships.
            </div>
          )}
        </div>

        <div className="lg:col-span-4 surface-card p-5 space-y-3">
          <h3 className="font-bold text-sm uppercase text-[#21d4fd]">Node Inspector</h3>
          {selectedNode ? (
            <div className="space-y-2 text-xs">
              <div className="text-base font-bold">{selectedNode.label}</div>
              <span className="inline-block px-2 py-0.5 rounded bg-blue-500/15 text-[#4f8cff] font-semibold">
                {selectedNode.type}
              </span>
              <p className="text-[var(--text-secondary)] leading-relaxed">{selectedNode.description}</p>
              <div className="pt-2 border-t border-blue-500/15 font-mono-meta text-[#21d4fd]">
                Source: {selectedNode.source_doc} (Page {selectedNode.page})
              </div>
            </div>
          ) : (
            <div className="text-xs text-[var(--text-secondary)]">Select a node to inspect details.</div>
          )}
        </div>
      </div>
    </div>
  );
}

export function LineageView({ workspaceId }: { workspaceId: string }) {
  const [items, setItems] = useState<
    Array<{
      id: string;
      artifact_type: string;
      title: string;
      source_filename: string;
      page_number: number | null;
      passage_excerpt: string;
      created_at: string;
    }>
  >([]);

  useEffect(() => {
    const controller = new AbortController();
    apiFetch<{ lineage: typeof items }>(`/lineage?workspace_id=${encodeURIComponent(workspaceId)}`, {
      signal: controller.signal,
    })
      .then((res) => {
        if (!controller.signal.aborted) setItems(res.lineage);
      })
      .catch(() => {});
    return () => {
      controller.abort();
    };
  }, [workspaceId]);

  return (
    <div className="surface-card p-6 space-y-4">
      <div className="text-xs font-semibold uppercase tracking-wider text-[#21d4fd] flex items-center gap-1.5">
        <History className="w-4 h-4" /> Academic Knowledge Lineage
      </div>
      <h2 className="text-xl font-bold">Trace Every Generated Answer, Summary &amp; Research Insight</h2>
      <div className="space-y-3">
        {items.map((item) => (
          <div key={item.id} className="elevated-card p-4 text-xs space-y-1.5">
            <div className="flex flex-wrap justify-between gap-2">
              <span className="font-bold text-sm">{item.title}</span>
              <span className="px-2 py-0.5 rounded bg-blue-500/15 text-[#4f8cff] uppercase font-bold">
                {item.artifact_type}
              </span>
            </div>
            <div className="text-[#21d4fd] font-mono-meta">
              Origin: {item.source_filename} (Page {item.page_number ?? "N/A"})
            </div>
            <div className="text-[var(--text-secondary)] italic">&ldquo;{item.passage_excerpt}&rdquo;</div>
          </div>
        ))}
        {items.length === 0 && (
          <div className="text-xs text-[var(--text-secondary)] py-6 text-center">
            No lineage records yet. Ask a question or generate a summary to trace its source origins.
          </div>
        )}
      </div>
    </div>
  );
}

export function WorkspacesProductivityView({
  mode,
  workspaces,
  activeWorkspaceId,
  onSelectWorkspace,
  onRefreshWorkspaces,
}: {
  mode: "workspaces" | "productivity";
  workspaces: WorkspaceItem[];
  activeWorkspaceId: string;
  onSelectWorkspace: (id: string) => void;
  onRefreshWorkspaces: () => Promise<void>;
}) {
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [editingWsId, setEditingWsId] = useState<string | null>(null);
  const [editWsName, setEditWsName] = useState("");
  const [tasks, setTasks] = useState<Array<{ id: string; topic: string; subject: string; target_date: string; completed: boolean }>>([]);
  const [topic, setTopic] = useState("");
  const [subject, setSubject] = useState("");
  const [targetDate, setTargetDate] = useState("");

  // Working Focus Timer
  const [secondsLeft, setSecondsLeft] = useState(25 * 60);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    if (!running) return;
    const id = setInterval(() => {
      setSecondsLeft((s) => {
        if (s <= 1) {
          setRunning(false);
          return 0;
        }
        return s - 1;
      });
    }, 1000);
    return () => clearInterval(id);
  }, [running]);

  async function loadTasks() {
    const res = await apiFetch<{ tasks: typeof tasks }>(
      `/tasks?workspace_id=${encodeURIComponent(activeWorkspaceId)}`
    );
    setTasks(res.tasks);
  }

  useEffect(() => {
    if (mode !== "productivity") return;
    const controller = new AbortController();
    apiFetch<{ tasks: typeof tasks }>(
      `/tasks?workspace_id=${encodeURIComponent(activeWorkspaceId)}`,
      { signal: controller.signal }
    )
      .then((res) => {
        if (!controller.signal.aborted) setTasks(res.tasks);
      })
      .catch(() => {});
    return () => {
      controller.abort();
    };
  }, [mode, activeWorkspaceId]);

  if (mode === "workspaces") {
    return (
      <div className="space-y-5">
        <div className="surface-card p-6 space-y-4">
          <div className="text-xs font-semibold uppercase tracking-wider text-[#21d4fd] flex items-center gap-1.5">
            <FolderKanban className="w-4 h-4" /> Memory Workspace
          </div>
          <h2 className="text-xl font-bold">Isolated Academic Contexts</h2>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (!newName.trim()) return;
              const ws = await apiFetch<{ id: string }>("/workspaces", {
                method: "POST",
                body: JSON.stringify({ name: newName, description: newDesc }),
              });
              setNewName("");
              setNewDesc("");
              await onRefreshWorkspaces();
              onSelectWorkspace(ws.id);
            }}
            className="grid grid-cols-1 sm:grid-cols-3 gap-2"
          >
            <input
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Workspace name (e.g., Semester 6)"
              className="px-3 py-2 rounded-lg bg-[#080d19] border border-blue-500/20 text-xs"
            />
            <input
              value={newDesc}
              onChange={(e) => setNewDesc(e.target.value)}
              placeholder="Description (optional)"
              className="px-3 py-2 rounded-lg bg-[#080d19] border border-blue-500/20 text-xs"
            />
            <button type="submit" className="px-4 py-2 rounded-lg bg-[#4f8cff] text-white text-xs font-semibold cursor-pointer">
              Create Workspace
            </button>
          </form>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2">
            {workspaces.map((w) => (
              <div
                key={w.id}
                className={`p-4 rounded-xl border flex justify-between items-start gap-2 ${
                  w.id === activeWorkspaceId ? "bg-blue-600/15 border-[#4f8cff]" : "elevated-card"
                }`}
              >
                <div className="cursor-pointer flex-1" onClick={() => onSelectWorkspace(w.id)}>
                  {editingWsId === w.id ? (
                    <div className="flex gap-2 items-center" onClick={(e) => e.stopPropagation()}>
                      <input
                        value={editWsName}
                        onChange={(e) => setEditWsName(e.target.value)}
                        className="px-2 py-1 rounded bg-[#080d19] border border-blue-500/30 text-xs"
                      />
                      <button
                        onClick={async () => {
                          await apiFetch(`/workspaces/${w.id}`, {
                            method: "PATCH",
                            body: JSON.stringify({ name: editWsName }),
                          });
                          setEditingWsId(null);
                          await onRefreshWorkspaces();
                        }}
                        className="px-2 py-1 rounded bg-[#4f8cff] text-white text-xs cursor-pointer"
                      >
                        Save
                      </button>
                    </div>
                  ) : (
                    <>
                      <div className="font-bold text-sm">{w.name}</div>
                      <div className="text-xs text-[var(--text-secondary)] mt-0.5">{w.description}</div>
                      <div className="text-[11px] font-mono-meta text-[#21d4fd] mt-1">
                        {w.document_count} document(s) {w.is_default ? "• Default" : ""}
                      </div>
                    </>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => {
                      setEditingWsId(w.id);
                      setEditWsName(w.name);
                    }}
                    title="Rename workspace"
                    className="text-[var(--text-secondary)] hover:text-[#21d4fd] cursor-pointer"
                  >
                    <Pencil className="w-3.5 h-3.5" />
                  </button>
                  {!w.is_default && (
                    <button
                      onClick={async () => {
                        if (!confirm(`Delete workspace "${w.name}"?`)) return;
                        await apiFetch(`/workspaces/${w.id}`, { method: "DELETE" });
                        await onRefreshWorkspaces();
                      }}
                      className="text-red-400 hover:text-red-300 cursor-pointer"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  const mins = String(Math.floor(secondsLeft / 60)).padStart(2, "0");
  const secs = String(secondsLeft % 60).padStart(2, "0");

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
      <div className="lg:col-span-7 surface-card p-6 space-y-4">
        <h2 className="text-xl font-bold">Revision Planner</h2>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!topic.trim()) return;
            await apiFetch("/tasks", {
              method: "POST",
              body: JSON.stringify({
                workspace_id: activeWorkspaceId,
                topic,
                subject: subject || "General",
                target_date: targetDate || new Date().toISOString().slice(0, 10),
              }),
            });
            setTopic("");
            setSubject("");
            await loadTasks();
          }}
          className="grid grid-cols-1 sm:grid-cols-4 gap-2"
        >
          <input
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="Revision topic"
            className="sm:col-span-2 px-3 py-2 rounded-lg bg-[#080d19] border border-blue-500/20 text-xs"
          />
          <input
            type="date"
            value={targetDate}
            onChange={(e) => setTargetDate(e.target.value)}
            className="px-3 py-2 rounded-lg bg-[#080d19] border border-blue-500/20 text-xs"
          />
          <button type="submit" className="px-3 py-2 rounded-lg bg-[#4f8cff] text-white text-xs font-semibold cursor-pointer">
            Add Task
          </button>
        </form>

        <div className="space-y-2">
          {tasks.map((t) => (
            <div key={t.id} className="elevated-card p-3 flex items-center justify-between text-xs">
              <label className="flex items-center gap-2.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={t.completed}
                  onChange={async () => {
                    await apiFetch(`/tasks/${t.id}/toggle`, { method: "PATCH" });
                    await loadTasks();
                  }}
                />
                <span className={t.completed ? "line-through text-[var(--text-secondary)]" : "font-medium"}>
                  {t.topic} ({t.target_date})
                </span>
              </label>
              <button
                onClick={async () => {
                  await apiFetch(`/tasks/${t.id}`, { method: "DELETE" });
                  await loadTasks();
                }}
                className="text-red-400 cursor-pointer"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          ))}
          {tasks.length === 0 && (
            <div className="text-xs text-[var(--text-secondary)]">No revision tasks yet.</div>
          )}
        </div>
      </div>

      <div className="lg:col-span-5 surface-card p-6 flex flex-col items-center justify-center text-center space-y-4">
        <Timer className="w-8 h-8 text-[#21d4fd]" />
        <h3 className="font-bold text-lg">Focus Mode Timer</h3>
        <div className="text-5xl font-extrabold font-mono-meta text-[#4f8cff]">
          {mins}:{secs}
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => setRunning((r) => !r)}
            className="px-5 py-2 rounded-lg bg-[#4f8cff] text-white text-xs font-semibold cursor-pointer"
          >
            {running ? "Pause" : "Start Focus"}
          </button>
          <button
            onClick={() => {
              setRunning(false);
              setSecondsLeft(25 * 60);
            }}
            className="px-4 py-2 rounded-lg elevated-card text-xs cursor-pointer"
          >
            Reset 25m
          </button>
        </div>
      </div>
    </div>
  );
}

export function SettingsPrivacyView({
  user,
  onUserUpdated,
  onSignedOut,
}: {
  user: UserAccount;
  onUserUpdated: () => Promise<void>;
  onSignedOut: () => void;
}) {
  const [fullName, setFullName] = useState(user.profile.full_name || "");
  const [institution, setInstitution] = useState(user.profile.institution || "");
  const [course, setCourse] = useState(user.profile.course_program || "");
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  return (
    <div className="space-y-5 max-w-3xl">
      <div className="surface-card p-6 space-y-4">
        <h2 className="text-xl font-bold">Account &amp; Privacy Settings</h2>
        <div className="text-xs text-[var(--text-secondary)]">
          Signed in as <strong>{user.email}</strong> • Role: <strong className="uppercase">{user.role}</strong> •{" "}
          {user.is_verified ? "Verified" : "Unverified"}
        </div>

        <form
          onSubmit={async (e) => {
            e.preventDefault();
            await apiFetch("/auth/me/profile", {
              method: "PATCH",
              body: JSON.stringify({ full_name: fullName, institution, course_program: course }),
            });
            setSavedMsg("Profile preferences saved.");
            await onUserUpdated();
          }}
          className="space-y-3"
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Full Name"
              className="px-3 py-2 rounded-lg bg-[#080d19] border border-blue-500/20 text-xs"
            />
            <input
              value={institution}
              onChange={(e) => setInstitution(e.target.value)}
              placeholder="Institution"
              className="px-3 py-2 rounded-lg bg-[#080d19] border border-blue-500/20 text-xs"
            />
            <input
              value={course}
              onChange={(e) => setCourse(e.target.value)}
              placeholder="Course / Program"
              className="px-3 py-2 rounded-lg bg-[#080d19] border border-blue-500/20 text-xs sm:col-span-2"
            />
          </div>
          <button type="submit" className="px-4 py-2 rounded-lg bg-[#4f8cff] text-white text-xs font-semibold cursor-pointer">
            Save Profile
          </button>
          {savedMsg && <span className="ml-3 text-xs text-emerald-400">{savedMsg}</span>}
        </form>
      </div>

      <div className="surface-card p-6 space-y-3">
        <div className="flex items-center gap-2 font-bold text-base">
          <Shield className="w-5 h-5 text-[#21d4fd]" /> Data Processing &amp; Privacy Controls
        </div>
        <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
          Your uploaded documents and vectors are isolated to your account. When generating AI answers,
          relevant document excerpts are sent to the configured server-side Groq inference provider. Your
          documents are never used to train external models by CampusAssist AI.
        </p>
        <div className="flex flex-wrap gap-3 pt-2">
          <button
            onClick={async () => {
              const data = await apiFetch("/auth/me/export");
              const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
              const url = URL.createObjectURL(blob);
              const a = document.createElement("a");
              a.href = url;
              a.download = "CampusAssist_Personal_Export.json";
              a.click();
              URL.revokeObjectURL(url);
            }}
            className="px-4 py-2 rounded-lg elevated-card text-xs font-semibold cursor-pointer"
          >
            Export My Data (.json)
          </button>

          <button
            onClick={async () => {
              if (!confirm("Permanently delete your account, files, vectors, and notes? This cannot be undone.")) return;
              await apiFetch("/auth/me", { method: "DELETE" });
              clearTokens();
              onSignedOut();
            }}
            className="px-4 py-2 rounded-lg bg-red-500/15 border border-red-500/35 text-red-300 text-xs font-semibold cursor-pointer"
          >
            Delete Account &amp; Purge Data
          </button>
        </div>
      </div>
    </div>
  );
}
