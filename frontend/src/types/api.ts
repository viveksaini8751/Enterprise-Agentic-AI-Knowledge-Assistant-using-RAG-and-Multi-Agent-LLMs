export interface SourceCitation {
  rank: number;
  chunk_id?: string | null;
  document_id?: string | null;
  source_name: string;
  label: string;
  order_id?: string | null;
  relevance_score: number;
  semantic_score: number;
  bm25_score: number;
  match_type: string;
  excerpt: string;
}

export interface ExecutionTimings {
  planning_ms: number;
  retrieval_ms: number;
  rerank_ms: number;
  llm_ms: number;
  validation_ms: number;
  total_ms: number;
}

export interface AgentStep {
  step_order: number;
  agent_name: string;
  status: "pending" | "running" | "completed" | "skipped" | "failed" | string;
  duration_ms: number;
  input_summary: string;
  output_summary: string;
  error_detail?: string | null;
}

export interface ChatResponse {
  conversation_id: string;
  execution_id: string;
  answer: string;
  sources: SourceCitation[];
  source_details: Record<string, string>;
  follow_up_questions: string[];
  intent: string;
  strategy: string;
  validation_status: string;
  validation_issues: string[];
  fact_check_status: string;
  contradictions: string[];
  confidence_score: number;
  confidence_label: string;
  is_unknown_answer: boolean;
  timings: ExecutionTimings;
  steps: AgentStep[];
}

export interface ChatMessageItem {
  id?: number;
  role: "user" | "assistant";
  content: string;
  execution_id?: string | null;
  sources?: SourceCitation[];
  source_details?: Record<string, string>;
  follow_up_questions?: string[];
  validation_status?: string | null;
  confidence_score?: number | null;
  retrieval_ms?: number | null;
  total_ms?: number | null;
  is_unknown_answer?: boolean;
  created_at?: string;
}

export interface ConversationItem {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
  messages: ChatMessageItem[];
}

export interface DocumentItem {
  id: string;
  filename: string;
  file_type: string;
  category: string;
  file_size_bytes: number;
  chunk_count: number;
  word_count: number;
  status: string;
  created_at: string;
  last_indexed_at: string;
}

export interface DocumentDetail extends DocumentItem {
  content_hash: string;
  preview_text: string;
  metadata_json: Record<string, unknown>;
}

export interface HealthResponse {
  status: string;
  app_name: string;
  version: string;
  database: { status: string; backend: string; connected: boolean };
  vector_store: { status: string; collection: string; count: number };
  ollama: {
    status: string;
    reachable: boolean;
    active_model: string;
    model_available: boolean;
    available_models: string[];
  };
}

export interface AnalyticsOverview {
  total_documents: number;
  total_indexed_chunks: number;
  total_queries: number;
  avg_response_ms: number;
  retrieval_success_rate: number;
  failed_queries: number;
  unknown_answers: number;
  active_model: string;
  database_status: string;
  database_backend: string;
  vector_store_status: string;
  last_indexing_time: string | null;
  recent_queries: Array<{
    execution_id: string;
    question: string;
    intent: string;
    strategy: string;
    total_duration_ms: number;
    success: boolean;
    is_unknown_answer: boolean;
    created_at: string;
  }>;
  recent_documents: Array<{
    id: string;
    filename: string;
    file_type: string;
    category: string;
    chunk_count: number;
    status: string;
    last_indexed_at: string;
  }>;
  chunks_by_type: Array<{ type: string; chunks: number }>;
}

export interface AppSettings {
  ollama_model: string;
  chunk_size: number;
  chunk_overlap: number;
  top_k: number;
  hybrid_alpha: number;
  llm_temperature: number;
  llm_max_tokens: number;
  min_relevance_score: number;
}
