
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
import {
  fetchOverview,
  fetchPerformanceAnalytics,
  fetchQueriesAnalytics,
} from "../services/api";

export const OverviewPage: React.FC = () => {
  const {
    data: overview,
    isLoading,
    isError,
    error,
  } = useQuery({
    queryKey: ["analytics-overview"],
    queryFn: fetchOverview,
    retry: 1,
  });

  const { data: queriesData } = useQuery({
    queryKey: ["analytics-queries"],
    queryFn: fetchQueriesAnalytics,
    retry: 1,
  });

  const { data: perfData } = useQuery({
    queryKey: ["analytics-performance"],
    queryFn: fetchPerformanceAnalytics,
    retry: 1,
  });

  if (isLoading) {
    return (
      <div className="flex min-h-64 items-center justify-center text-sm text-slate-500">
        Loading real backend metrics...
      </div>
    );
  }

  if (isError) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-5 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/30 dark:text-red-300">
        <h2 className="font-semibold">Unable to load dashboard metrics</h2>
        <p className="mt-1">
          Check your backend connection and API configuration.
        </p>
        <p className="mt-2 break-words text-xs">
          {error instanceof Error ? error.message : "Unknown API error"}
        </p>
      </div>
    );
  }

  const avgResponseMs = Number(overview?.avg_response_ms ?? 0);
  const retrievalSuccessRate = Number(
    overview?.retrieval_success_rate ?? 0
  );

  const metrics = [
    {
      label: "Total Documents",
      value: Number(overview?.total_documents ?? 0).toLocaleString(),
      icon: FileText,
      accent: "text-blue-500 bg-blue-500/10",
    },
    {
      label: "Indexed Chunks",
      value: Number(overview?.total_indexed_chunks ?? 0).toLocaleString(),
      icon: Layers,
      accent: "text-violet-500 bg-violet-500/10",
    },
    {
      label: "Total Queries",
      value: Number(overview?.total_queries ?? 0).toLocaleString(),
      icon: Activity,
      accent: "text-cyan-500 bg-cyan-500/10",
    },
    {
      label: "Avg Response Time",
      value: `${avgResponseMs.toFixed(0)} ms`,
      icon: Clock,
      accent: "text-amber-500 bg-amber-500/10",
    },
    {
      label: "Retrieval Success",
      value: `${retrievalSuccessRate}%`,
      icon: CheckCircle2,
      accent: "text-emerald-500 bg-emerald-500/10",
    },
    {
      label: "Active LLM Model",
      value: overview?.active_model ?? "Not available",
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

  const dailyActivity = queriesData?.daily_activity ?? [];
  const latencySeries = perfData?.latency_series ?? [];
  const chunksByType = overview?.chunks_by_type ?? [];
  const recentQueries = overview?.recent_queries ?? [];
  const agentTimings = perfData?.agent_timings ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          Enterprise AI Overview
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Live telemetry from ChromaDB, SQLite/PostgreSQL, LangGraph agents,
          and the configured LLM provider.
        </p>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {metrics.map((metric) => {
          const Icon = metric.icon;

          return (
            <div
              key={metric.label}
              className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm dark:border-slate-800/80 dark:bg-[#0E1422]"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
                  {metric.label}
                </span>

                <div className={`rounded-lg p-2 ${metric.accent}`}>
                  <Icon className="h-4 w-4" />
                </div>
              </div>

              <p className="mt-3 truncate text-xl font-bold tracking-tight">
                {metric.value}
              </p>
            </div>
          );
        })}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200/80 bg-white p-5 dark:border-slate-800/80 dark:bg-[#0E1422]">
          <h2 className="mb-4 text-sm font-semibold">
            Query Activity (Daily)
          </h2>

          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={dailyActivity}>
                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="#1e293b"
                  opacity={0.25}
                />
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

        <div className="rounded-2xl border border-slate-200/80 bg-white p-5 dark:border-slate-800/80 dark:bg-[#0E1422]">
          <h2 className="mb-4 text-sm font-semibold">
            Response Latency Breakdown (ms)
          </h2>

          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={latencySeries}>
                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="#1e293b"
                  opacity={0.25}
                />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar
                  dataKey="retrieval_ms"
                  name="Retrieval ms"
                  fill="#3b82f6"
                  radius={[4, 4, 0, 0]}
                />
                <Bar
                  dataKey="llm_ms"
                  name="LLM ms"
                  fill="#8b5cf6"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Bottom Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Indexed Chunks */}
        <div className="rounded-2xl border border-slate-200/80 bg-white p-5 dark:border-slate-800/80 dark:bg-[#0E1422]">
          <h2 className="mb-3 text-sm font-semibold">
            Indexed Chunks by Format
          </h2>

          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chunksByType}>
                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="#1e293b"
                  opacity={0.25}
                />
                <XAxis dataKey="type" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar
                  dataKey="chunks"
                  fill="#6366f1"
                  radius={[6, 6, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Recent Queries */}
        <div className="rounded-2xl border border-slate-200/80 bg-white p-5 dark:border-slate-800/80 dark:bg-[#0E1422]">
          <h2 className="mb-3 text-sm font-semibold">Recent Queries</h2>

          <div className="space-y-2.5">
            {recentQueries.length > 0 ? (
              recentQueries.slice(0, 5).map((query) => (
                <div
                  key={query.execution_id}
                  className="rounded-xl bg-slate-50 p-2.5 text-xs dark:bg-slate-900/60"
                >
                  <p className="truncate font-medium">
                    {query.question ?? "Untitled query"}
                  </p>

                  <div className="mt-1 flex justify-between text-slate-500">
                    <span>{query.intent ?? "Unknown intent"}</span>
                    <span className="font-mono">
                      {Number(query.total_duration_ms ?? 0).toFixed(0)} ms
                    </span>
                  </div>
                </div>
              ))
            ) : (
              <p className="text-xs text-slate-500">
                Ask a question in AI Chat Assistant to populate real query
                telemetry.
              </p>
            )}
          </div>
        </div>

        {/* Agent Execution Summary */}
        <div className="rounded-2xl border border-slate-200/80 bg-white p-5 dark:border-slate-800/80 dark:bg-[#0E1422]">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold">
              Agent Execution Summary
            </h2>
            <Bot className="h-4 w-4 text-violet-500" />
          </div>

          <div className="space-y-2">
            {agentTimings.slice(0, 6).map((agent) => (
              <div
                key={agent.agent_name}
                className="flex items-center justify-between border-b border-slate-100 py-1 text-xs last:border-0 dark:border-slate-800/60"
              >
                <span className="truncate pr-2">
                  {agent.agent_name}
                </span>

                <span className="whitespace-nowrap font-mono text-slate-500">
                  {Number(agent.avg_ms ?? 0).toFixed(1)} ms (
                  {Number(agent.executions ?? 0)})
                </span>
              </div>
            ))}

            {agentTimings.length === 0 && (
              <p className="text-xs text-slate-500">
                No agent runs recorded yet.
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
