import React, { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Save } from "lucide-react";
import { fetchSettings, updateSettings } from "../services/api";
import type { AppSettings } from "../types/api";

export const SettingsPage: React.FC = () => {
  const { data, isLoading } = useQuery({ queryKey: ["settings"], queryFn: fetchSettings });
  const [form, setForm] = useState<AppSettings | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  useEffect(() => {
    if (data) setForm(data);
  }, [data]);

  const mutation = useMutation({
    mutationFn: updateSettings,
    onSuccess: (updated) => {
      setForm(updated);
      setSavedMsg("Settings saved and applied to runtime pipeline.");
    },
  });

  if (isLoading || !form) {
    return <div className="text-sm text-slate-500">Loading configuration...</div>;
  }

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">System Settings</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
          Configure Ollama model parameters, chunking, hybrid retrieval weighting, and relevance thresholds.
        </p>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          setSavedMsg(null);
          mutation.mutate(form);
        }}
        className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] p-6 space-y-4"
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <Field label="Ollama Model">
            <input
              type="text"
              value={form.ollama_model}
              onChange={(e) => setForm({ ...form, ollama_model: e.target.value })}
              className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-2 text-sm"
            />
          </Field>
          <Field label="Top-K Results">
            <input
              type="number"
              min={1}
              max={20}
              value={form.top_k}
              onChange={(e) => setForm({ ...form, top_k: Number(e.target.value) })}
              className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-2 text-sm"
            />
          </Field>
          <Field label="Chunk Size (words)">
            <input
              type="number"
              min={30}
              max={1000}
              value={form.chunk_size}
              onChange={(e) => setForm({ ...form, chunk_size: Number(e.target.value) })}
              className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-2 text-sm"
            />
          </Field>
          <Field label="Chunk Overlap (words)">
            <input
              type="number"
              min={0}
              max={300}
              value={form.chunk_overlap}
              onChange={(e) => setForm({ ...form, chunk_overlap: Number(e.target.value) })}
              className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-2 text-sm"
            />
          </Field>
          <Field label="Hybrid Alpha (0=BM25, 1=Semantic)">
            <input
              type="number"
              step={0.05}
              min={0}
              max={1}
              value={form.hybrid_alpha}
              onChange={(e) => setForm({ ...form, hybrid_alpha: Number(e.target.value) })}
              className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-2 text-sm"
            />
          </Field>
          <Field label="Max Output Tokens">
            <input
              type="number"
              min={64}
              max={2048}
              value={form.llm_max_tokens}
              onChange={(e) => setForm({ ...form, llm_max_tokens: Number(e.target.value) })}
              className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-2 text-sm"
            />
          </Field>
          <Field label="LLM Temperature">
            <input
              type="number"
              step={0.1}
              min={0}
              max={1}
              value={form.llm_temperature}
              onChange={(e) => setForm({ ...form, llm_temperature: Number(e.target.value) })}
              className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-2 text-sm"
            />
          </Field>
          <Field label="Min Relevance Threshold">
            <input
              type="number"
              step={0.05}
              min={0}
              max={1}
              value={form.min_relevance_score}
              onChange={(e) => setForm({ ...form, min_relevance_score: Number(e.target.value) })}
              className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-2 text-sm"
            />
          </Field>
        </div>

        <div className="pt-2 flex items-center gap-3">
          <button
            type="submit"
            disabled={mutation.isPending}
            className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-5 py-2.5 text-sm font-medium text-white hover:opacity-95"
          >
            <Save className="h-4 w-4" />
            {mutation.isPending ? "Saving..." : "Save Settings"}
          </button>
          {savedMsg && <span className="text-xs text-emerald-500">{savedMsg}</span>}
        </div>
      </form>
    </div>
  );
};

const Field: React.FC<{ label: string; children: React.ReactNode }> = ({ label, children }) => (
  <label className="block space-y-1.5">
    <span className="text-xs font-medium text-slate-500">{label}</span>
    {children}
  </label>
);
