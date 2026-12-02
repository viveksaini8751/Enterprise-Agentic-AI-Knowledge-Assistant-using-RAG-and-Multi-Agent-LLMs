import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { Search, SlidersHorizontal } from "lucide-react";
import { searchKnowledgeBase } from "../services/api";
import type { SourceCitation } from "../types/api";

export const KnowledgeBasePage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialQuery = searchParams.get("q") || "";
  const [query, setQuery] = useState(initialQuery);
  const [mode, setMode] = useState("hybrid");
  const [topK, setTopK] = useState(5);
  const [useReranker, setUseReranker] = useState(true);

  const mutation = useMutation({
    mutationFn: searchKnowledgeBase,
  });

  useEffect(() => {
    if (initialQuery) {
      setQuery(initialQuery);
      mutation.mutate({ query: initialQuery, mode, top_k: topK, use_reranker: useReranker });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialQuery]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    mutation.mutate({ query: query.trim(), mode, top_k: topK, use_reranker: useReranker });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Knowledge Base Explorer</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
          Inspect Hybrid (ChromaDB Semantic + BM25 Keyword) retrieval and deterministic reranking scores.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] p-4 space-y-3"
      >
        <div className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search semantic concepts, product names, or exact order IDs..."
              className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 pl-9 pr-4 py-2.5 text-sm focus:border-blue-500 focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={mutation.isPending}
            className="rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-5 py-2.5 text-sm font-medium text-white hover:opacity-95"
          >
            {mutation.isPending ? "Searching..." : "Search"}
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-4 text-xs text-slate-500">
          <div className="flex items-center gap-1.5">
            <SlidersHorizontal className="h-3.5 w-3.5" />
            <span>Mode:</span>
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value)}
              className="rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-2 py-1"
            >
              <option value="hybrid">Hybrid</option>
              <option value="semantic">Semantic</option>
              <option value="keyword">BM25 Keyword</option>
            </select>
          </div>
          <label className="flex items-center gap-1.5">
            <span>Top-K:</span>
            <input
              type="number"
              min={1}
              max={20}
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value))}
              className="w-16 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-2 py-1"
            />
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={useReranker}
              onChange={(e) => setUseReranker(e.target.checked)}
            />
            <span>Enable Reranker</span>
          </label>
        </div>
      </form>

      {mutation.data && (
        <div className="space-y-3">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>
              Found {mutation.data.results.length} results from {mutation.data.candidate_count} candidates
            </span>
            <span className="font-mono">
              Retrieval: {mutation.data.retrieval_ms} ms · Rerank: {mutation.data.rerank_ms} ms
            </span>
          </div>

          {mutation.data.results.map((item: SourceCitation) => (
            <div
              key={item.chunk_id || item.rank}
              className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                <div className="flex items-center gap-2 text-xs">
                  <span className="rounded-md bg-blue-500/15 text-blue-500 px-2 py-0.5 font-semibold">
                    #{item.rank}
                  </span>
                  <span className="font-semibold">{item.source_name}</span>
                  <span className="rounded-md bg-slate-100 dark:bg-slate-800 px-2 py-0.5 text-slate-500">
                    {item.label}
                  </span>
                  <span className="rounded-md bg-violet-500/10 text-violet-500 px-2 py-0.5">
                    {item.match_type}
                  </span>
                </div>
                <div className="flex items-center gap-3 text-xs font-mono text-slate-500">
                  <span>Rerank: {(item.relevance_score * 100).toFixed(0)}%</span>
                  <span>Sem: {(item.semantic_score * 100).toFixed(0)}%</span>
                  <span>BM25: {(item.bm25_score * 100).toFixed(0)}%</span>
                </div>
              </div>
              <p className="text-sm text-slate-700 dark:text-slate-300 leading-relaxed">
                {item.excerpt}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
