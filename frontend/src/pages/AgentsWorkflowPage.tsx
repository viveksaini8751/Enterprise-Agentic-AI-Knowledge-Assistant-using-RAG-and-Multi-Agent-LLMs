import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowDown,
  Bot,
  CheckCircle2,
  Clock,
  MinusCircle,
} from "lucide-react";
import { fetchAgentsStatus, fetchExecutionDetail } from "../services/api";
import type { AgentStep } from "../types/api";

const PIPELINE_ORDER = [
  "Query Planner Agent",
  "Retrieval Agent",
  "Reranking Agent",
  "Answer Agent",
  "Validation Agent",
  "Fact Checker Agent",
  "Response Composer Agent",
  "Knowledge Orchestrator",
];

export const AgentsWorkflowPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialExecId = searchParams.get("execution_id") || "";
  const [selectedExecId, setSelectedExecId] = useState(initialExecId);

  const { data: statusData } = useQuery({
    queryKey: ["agents-status"],
    queryFn: fetchAgentsStatus,
    refetchInterval: 10000,
  });

  useEffect(() => {
    if (!selectedExecId && statusData?.latest_execution?.execution_id) {
      setSelectedExecId(statusData.latest_execution.execution_id);
    }
  }, [statusData, selectedExecId]);

  const { data: execDetail } = useQuery({
    queryKey: ["execution-detail", selectedExecId],
    queryFn: () => fetchExecutionDetail(selectedExecId),
    enabled: !!selectedExecId,
  });

  const stepsByName = new Map<string, AgentStep>();
  for (const s of (execDetail?.steps ?? statusData?.latest_execution?.steps ?? []) as AgentStep[]) {
    stepsByName.set(s.agent_name, s);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Multi-Agent Workflow</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Real LangGraph execution pipeline with per-agent timings, states, and I/O summaries.
          </p>
        </div>

        {(statusData?.recent_executions?.length ?? 0) > 0 && (
          <select
            value={selectedExecId}
            onChange={(e) => setSelectedExecId(e.target.value)}
            className="max-w-xs rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0E1422] px-3 py-2 text-xs"
          >
            {statusData.recent_executions.map((ex: { execution_id: string; question: string; total_duration_ms: number }) => (
              <option key={ex.execution_id} value={ex.execution_id}>
                {ex.question.slice(0, 42)} ({ex.total_duration_ms.toFixed(0)} ms)
              </option>
            ))}
          </select>
        )}
      </div>

      {/* Selected Query Banner */}
      {execDetail && (
        <div className="rounded-2xl border border-blue-500/25 bg-blue-500/5 p-4 text-xs flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="text-slate-500">User Query:</span>{" "}
            <span className="font-semibold text-sm">{execDetail.question}</span>
          </div>
          <div className="flex items-center gap-3 font-mono">
            <span>Intent: {execDetail.intent}</span>
            <span>Strategy: {execDetail.strategy}</span>
            <span className="text-blue-500 font-bold">
              Total: {execDetail.total_duration_ms.toFixed(1)} ms
            </span>
          </div>
        </div>
      )}

      {/* Pipeline Visualization */}
      <div className="max-w-3xl mx-auto space-y-2">
        {PIPELINE_ORDER.map((agentName, idx) => {
          const step = stepsByName.get(agentName);
          const status = step?.status || "pending";
          return (
            <React.Fragment key={agentName}>
              <div className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] p-4 shadow-sm">
                <div className="flex items-center justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600/20 to-violet-600/20 text-blue-500">
                      <Bot className="h-4 w-4" />
                    </div>
                    <div>
                      <p className="text-sm font-semibold">{agentName}</p>
                      <p className="text-xs text-slate-500">
                        {step ? step.input_summary : "Waiting for execution trace"}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2.5">
                    {step && (
                      <span className="font-mono text-xs text-slate-500">
                        {step.duration_ms.toFixed(1)} ms
                      </span>
                    )}
                    <StepBadge status={status} />
                  </div>
                </div>

                {step && (
                  <div className="mt-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 px-3 py-2 text-xs text-slate-600 dark:text-slate-300">
                    <span className="font-medium text-slate-400">Output: </span>
                    {step.output_summary}
                    {step.error_detail && (
                      <p className="mt-1 text-rose-500 font-mono">Error: {step.error_detail}</p>
                    )}
                  </div>
                )}
              </div>

              {idx < PIPELINE_ORDER.length - 1 && (
                <div className="flex justify-center py-0.5 text-slate-400">
                  <ArrowDown className="h-4 w-4" />
                </div>
              )}
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
};

const StepBadge: React.FC<{ status: string }> = ({ status }) => {
  if (status === "completed") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 px-2.5 py-0.5 text-xs font-medium">
        <CheckCircle2 className="h-3.5 w-3.5" /> Completed
      </span>
    );
  }
  if (status === "failed") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-rose-500/10 text-rose-500 px-2.5 py-0.5 text-xs font-medium">
        <AlertCircle className="h-3.5 w-3.5" /> Failed
      </span>
    );
  }
  if (status === "skipped") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-slate-500/10 text-slate-500 px-2.5 py-0.5 text-xs font-medium">
        <MinusCircle className="h-3.5 w-3.5" /> Skipped
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/10 text-amber-500 px-2.5 py-0.5 text-xs font-medium">
      <Clock className="h-3.5 w-3.5" /> {status}
    </span>
  );
};
