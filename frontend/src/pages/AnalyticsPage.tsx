import React from "react";
import { useQuery } from "@tanstack/react-query";
import {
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

export const AnalyticsPage: React.FC = () => {
  const { data: overview } = useQuery({ queryKey: ["analytics-overview"], queryFn: fetchOverview });
  const { data: queries } = useQuery({ queryKey: ["analytics-queries"], queryFn: fetchQueriesAnalytics });
  const { data: perf } = useQuery({ queryKey: ["analytics-performance"], queryFn: fetchPerformanceAnalytics });

  const stageRows = perf?.stage_averages
    ? [
        { stage: "Planner", ms: perf.stage_averages.planning_ms },
        { stage: "Retrieval", ms: perf.stage_averages.retrieval_ms },
        { stage: "Rerank", ms: perf.stage_averages.rerank_ms },
        { stage: "LLM", ms: perf.stage_averages.llm_ms },
        { stage: "Validation", ms: perf.stage_averages.validation_ms },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Analytics & Telemetry</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
          Real query logs, stage latency averages, unknown-answer frequency, and agent execution timings.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Total Queries" value={overview?.total_queries ?? 0} />
        <StatCard label="Avg Total Latency" value={`${(overview?.avg_response_ms ?? 0).toFixed(1)} ms`} />
        <StatCard label="Failed Queries" value={overview?.failed_queries ?? 0} />
        <StatCard label="Unknown Answers" value={overview?.unknown_answers ?? 0} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] p-5">
          <h2 className="text-sm font-semibold mb-4">Average Latency by Pipeline Stage (ms)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={stageRows}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" opacity={0.25} />
                <XAxis dataKey="stage" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="ms" fill="#3b82f6" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] p-5">
          <h2 className="text-sm font-semibold mb-4">Per-Agent Average Execution Time (ms)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={perf?.agent_timings ?? []} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" opacity={0.25} />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="agent_name" width={150} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="avg_ms" fill="#8b5cf6" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] p-5">
          <h2 className="text-sm font-semibold mb-3">Most Searched Topics</h2>
          <div className="flex flex-wrap gap-2">
            {(queries?.top_topics ?? []).map((t: { topic: string; count: number }) => (
              <span
                key={t.topic}
                className="rounded-full border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-1 text-xs"
              >
                {t.topic} <span className="font-mono text-blue-500">({t.count})</span>
              </span>
            ))}
            {!(queries?.top_topics?.length) && (
              <p className="text-xs text-slate-500">No topic data recorded yet.</p>
            )}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] p-5">
          <h2 className="text-sm font-semibold mb-3">Query Intent Distribution</h2>
          <div className="space-y-2">
            {(queries?.intent_breakdown ?? []).map((item: { intent: string; count: number }) => (
              <div key={item.intent} className="flex items-center justify-between text-xs py-1">
                <span>{item.intent}</span>
                <span className="font-mono font-semibold text-violet-500">{item.count}</span>
              </div>
            ))}
            {!(queries?.intent_breakdown?.length) && (
              <p className="text-xs text-slate-500">No query intents recorded yet.</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

const StatCard: React.FC<{ label: string; value: string | number }> = ({ label, value }) => (
  <div className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] p-4">
    <p className="text-xs text-slate-500">{label}</p>
    <p className="mt-2 text-2xl font-bold">{value}</p>
  </div>
);
