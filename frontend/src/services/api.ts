
import axios from "axios";
import type {
  AgentStep,
  AnalyticsOverview,
  AppSettings,
  ChatResponse,
  ConversationItem,
  DocumentDetail,
  DocumentItem,
  HealthResponse,
  SourceCitation,
} from "../types/api";

// Render Backend URL
const API_URL = import.meta.env.VITE_API_URL;

if (!API_URL) {
  console.error("VITE_API_URL is not configured.");
}

export const apiClient = axios.create({
  baseURL: `${API_URL}/api`,
  timeout: 60000,
});

export async function fetchHealth(): Promise<HealthResponse> {
  const { data } = await apiClient.get<HealthResponse>("/health");
  return data;
}

export async function fetchOverview(): Promise<AnalyticsOverview> {
  const { data } = await apiClient.get<AnalyticsOverview>("/analytics/overview");
  return data;
}

export async function fetchQueriesAnalytics() {
  const { data } = await apiClient.get("/analytics/queries");
  return data;
}

export async function fetchPerformanceAnalytics() {
  const { data } = await apiClient.get("/analytics/performance");
  return data;
}

export async function fetchDocuments(params?: {
  search?: string;
  category?: string;
  status_filter?: string;
}): Promise<{ total: number; documents: DocumentItem[] }> {
  const { data } = await apiClient.get("/documents", { params });
  return data;
}

export async function fetchDocumentDetail(
  documentId: string
): Promise<DocumentDetail> {
  const { data } = await apiClient.get<DocumentDetail>(
    `/documents/${documentId}`
  );
  return data;
}

export async function uploadDocuments(
  files: File[],
  category: string,
  onProgress?: (percent: number) => void
) {
  const form = new FormData();

  files.forEach((file) => form.append("files", file));
  form.append("category", category);

  const { data } = await apiClient.post("/documents/upload", form, {
    onUploadProgress: (event) => {
      if (event.total && onProgress) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    },
  });

  return data;
}

export async function deleteDocument(documentId: string) {
  const { data } = await apiClient.delete(`/documents/${documentId}`);
  return data;
}

export async function reindexDocument(documentId: string) {
  const { data } = await apiClient.post(`/documents/${documentId}/reindex`);
  return data;
}

export async function searchKnowledgeBase(payload: {
  query: string;
  top_k?: number;
  mode?: string;
  category?: string;
  use_reranker?: boolean;
}): Promise<{
  query: string;
  mode: string;
  candidate_count: number;
  retrieval_ms: number;
  rerank_ms: number;
  results: SourceCitation[];
}> {
  const { data } = await apiClient.post("/search", payload);
  return data;
}

export async function fetchChatHistory(): Promise<{
  conversations: ConversationItem[];
}> {
  const { data } = await apiClient.get("/chat/history");
  return data;
}

export async function deleteConversation(conversationId: string) {
  const { data } = await apiClient.delete(
    `/chat/history/${conversationId}`
  );
  return data;
}

export async function streamChat(
  payload: {
    question: string;
    conversation_id?: string | null;
    retrieval_mode?: string;
    top_k?: number;
    use_reranker?: boolean;
  },
  callbacks: {
    onConversation?: (conversationId: string) => void;
    onStep?: (step: AgentStep) => void;
    onToken?: (token: string) => void;
    onCompleted?: (response: ChatResponse) => void;
    onError?: (err: string) => void;
  }
) {
  try {
    const res = await fetch(`${API_URL}/api/chat/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    });

    if (!res.ok || !res.body) {
      const errText = await res.text();
      callbacks.onError?.(errText || `HTTP ${res.status}`);
      return;
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });

      const events = buffer.split("\n\n");
      buffer = events.pop() || "";

      for (const raw of events) {
        const lines = raw.split("\n");
        let eventName = "message";
        let dataStr = "";

        for (const line of lines) {
          if (line.startsWith("event:")) {
            eventName = line.slice(6).trim();
          } else if (line.startsWith("data:")) {
            dataStr += line.slice(5).trim();
          }
        }

        if (!dataStr) continue;

        try {
          const parsed = JSON.parse(dataStr);

          if (eventName === "conversation") {
            callbacks.onConversation?.(parsed.conversation_id);
          } else if (eventName === "agent_step") {
            callbacks.onStep?.(parsed as AgentStep);
          } else if (eventName === "token") {
            callbacks.onToken?.(parsed.token || "");
          } else if (eventName === "completed") {
            callbacks.onCompleted?.(parsed as ChatResponse);
          } else if (eventName === "error") {
            callbacks.onError?.(parsed.message || "Chat error");
          }
        } catch {
          callbacks.onError?.("Invalid response received from server.");
        }
      }
    }
  } catch (error) {
    callbacks.onError?.(
      error instanceof Error ? error.message : "Network error"
    );
  }
}

export async function fetchAgentsStatus() {
  const { data } = await apiClient.get("/agents/status");
  return data;
}

export async function fetchExecutionDetail(executionId: string) {
  const { data } = await apiClient.get(
    `/agents/executions/${executionId}`
  );
  return data;
}

export async function fetchSettings(): Promise<AppSettings> {
  const { data } = await apiClient.get<AppSettings>("/settings");
  return data;
}

export async function updateSettings(
  payload: AppSettings
): Promise<AppSettings> {
  const { data } = await apiClient.put<AppSettings>(
    "/settings",
    payload
  );
  return data;
}
