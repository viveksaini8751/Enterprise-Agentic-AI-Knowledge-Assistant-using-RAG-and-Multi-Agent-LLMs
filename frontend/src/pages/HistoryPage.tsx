import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ExternalLink, Search } from "lucide-react";
import { fetchQueriesAnalytics } from "../services/api";

export const HistoryPage: React.FC = () => {
  const [filter, setFilter] = useState("");
  const navigate = useNavigate();

  const { data, isLoading } = useQuery({
    queryKey: ["analytics-queries"],
    queryFn: fetchQueriesAnalytics,
  });

  const rows = (data?.recent_executions ?? []).filter((ex: { question: string; intent: string }) =>
    !filter.trim()
      ? true
      : ex.question.toLowerCase().includes(filter.toLowerCase()) ||
        ex.intent.toLowerCase().includes(filter.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Query History</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
          Audit past user queries, intent classification, latency, and jump to agent execution traces.
        </p>
      </div>

      <div className="relative max-w-md">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
        <input
          type="text"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          placeholder="Filter history..."
          className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0E1422] pl-9 pr-4 py-2 text-sm"
        />
      </div>

      <div className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200/80 dark:border-slate-800/80 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Question</th>
              <th className="px-4 py-3">Intent</th>
              <th className="px-4 py-3">Strategy</th>
              <th className="px-4 py-3">Retrieval</th>
              <th className="px-4 py-3">Total</th>
              <th className="px-4 py-3">Trace</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
            {isLoading && (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                  Loading query history...
                </td>
              </tr>
            )}
            {rows.map((row: {
              execution_id: string;
              question: string;
              intent: string;
              strategy: string;
              retrieval_ms: number;
              total_duration_ms: number;
            }) => (
              <tr key={row.execution_id} className="hover:bg-slate-50/70 dark:hover:bg-slate-900/40">
                <td className="px-4 py-3 max-w-md truncate font-medium">{row.question}</td>
                <td className="px-4 py-3 text-xs">{row.intent}</td>
                <td className="px-4 py-3 text-xs font-mono">{row.strategy}</td>
                <td className="px-4 py-3 text-xs font-mono">{row.retrieval_ms.toFixed(0)} ms</td>
                <td className="px-4 py-3 text-xs font-mono">{row.total_duration_ms.toFixed(0)} ms</td>
                <td className="px-4 py-3">
                  <button
                    onClick={() => navigate(`/agents?execution_id=${row.execution_id}`)}
                    className="inline-flex items-center gap-1 text-xs text-blue-500 hover:underline"
                  >
                    Inspect <ExternalLink className="h-3 w-3" />
                  </button>
                </td>
              </tr>
            ))}
            {!isLoading && rows.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                  No matching query executions found.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
