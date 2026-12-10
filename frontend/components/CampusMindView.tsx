"use client";

import { useState, useEffect, useCallback } from "react";
import { Search, FileText, Sparkles } from "lucide-react";
import { apiFetch, isAbortError } from "@/lib/api";
import { useAbortOnUnmount } from "@/lib/useAbortOnUnmount";
import type { DocumentItem } from "@/lib/types";

export default function CampusMindView({
  workspaceId,
  documents,
  initialQuery,
}: {
  workspaceId: string;
  documents: DocumentItem[];
  initialQuery?: string;
}) {
  const [query, setQuery] = useState(initialQuery || "");
  const [docFilter, setDocFilter] = useState("");
  const [topK, setTopK] = useState(5);
  const [results, setResults] = useState<
    Array<{
      document_id: string;
      filename: string;
      page_number: number | null;
      content: string;
      vector_similarity: number;
      rerank_score: number;
    }>
  >([]);
  const [loading, setLoading] = useState(false);
  const { withSignal, abortAll } = useAbortOnUnmount();

  const runSearch = useCallback(
    async (qText?: string, externalSignal?: AbortSignal) => {
      const q = (qText ?? query).trim();
      if (!q) return;
      if (!externalSignal) abortAll();
      setLoading(true);
      try {
        const execute = async (signal: AbortSignal) => {
          const params = new URLSearchParams({
            q,
            workspace_id: workspaceId,
            top_k: String(topK),
          });
          if (docFilter) params.set("document_id", docFilter);
          const res = await apiFetch<{ results: typeof results }>(
            `/search/semantic?${params.toString()}`,
            { signal }
          );
          if (!signal.aborted) setResults(res.results);
        };
        if (externalSignal) {
          await execute(externalSignal);
        } else {
          await withSignal(execute);
        }
      } catch (err) {
        if (!isAbortError(err)) throw err;
      } finally {
        if (!externalSignal?.aborted) setLoading(false);
      }
    },
    [abortAll, docFilter, query, topK, withSignal, workspaceId]
  );

  useEffect(() => {
    if (!initialQuery) return;
    const controller = new AbortController();
    const id = setTimeout(() => {
      if (controller.signal.aborted) return;
      setQuery(initialQuery);
      void runSearch(initialQuery, controller.signal);
    }, 0);
    return () => {
      clearTimeout(id);
      controller.abort();
    };
  }, [initialQuery, runSearch]);

  return (
    <div className="space-y-5">
      <div className="surface-card p-6">
        <div className="flex items-center gap-2 text-[#21d4fd] text-xs font-semibold uppercase tracking-wider">
          <Sparkles className="w-4 h-4" /> CampusMind Semantic Knowledge Universe
        </div>
        <h2 className="text-xl font-bold mt-1">Natural-Language Vector Discovery</h2>
        <p className="text-xs text-[var(--text-secondary)] mt-1">
          Search across your workspace documents using sentence-transformer embeddings and cross-encoder reranking.
        </p>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            runSearch();
          }}
          className="mt-4 grid grid-cols-1 md:grid-cols-12 gap-3"
        >
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="e.g., What are the passing criteria or attendance condonation rules?"
            className="md:col-span-6 px-4 py-2.5 rounded-xl bg-[#080d19] border border-blue-500/25 text-sm"
          />
          <select
            value={docFilter}
            onChange={(e) => setDocFilter(e.target.value)}
            className="md:col-span-3 px-3 py-2.5 rounded-xl bg-[#080d19] border border-blue-500/25 text-sm"
          >
            <option value="">All workspace PDFs</option>
            {documents.map((d) => (
              <option key={d.id} value={d.id}>
                {d.filename}
              </option>
            ))}
          </select>
          <select
            value={topK}
            onChange={(e) => setTopK(Number(e.target.value))}
            className="md:col-span-1 px-2 py-2.5 rounded-xl bg-[#080d19] border border-blue-500/25 text-sm"
          >
            {[3, 5, 8, 12].map((n) => (
              <option key={n} value={n}>
                Top {n}
              </option>
            ))}
          </select>
          <button
            type="submit"
            disabled={loading}
            className="md:col-span-2 py-2.5 rounded-xl bg-[#4f8cff] hover:bg-[#3b7aed] text-white text-sm font-semibold flex items-center justify-center gap-1.5 cursor-pointer"
          >
            <Search className="w-4 h-4" /> {loading ? "Searching..." : "Search"}
          </button>
        </form>
      </div>

      <div className="space-y-3">
        {results.map((r, idx) => (
          <div key={idx} className="surface-card p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <div className="flex items-center gap-2 text-sm font-bold text-[#21d4fd]">
                <FileText className="w-4 h-4" />
                {r.filename} — Page {r.page_number ?? "N/A"}
              </div>
              <div className="text-xs font-mono-meta text-emerald-400">
                Vector Sim: {(r.vector_similarity * 100).toFixed(1)}% • Rerank Score: {r.rerank_score}
              </div>
            </div>
            <p className="text-sm text-[var(--text-secondary)] leading-relaxed">{r.content}</p>
          </div>
        ))}
        {!loading && results.length === 0 && (
          <div className="surface-card p-8 text-center text-sm text-[var(--text-secondary)]">
            {documents.length === 0
              ? "Upload your first academic document in Document Library to activate CampusMind."
              : "Enter a natural language query above to discover matching passages across your PDFs."}
          </div>
        )}
      </div>
    </div>
  );
}
