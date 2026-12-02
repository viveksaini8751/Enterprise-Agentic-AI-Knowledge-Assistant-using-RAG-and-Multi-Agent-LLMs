import React from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  Bot,
  CheckCircle2,
  Clock,
  Cpu,
  Database,
  FileText,
  Layers,
  Zap,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { fetchOverview, fetchPerformanceAnalytics, fetchQueriesAnalytics } from "../services/api";

export const OverviewPage: React.FC = () => {
  const { data: overview, isLoading } = useQuery({
    queryKey: ["analytics-overview"],
    queryFn: fetchOverview,
  });
  const { data: queriesData } = useQuery({
    queryKey: ["analytics-queries"],
    queryFn: fetchQueriesAnalytics,
  });
  const { data: perfData } = useQuery({
    queryKey: ["analytics-performance"],
    queryFn: fetchPerformanceAnalytics,
  });

  if (isLoading) {
    return <div className="text-sm text-slate-500">Loading real backend metrics...</div>;
  }

  const metrics = [
    {
      label: "Total Documents",
      value: overview?.total_documents?.toLocaleString() ?? "0",
      icon: FileText,
      accent: "text-blue-500 bg-blue-500/10",
    },
    {
      label: "Indexed Chunks",
      value: overview?.total_indexed_chunks?.toLocaleString() ?? "0",
      icon: Layers,
      accent: "text-violet-500 bg-violet-500/10",
    },
    {
      label: "Total Queries",
      value: overview?.total_queries?.toLocaleString() ?? "0",
      icon: Activity,
      accent: "text-cyan-500 bg-cyan-500/10",
    },
    {
      label: "Avg Response Time",
      value: overview ? `${overview.avg_response_ms.toFixed(0)} ms` : "0 ms",
      icon: Clock,
      accent: "text-amber-500 bg-amber-500/10",
    },
    {
      label: "Retrieval Success",
      value: overview ? `${overview.retrieval_success_rate}%` : "0%",
      icon: CheckCircle2,
      accent: "text-emerald-500 bg-emerald-500/10",
    },
    {
      label: "Active LLM Model",
      value: overview?.active_model ?? "llama3.2:3b",
      icon: Cpu,
      accent: "text-indigo-500 bg-indigo-500/10",
    },
    {
      label: "Database Status",
      value: `${overview?.database_status ?? "unknown"} (${overview?.database_backend ?? "sqlite"})`,
      icon: Database,
      accent: "text-emerald-500 bg-emerald-500/10",
    },
    {
      label: "Last Indexing",
      value: overview?.last_indexing_time
        ? new Date(overview.last_indexing_time).toLocaleDateString()
        : "Not indexed",
      icon: Zap,
      accent: "text-blue-500 bg-blue-500/10",
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Enterprise AI Overview</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
          Live telemetry from ChromaDB, SQLite/PostgreSQL, LangGraph agents, and Ollama.
        </p>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {metrics.map((m) => {
          const Icon = m.icon;
          return (
            <div
              key={m.label}
              className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] p-4 shadow-sm"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
                  {m.label}
                </span>
                <div className={`rounded-lg p-2 ${m.accent}`}>
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <p className="mt-3 text-xl font-bold tracking-tight truncate">{m.value}</p>
            </div>
          );
        })}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] p-5">
          <h2 className="text-sm font-semibold mb-4">Query Activity (Daily)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={queriesData?.daily_activity ?? []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" opacity={0.25} />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
                <Tooltip />
                <Area
                  type="monotone"
                  dataKey="queries"
                  stroke="#3b82f6"
                  fill="#3b82f6"
                  fillOpacity={0.2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] p-5">
          <h2 className="text-sm font-semibold mb-4">Response Latency Breakdown (ms)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={perfData?.latency_series ?? []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" opacity={0.25} />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="retrieval_ms" name="Retrieval ms" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                <Bar dataKey="llm_ms" name="LLM ms" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Bottom Grid: Recent Queries, Recent Docs, Agent Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] p-5">
          <h2 className="text-sm font-semibold mb-3">Indexed Chunks by Format</h2>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={overview?.chunks_by_type ?? []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" opacity={0.25} />
                <XAxis dataKey="type" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="chunks" fill="#6366f1" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] p-5">
          <h2 className="text-sm font-semibold mb-3">Recent Queries</h2>
          <div className="space-y-2.5">
            {overview?.recent_queries?.length ? (
              overview.recent_queries.slice(0, 5).map((q) => (
                <div
                  key={q.execution_id}
                  className="rounded-xl bg-slate-50 dark:bg-slate-900/60 p-2.5 text-xs"
                >
                  <p className="font-medium truncate">{q.question}</p>
                  <div className="flex justify-between text-slate-500 mt-1">
                    <span>{q.intent}</span>
                    <span className="font-mono">{q.total_duration_ms.toFixed(0)} ms</span>
                  </div>
                </div>
              ))
            ) : (
              <p className="text-xs text-slate-500">Ask a question in AI Chat Assistant to populate real query telemetry.</p>
            )}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold">Agent Execution Summary</h2>
            <Bot className="h-4 w-4 text-violet-500" />
          </div>
          <div className="space-y-2">
            {(perfData?.agent_timings ?? []).slice(0, 6).map((a: { agent_name: string; avg_ms: number; executions: number }) => (
              <div key={a.agent_name} className="flex items-center justify-between text-xs py-1 border-b border-slate-100 dark:border-slate-800/60 last:border-0">
                <span className="truncate pr-2">{a.agent_name}</span>
                <span className="font-mono text-slate-500">
                  {a.avg_ms.toFixed(1)} ms ({a.executions})
                </span>
              </div>
            ))}
            {!(perfData?.agent_timings?.length) && (
              <p className="text-xs text-slate-500">No agent runs recorded yet.</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
