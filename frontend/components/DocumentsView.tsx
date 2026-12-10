"use client";

import { useEffect, useRef, useState } from "react";
import { Upload, FileText, Trash2, RefreshCw, ExternalLink, AlertCircle, Pencil, Loader2 } from "lucide-react";
import { apiFetch, getApiOrigin, isAbortError } from "@/lib/api";
import { useAbortOnUnmount } from "@/lib/useAbortOnUnmount";
import type { DocumentItem } from "@/lib/types";

export default function DocumentsView({
  workspaceId,
  documents,
  onRefresh,
}: {
  workspaceId: string;
  documents: DocumentItem[];
  onRefresh: (signal?: AbortSignal) => Promise<void>;
}) {
  const [uploading, setUploading] = useState(false);
  const [search, setSearch] = useState("");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [editingDocId, setEditingDocId] = useState<string | null>(null);
  const [editFilename, setEditFilename] = useState("");
  const [editCollection, setEditCollection] = useState("");
  const { withSignal } = useAbortOnUnmount();

  const hasPendingDocs = documents.some(
    (d) => d.status !== "completed" && d.status !== "failed"
  );
  const onRefreshRef = useRef(onRefresh);
  useEffect(() => {
    onRefreshRef.current = onRefresh;
  }, [onRefresh]);

  useEffect(() => {
    if (!hasPendingDocs) return;
    const controller = new AbortController();
    const timer = setInterval(() => {
      void onRefreshRef.current(controller.signal).catch(() => {});
    }, 2500);
    return () => {
      clearInterval(timer);
      controller.abort();
    };
  }, [hasPendingDocs]);

  async function handleFileUpload(files: FileList | null) {
    if (!files || files.length === 0) return;
    setErrorMsg(null);
    setStatusMsg(null);
    setUploading(true);

    try {
      await withSignal(async (signal) => {
        for (const file of Array.from(files)) {
          if (signal.aborted) return;
          const fd = new FormData();
          fd.append("workspace_id", workspaceId);
          fd.append("sync", "false");
          fd.append("file", file);
          await apiFetch("/documents/upload", { method: "POST", body: fd, signal });
        }
        if (signal.aborted) return;
        setStatusMsg(
          `Queued ${files.length} PDF document(s) for background indexing. Status updates automatically.`
        );
        await onRefresh(signal);
      });
    } catch (err: unknown) {
      if (!isAbortError(err)) {
        setErrorMsg(err instanceof Error ? err.message : "Upload failed.");
      }
    } finally {
      setUploading(false);
    }
  }

  async function handleDelete(doc: DocumentItem) {
    if (!confirm(`Delete "${doc.filename}" and purge its vectors permanently?`)) return;
    try {
      await withSignal(async (signal) => {
        await apiFetch(`/documents/${doc.id}`, { method: "DELETE", signal });
        await onRefresh(signal);
      });
    } catch (err) {
      if (!isAbortError(err)) setErrorMsg(err instanceof Error ? err.message : "Delete failed.");
    }
  }

  async function handleRetry(docId: string) {
    setErrorMsg(null);
    try {
      await withSignal(async (signal) => {
        await apiFetch(`/documents/${docId}/retry?sync=false`, { method: "POST", signal });
        if (signal.aborted) return;
        setStatusMsg("Re-queued document for background indexing.");
        await onRefresh(signal);
      });
    } catch (err) {
      if (!isAbortError(err)) setErrorMsg(err instanceof Error ? err.message : "Retry failed.");
    }
  }

  async function handleOpenSigned(docId: string) {
    try {
      await withSignal(async (signal) => {
        const res = await apiFetch<{ download_path: string }>(`/documents/${docId}/signed-url`, {
          method: "POST",
          signal,
        });
        if (!signal.aborted) {
          window.open(`${getApiOrigin()}${res.download_path}`, "_blank", "noopener,noreferrer");
        }
      });
    } catch (err) {
      if (!isAbortError(err)) setErrorMsg(err instanceof Error ? err.message : "Failed to open document.");
    }
  }

  const filtered = documents.filter((d) =>
    d.filename.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-5">
      <div className="surface-card p-6">
        <h2 className="text-xl font-bold">Campus Document Library</h2>
        <p className="text-xs text-[var(--text-secondary)] mt-1">
          Private, SHA-256 deduplicated PDF ingestion with isolated ChromaDB vector indexing.
        </p>

        <label
          aria-disabled={uploading}
          className={`mt-4 border-2 border-dashed border-blue-400/30 rounded-2xl p-8 flex flex-col items-center justify-center transition bg-[#080d19]/50 ${
            uploading
              ? "opacity-60 cursor-not-allowed pointer-events-none"
              : "hover:border-[#21d4fd] cursor-pointer"
          }`}
        >
          {uploading ? (
            <Loader2 className="w-8 h-8 text-[#21d4fd] mb-2 animate-spin" />
          ) : (
            <Upload className="w-8 h-8 text-[#21d4fd] mb-2" />
          )}
          <span className="text-sm font-semibold">
            {uploading
              ? "Uploading PDFs and queuing background indexing..."
              : "Click or drag PDFs here to upload"}
          </span>
          <span className="text-xs text-[var(--text-secondary)] mt-1">
            Supports academic regulations, syllabi, handbooks &amp; research papers (max 25 MB)
          </span>
          <input
            type="file"
            accept=".pdf,application/pdf"
            multiple
            disabled={uploading}
            onChange={(e) => {
              void handleFileUpload(e.target.files);
              e.target.value = "";
            }}
            className="hidden"
          />
        </label>

        {statusMsg && (
          <div className="mt-3 p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs">
            {statusMsg}
          </div>
        )}
        {errorMsg && (
          <div className="mt-3 p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-300 text-xs flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" /> {errorMsg}
          </div>
        )}
      </div>

      <div className="surface-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h3 className="font-bold text-base">Indexed Documents ({filtered.length})</h3>
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter documents..."
            className="px-3 py-1.5 rounded-lg bg-[#080d19] border border-blue-500/20 text-xs"
          />
        </div>

        <div className="space-y-3">
          {filtered.map((d) => (
            <div
              key={d.id}
              className="elevated-card p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
            >
              <div className="flex items-start gap-3 min-w-0 flex-1">
                <FileText className="w-5 h-5 text-[#4f8cff] shrink-0 mt-0.5" />
                <div className="min-w-0 flex-1">
                  {editingDocId === d.id ? (
                    <div className="flex flex-wrap gap-2 items-center">
                      <input
                        value={editFilename}
                        onChange={(e) => setEditFilename(e.target.value)}
                        className="px-2.5 py-1 rounded bg-[#080d19] border border-blue-500/30 text-xs"
                      />
                      <input
                        value={editCollection}
                        onChange={(e) => setEditCollection(e.target.value)}
                        placeholder="Collection"
                        className="px-2.5 py-1 rounded bg-[#080d19] border border-blue-500/30 text-xs"
                      />
                      <button
                        onClick={async () => {
                          await apiFetch(`/documents/${d.id}`, {
                            method: "PATCH",
                            body: JSON.stringify({ filename: editFilename, collection_name: editCollection }),
                          });
                          setEditingDocId(null);
                          await onRefresh();
                        }}
                        className="px-2.5 py-1 rounded bg-[#4f8cff] text-white text-xs font-semibold cursor-pointer"
                      >
                        Save
                      </button>
                      <button
                        onClick={() => setEditingDocId(null)}
                        className="px-2 py-1 rounded elevated-card text-xs cursor-pointer"
                      >
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <>
                      <div className="font-semibold text-sm truncate">{d.filename}</div>
                      <div className="text-xs text-[var(--text-secondary)] font-mono-meta mt-0.5">
                        {d.page_count} pages • {d.chunk_count} chunks • {(d.file_size / 1024).toFixed(1)} KB •{" "}
                        {d.collection_name}
                      </div>
                    </>
                  )}
                  {d.error_message && (
                    <div className="text-xs text-red-400 mt-1">{d.error_message}</div>
                  )}
                </div>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <span
                  className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase ${
                    d.status === "completed"
                      ? "bg-emerald-500/15 text-emerald-400"
                      : d.status === "failed"
                      ? "bg-red-500/15 text-red-400"
                      : "bg-blue-500/15 text-[#21d4fd]"
                  }`}
                >
                  {d.status !== "completed" && d.status !== "failed" && (
                    <Loader2 className="w-3 h-3 animate-spin" />
                  )}
                  {d.status}
                </span>

                <button
                  onClick={() => {
                    setEditingDocId(d.id);
                    setEditFilename(d.filename);
                    setEditCollection(d.collection_name);
                  }}
                  title="Rename or reclassify document"
                  className="p-2 rounded-lg bg-[#080d19] border border-blue-500/20 hover:border-[#21d4fd] text-xs cursor-pointer"
                >
                  <Pencil className="w-3.5 h-3.5" />
                </button>

                <button
                  onClick={() => handleOpenSigned(d.id)}
                  title="Open private PDF via short-lived signed URL"
                  className="p-2 rounded-lg bg-[#080d19] border border-blue-500/20 hover:border-[#21d4fd] text-xs cursor-pointer"
                >
                  <ExternalLink className="w-3.5 h-3.5" />
                </button>

                {d.status === "failed" && (
                  <button
                    onClick={() => handleRetry(d.id)}
                    title="Retry indexing"
                    className="p-2 rounded-lg bg-[#080d19] border border-blue-500/20 hover:border-[#21d4fd] text-xs cursor-pointer"
                  >
                    <RefreshCw className="w-3.5 h-3.5" />
                  </button>
                )}

                <button
                  onClick={() => handleDelete(d)}
                  title="Delete document and vectors"
                  className="p-2 rounded-lg bg-[#080d19] border border-red-500/25 hover:border-red-400 text-red-400 text-xs cursor-pointer"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          ))}

          {filtered.length === 0 && (
            <div className="text-center py-8 text-xs text-[var(--text-secondary)]">
              No documents indexed yet in this workspace.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
