"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  GraduationCap,
  LayoutDashboard,
  MessageSquare,
  Search,
  FolderOpen,
  Sparkles,
  Microscope,
  CalendarClock,
  GitBranch,
  History,
  FolderKanban,
  Target,
  Settings,
  LogOut,
  Sun,
  Moon,
  ShieldAlert,
  Menu,
  X,
} from "lucide-react";
import { apiFetch, clearTokens, getTokens, isAbortError } from "@/lib/api";
import { useAbortOnUnmount } from "@/lib/useAbortOnUnmount";
import type { DocumentItem, ModuleKey, UserAccount, WorkspaceItem } from "@/lib/types";
import OverviewView, { type DashboardData } from "@/components/OverviewView";
import AssistantView from "@/components/AssistantView";
import CampusMindView from "@/components/CampusMindView";
import DocumentsView from "@/components/DocumentsView";
import StudyForgeView from "@/components/StudyForgeView";
import {
  ResearchPilotView,
  AcademicRadarView,
  KnowledgeGraphView,
  LineageView,
  WorkspacesProductivityView,
  SettingsPrivacyView,
} from "@/components/IntelligenceModulesView";

export default function WorkspacePage() {
  const router = useRouter();
  const [user, setUser] = useState<UserAccount | null>(null);
  const [workspaces, setWorkspaces] = useState<WorkspaceItem[]>([]);
  const [activeWorkspaceId, setActiveWorkspaceId] = useState<string>("");
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [activeModule, setActiveModule] = useState<ModuleKey>("overview");
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // Global search
  const [globalQuery, setGlobalQuery] = useState("");
  const [globalResults, setGlobalResults] = useState<{
    documents: Array<{ id: string; filename: string }>;
    conversations: Array<{ id: string; title: string }>;
    notes: Array<{ id: string; title: string }>;
  } | null>(null);

  // Cross-module command routing payloads
  const [cmdPrompt, setCmdPrompt] = useState<string | undefined>(undefined);
  const [cmdQuery, setCmdQuery] = useState<string | undefined>(undefined);
  const [cmdTab, setCmdTab] = useState<string | undefined>(undefined);

  // Admin state
  const [adminData, setAdminData] = useState<{
    metrics: Record<string, number>;
    users: Array<{ id: string; email: string; role: string; is_active: boolean }>;
  } | null>(null);
  const { withSignal } = useAbortOnUnmount();

  const loadWorkspaceData = useCallback(async (wsId: string, signal?: AbortSignal) => {
    const [docsRes, dashRes] = await Promise.all([
      apiFetch<{ documents: DocumentItem[] }>(`/documents?workspace_id=${encodeURIComponent(wsId)}`, { signal }),
      apiFetch<DashboardData>(`/dashboard/overview?workspace_id=${encodeURIComponent(wsId)}`, { signal }),
    ]);
    if (signal?.aborted) return;
    setDocuments(docsRes.documents);
    setDashboard(dashRes);
  }, []);

  const bootstrap = useCallback(async (signal?: AbortSignal) => {
    const { access } = getTokens();
    if (!access) {
      router.replace("/auth?mode=signin");
      return;
    }
    try {
      const [me, wsRes] = await Promise.all([
        apiFetch<UserAccount>("/auth/me", { signal }),
        apiFetch<{ workspaces: WorkspaceItem[] }>("/workspaces", { signal }),
      ]);
      if (signal?.aborted) return;
      setUser(me);
      if (me.profile?.theme) {
        setTheme(me.profile.theme);
        document.documentElement.setAttribute("data-theme", me.profile.theme);
      }
      setWorkspaces(wsRes.workspaces);
      const defaultWs = wsRes.workspaces.find((w) => w.is_default) || wsRes.workspaces[0];
      if (defaultWs) {
        setActiveWorkspaceId(defaultWs.id);
        await loadWorkspaceData(defaultWs.id, signal);
      }
    } catch (err) {
      if (isAbortError(err) || signal?.aborted) return;
      clearTokens();
      router.replace("/auth?mode=signin");
    }
  }, [router, loadWorkspaceData]);

  useEffect(() => {
    const controller = new AbortController();
    const id = setTimeout(() => {
      void bootstrap(controller.signal);
    }, 0);
    return () => {
      clearTimeout(id);
      controller.abort();
    };
  }, [bootstrap]);

  useEffect(() => {
    if (!activeWorkspaceId) return;
    const controller = new AbortController();
    Promise.all([
      apiFetch<{ documents: DocumentItem[] }>(`/documents?workspace_id=${encodeURIComponent(activeWorkspaceId)}`, {
        signal: controller.signal,
      }),
      apiFetch<DashboardData>(`/dashboard/overview?workspace_id=${encodeURIComponent(activeWorkspaceId)}`, {
        signal: controller.signal,
      }),
    ])
      .then(([docsRes, dashRes]) => {
        if (controller.signal.aborted) return;
        setDocuments(docsRes.documents);
        setDashboard(dashRes);
      })
      .catch(() => {});
    return () => {
      controller.abort();
    };
  }, [activeWorkspaceId]);

  useEffect(() => {
    if (activeModule !== "admin" || user?.role !== "admin") return;
    const controller = new AbortController();
    apiFetch<typeof adminData>("/admin/overview", { signal: controller.signal })
      .then((data) => {
        if (!controller.signal.aborted) setAdminData(data);
      })
      .catch(() => {});
    return () => {
      controller.abort();
    };
  }, [activeModule, user]);

  function toggleTheme() {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    document.documentElement.setAttribute("data-theme", next);
    void withSignal((signal) =>
      apiFetch("/auth/me/profile", {
        method: "PATCH",
        body: JSON.stringify({ theme: next }),
        signal,
      })
    ).catch(() => {});
  }

  async function handleGlobalSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!globalQuery.trim()) {
      setGlobalResults(null);
      return;
    }
    try {
      const res = await withSignal((signal) =>
        apiFetch<typeof globalResults>(
          `/search/global?q=${encodeURIComponent(globalQuery.trim())}`,
          { signal }
        )
      );
      setGlobalResults(res);
    } catch (err) {
      if (!isAbortError(err)) setGlobalResults(null);
    }
  }

  if (!user) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#080d19] text-[#f1f5ff] text-sm">
        Initializing CampusAssist University Intelligence OS...
      </div>
    );
  }

  const navItems: Array<{ key: ModuleKey; label: string; icon: typeof LayoutDashboard }> = [
    { key: "overview", label: "Overview", icon: LayoutDashboard },
    { key: "assistant", label: "AI Assistant", icon: MessageSquare },
    { key: "campusmind", label: "CampusMind", icon: Search },
    { key: "documents", label: "Document Library", icon: FolderOpen },
    { key: "studyforge", label: "StudyForge", icon: Sparkles },
    { key: "research", label: "ResearchPilot", icon: Microscope },
    { key: "radar", label: "Academic Radar", icon: CalendarClock },
    { key: "graph", label: "Knowledge Graph", icon: GitBranch },
    { key: "lineage", label: "Knowledge Lineage", icon: History },
    { key: "workspaces", label: "Memory Workspace", icon: FolderKanban },
    { key: "productivity", label: "Productivity Studio", icon: Target },
    { key: "settings", label: "Settings & Privacy", icon: Settings },
  ];

  if (user.role === "admin") {
    navItems.push({ key: "admin", label: "Admin Console", icon: ShieldAlert });
  }

  return (
    <div className="min-h-screen flex bg-[var(--bg-primary)] text-[var(--text-primary)]">
      {/* Sidebar */}
      <aside
        className={`${
          mobileMenuOpen ? "fixed inset-y-0 left-0 z-40 flex" : "hidden lg:flex"
        } w-64 shrink-0 flex-col bg-[var(--bg-secondary)] border-r border-[var(--border-subtle)] p-4`}
      >
        <div className="flex items-center justify-between mb-5">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-[#4f8cff] to-[#21d4fd] flex items-center justify-center text-[#080d19]">
              <GraduationCap className="w-5 h-5" />
            </div>
            <div>
              <div className="font-bold text-sm tracking-tight">CAMPUSASSIST AI</div>
              <div className="text-[10px] text-[#21d4fd] font-semibold uppercase tracking-wider">
                Intelligence OS
              </div>
            </div>
          </div>
          <button onClick={() => setMobileMenuOpen(false)} className="lg:hidden">
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = activeModule === item.key;
            return (
              <button
                key={item.key}
                onClick={() => {
                  setActiveModule(item.key);
                  setMobileMenuOpen(false);
                }}
                className={`w-full px-3 py-2 rounded-lg text-xs font-medium flex items-center gap-2.5 transition cursor-pointer ${
                  active
                    ? "bg-[#4f8cff]/20 text-[#21d4fd] border border-[#4f8cff]/40 font-semibold"
                    : "text-[var(--text-secondary)] hover:bg-blue-500/10 hover:text-[var(--text-primary)]"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="pt-4 mt-4 border-t border-[var(--border-subtle)] space-y-2">
          <div className="text-xs px-2 truncate text-[var(--text-secondary)]">{user.email}</div>
          <button
            onClick={() => {
              clearTokens();
              router.push("/auth?mode=signin");
            }}
            className="w-full px-3 py-2 rounded-lg text-xs text-red-400 hover:bg-red-500/10 flex items-center gap-2 cursor-pointer"
          >
            <LogOut className="w-4 h-4" /> Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Bar */}
        <header className="h-16 border-b border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-4 sm:px-6 flex items-center justify-between gap-4 sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileMenuOpen(true)}
              className="lg:hidden p-1.5 rounded-lg elevated-card"
              aria-label="Open navigation"
            >
              <Menu className="w-5 h-5" />
            </button>

            <select
              aria-label="Active workspace"
              value={activeWorkspaceId}
              onChange={(e) => setActiveWorkspaceId(e.target.value)}
              className="px-3 py-1.5 rounded-lg bg-[var(--bg-primary)] border border-[var(--border-subtle)] text-xs font-semibold max-w-[200px]"
            >
              {workspaces.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name}
                </option>
              ))}
            </select>
          </div>

          <form onSubmit={handleGlobalSearch} className="hidden md:flex flex-1 max-w-md relative">
            <input
              value={globalQuery}
              onChange={(e) => setGlobalQuery(e.target.value)}
              placeholder="Global search (docs, notes, conversations)..."
              className="w-full px-3.5 py-1.5 rounded-lg bg-[var(--bg-primary)] border border-[var(--border-subtle)] text-xs"
            />
            {globalResults && (
              <div className="absolute top-10 left-0 right-0 p-3 rounded-xl bg-[var(--bg-elevated)] border border-[var(--border-subtle)] shadow-xl z-40 text-xs space-y-2">
                <div className="flex justify-between items-center">
                  <span className="font-bold text-[#21d4fd]">Search Results</span>
                  <button type="button" onClick={() => setGlobalResults(null)} className="text-[var(--text-secondary)]">
                    Close
                  </button>
                </div>
                <div>Documents: {globalResults.documents.map((d) => d.filename).join(", ") || "None"}</div>
                <div>Conversations: {globalResults.conversations.map((c) => c.title).join(", ") || "None"}</div>
                <div>Notes: {globalResults.notes.map((n) => n.title).join(", ") || "None"}</div>
              </div>
            )}
          </form>

          <div className="flex items-center gap-2.5">
            <button
              onClick={toggleTheme}
              aria-label="Toggle theme"
              className="p-2 rounded-lg elevated-card cursor-pointer"
            >
              {theme === "dark" ? <Sun className="w-4 h-4 text-amber-300" /> : <Moon className="w-4 h-4 text-blue-600" />}
            </button>
            <button
              onClick={() => setActiveModule("settings")}
              className="px-3 py-1.5 rounded-lg elevated-card text-xs font-semibold hidden sm:block cursor-pointer"
            >
              {user.profile.full_name || user.email.split("@")[0]}
            </button>
          </div>
        </header>

        {/* Active Module Body */}
        <main className="flex-1 p-4 sm:p-6 max-w-7xl w-full mx-auto">
          {activeModule === "overview" && (
            <OverviewView
              userName={user.profile.full_name}
              data={dashboard}
              onNavigate={setActiveModule}
              onCommandPayload={(p) => {
                if (p.prompt) setCmdPrompt(p.prompt);
                if (p.query) setCmdQuery(p.query);
                if (p.tab) setCmdTab(p.tab);
              }}
            />
          )}

          {activeModule === "assistant" && activeWorkspaceId && (
            <AssistantView
              workspaceId={activeWorkspaceId}
              documents={documents}
              initialPrompt={cmdPrompt}
              onClearInitialPrompt={() => setCmdPrompt(undefined)}
            />
          )}

          {activeModule === "campusmind" && activeWorkspaceId && (
            <CampusMindView
              workspaceId={activeWorkspaceId}
              documents={documents}
              initialQuery={cmdQuery}
            />
          )}

          {activeModule === "documents" && activeWorkspaceId && (
            <DocumentsView
              workspaceId={activeWorkspaceId}
              documents={documents}
              onRefresh={(signal) => loadWorkspaceData(activeWorkspaceId, signal)}
            />
          )}

          {activeModule === "studyforge" && activeWorkspaceId && (
            <StudyForgeView
              workspaceId={activeWorkspaceId}
              documents={documents}
              initialTab={cmdTab}
            />
          )}

          {activeModule === "research" && activeWorkspaceId && (
            <ResearchPilotView workspaceId={activeWorkspaceId} documents={documents} />
          )}

          {activeModule === "radar" && activeWorkspaceId && (
            <AcademicRadarView workspaceId={activeWorkspaceId} />
          )}

          {activeModule === "graph" && activeWorkspaceId && (
            <KnowledgeGraphView workspaceId={activeWorkspaceId} />
          )}

          {activeModule === "lineage" && activeWorkspaceId && (
            <LineageView workspaceId={activeWorkspaceId} />
          )}

          {(activeModule === "workspaces" || activeModule === "productivity") && activeWorkspaceId && (
            <WorkspacesProductivityView
              mode={activeModule}
              workspaces={workspaces}
              activeWorkspaceId={activeWorkspaceId}
              onSelectWorkspace={setActiveWorkspaceId}
              onRefreshWorkspaces={async () => {
                const wsRes = await apiFetch<{ workspaces: WorkspaceItem[] }>("/workspaces");
                setWorkspaces(wsRes.workspaces);
              }}
            />
          )}

          {activeModule === "settings" && (
            <SettingsPrivacyView
              user={user}
              onUserUpdated={bootstrap}
              onSignedOut={() => router.replace("/auth?mode=signin")}
            />
          )}

          {activeModule === "admin" && user.role === "admin" && (
            <div className="surface-card p-6 space-y-4">
              <h2 className="text-xl font-bold">Platform Administration Telemetry</h2>
              {adminData ? (
                <>
                  <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs">
                    {Object.entries(adminData.metrics).map(([k, v]) => (
                      <div key={k} className="elevated-card p-3">
                        <div className="text-[var(--text-secondary)] uppercase">{k.replace(/_/g, " ")}</div>
                        <div className="text-lg font-bold mt-1">{v}</div>
                      </div>
                    ))}
                  </div>
                  <div className="space-y-2 text-xs">
                    {adminData.users.map((u) => (
                      <div key={u.id} className="elevated-card p-3 flex justify-between">
                        <span>{u.email}</span>
                        <span className="font-mono-meta uppercase text-[#21d4fd]">{u.role}</span>
                      </div>
                    ))}
                  </div>
                </>
              ) : (
                <div className="text-xs text-[var(--text-secondary)]">Loading operational metrics...</div>
              )}
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
