import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Eye,
  FileText,
  RefreshCw,
  Search,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import {
  deleteDocument,
  fetchDocumentDetail,
  fetchDocuments,
  reindexDocument,
  uploadDocuments,
} from "../services/api";
import type { DocumentDetail, DocumentItem } from "../types/api";

const ALLOWED_EXTENSIONS = [".pdf", ".docx", ".txt", ".csv", ".xlsx"];
const MAX_SIZE_BYTES = 25 * 1024 * 1024;

export const DocumentsPage: React.FC = () => {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [uploadCategory, setUploadCategory] = useState("uploaded");
  const [dragActive, setDragActive] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [uploadNotice, setUploadNotice] = useState<string | null>(null);
  const [errorNotice, setErrorNotice] = useState<string | null>(null);
  const [previewDoc, setPreviewDoc] = useState<DocumentDetail | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["documents", search, categoryFilter],
    queryFn: () => fetchDocuments({ search, category: categoryFilter }),
  });

  const uploadMutation = useMutation({
    mutationFn: (files: File[]) => uploadDocuments(files, uploadCategory, setUploadProgress),
    onSuccess: (res) => {
      setUploadProgress(null);
      const msgs = (res.results || []).map((r: { message: string }) => r.message).join(" | ");
      setUploadNotice(msgs || "Upload completed.");
      setErrorNotice(null);
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      queryClient.invalidateQueries({ queryKey: ["analytics-overview"] });
    },
    onError: (err: unknown) => {
      setUploadProgress(null);
      const axiosErr = err as { response?: { data?: { detail?: string } }; message?: string };
      const detail = axiosErr?.response?.data?.detail;
      setErrorNotice(detail || (err instanceof Error ? err.message : "Upload failed."));
    },
  });

  const deleteMutation = useMutation({
    mutationFn: deleteDocument,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      queryClient.invalidateQueries({ queryKey: ["analytics-overview"] });
    },
  });

  const reindexMutation = useMutation({
    mutationFn: reindexDocument,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      setUploadNotice("Document re-indexed successfully.");
    },
  });

  const handleFiles = (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    setErrorNotice(null);
    setUploadNotice(null);
    const valid: File[] = [];

    for (const file of Array.from(fileList)) {
      const ext = "." + (file.name.split(".").pop() || "").toLowerCase();
      if (!ALLOWED_EXTENSIONS.includes(ext)) {
        setErrorNotice(`Unsupported file '${file.name}'. Allowed: ${ALLOWED_EXTENSIONS.join(", ")}`);
        return;
      }
      if (file.size > MAX_SIZE_BYTES) {
        setErrorNotice(`File '${file.name}' exceeds 25 MB limit.`);
        return;
      }
      valid.push(file);
    }
    uploadMutation.mutate(valid);
  };

  const openPreview = async (docId: string) => {
    const detail = await fetchDocumentDetail(docId);
    setPreviewDoc(detail);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Document Management</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
          Upload PDF, DOCX, TXT, CSV, or XLSX files into ChromaDB with duplicate detection and safe deletion.
        </p>
      </div>

      {/* Drag and Drop Uploader */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          handleFiles(e.dataTransfer.files);
        }}
        className={`rounded-2xl border-2 border-dashed p-8 text-center transition ${
          dragActive
            ? "border-blue-500 bg-blue-500/10"
            : "border-slate-300 dark:border-slate-700 bg-white dark:bg-[#0E1422]"
        }`}
      >
        <UploadCloud className="mx-auto h-10 w-10 text-blue-500 mb-3" />
        <p className="text-sm font-semibold">Drag & drop enterprise documents here</p>
        <p className="text-xs text-slate-500 mt-1">
          Supported: PDF, DOCX, TXT, CSV, XLSX (max 25 MB per file)
        </p>

        <div className="mt-4 flex flex-wrap items-center justify-center gap-3">
          <select
            value={uploadCategory}
            onChange={(e) => setUploadCategory(e.target.value)}
            className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-2 text-xs"
          >
            <option value="uploaded">Category: General Upload</option>
            <option value="policy">Category: Policy</option>
            <option value="finance">Category: Finance / Invoice</option>
            <option value="operations">Category: Operations</option>
          </select>

          <label className="cursor-pointer rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2 text-xs font-medium text-white hover:opacity-95">
            Select Files
            <input
              type="file"
              multiple
              accept=".pdf,.docx,.txt,.csv,.xlsx"
              className="hidden"
              onChange={(e) => handleFiles(e.target.files)}
            />
          </label>
        </div>

        {uploadProgress !== null && (
          <div className="mt-4 max-w-md mx-auto">
            <div className="h-2 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
              <div
                className="h-full bg-blue-500 transition-all"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
            <p className="text-xs text-slate-500 mt-1">Uploading & indexing... {uploadProgress}%</p>
          </div>
        )}
      </div>

      {uploadNotice && (
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-600 dark:text-emerald-400">
          {uploadNotice}
        </div>
      )}
      {errorNotice && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-500">
          {errorNotice}
        </div>
      )}

      {/* Filter Bar */}
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter documents by filename or type..."
            className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0E1422] pl-9 pr-4 py-2 text-sm"
          />
        </div>
        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0E1422] px-3 py-2 text-sm"
        >
          <option value="all">All Categories</option>
          <option value="enterprise_corpus">Enterprise Corpus</option>
          <option value="uploaded">General Upload</option>
          <option value="policy">Policy</option>
          <option value="finance">Finance</option>
          <option value="operations">Operations</option>
        </select>
      </div>

      {/* Document Table */}
      <div className="rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200/80 dark:border-slate-800/80 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Document</th>
              <th className="px-4 py-3">Category</th>
              <th className="px-4 py-3">Chunks</th>
              <th className="px-4 py-3">Words</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
            {isLoading && (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                  Loading documents...
                </td>
              </tr>
            )}
            {(data?.documents ?? []).map((doc: DocumentItem) => (
              <tr key={doc.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-900/40">
                <td className="px-4 py-3">
                  <div className="flex items-center gap-2.5">
                    <FileText className="h-4 w-4 text-blue-500 shrink-0" />
                    <div>
                      <p className="font-medium">{doc.filename}</p>
                      <p className="text-xs text-slate-500 uppercase">{doc.file_type}</p>
                    </div>
                  </div>
                </td>
                <td className="px-4 py-3 text-xs">{doc.category}</td>
                <td className="px-4 py-3 font-mono text-xs">{doc.chunk_count.toLocaleString()}</td>
                <td className="px-4 py-3 font-mono text-xs">{doc.word_count.toLocaleString()}</td>
                <td className="px-4 py-3">
                  <span className="rounded-full bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 px-2.5 py-0.5 text-xs font-medium">
                    {doc.status}
                  </span>
                </td>
                <td className="px-4 py-3 text-right">
                  <div className="inline-flex items-center gap-1">
                    <button
                      onClick={() => openPreview(doc.id)}
                      title="Preview document"
                      className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-blue-500"
                    >
                      <Eye className="h-4 w-4" />
                    </button>
                    <button
                      onClick={() => reindexMutation.mutate(doc.id)}
                      title="Re-index document"
                      className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-violet-500"
                    >
                      <RefreshCw className="h-4 w-4" />
                    </button>
                    {doc.id !== "builtin_company_csv" && (
                      <button
                        onClick={() => deleteMutation.mutate(doc.id)}
                        title="Delete document"
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-rose-500"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Preview Modal */}
      {previewDoc && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <div className="w-full max-w-2xl rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0E1422] p-6 shadow-2xl">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="font-semibold">{previewDoc.filename}</h3>
                <p className="text-xs text-slate-500">
                  {previewDoc.chunk_count} chunks · {previewDoc.word_count} words · Hash {previewDoc.content_hash.slice(0, 12)}...
                </p>
              </div>
              <button
                onClick={() => setPreviewDoc(null)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <pre className="max-h-96 overflow-y-auto whitespace-pre-wrap rounded-xl bg-slate-50 dark:bg-slate-900 p-4 text-xs leading-relaxed">
              {previewDoc.preview_text}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
};
