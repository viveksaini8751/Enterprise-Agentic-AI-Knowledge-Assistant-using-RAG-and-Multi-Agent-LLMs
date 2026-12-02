import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import App from "../App";

vi.mock("../services/api", () => ({
  fetchHealth: vi.fn().mockResolvedValue({
    status: "healthy",
    app_name: "Enterprise AI Knowledge Hub",
    version: "2.0.0",
    database: { status: "healthy", backend: "sqlite", connected: true },
    vector_store: { status: "healthy", collection: "company_documents", count: 2851 },
    ollama: {
      status: "healthy",
      reachable: true,
      active_model: "llama3.2:3b",
      model_available: true,
      available_models: ["llama3.2:3b"],
    },
  }),
  fetchOverview: vi.fn().mockResolvedValue({
    total_documents: 1,
    total_indexed_chunks: 2851,
    total_queries: 0,
    avg_response_ms: 0,
    retrieval_success_rate: 0,
    failed_queries: 0,
    unknown_answers: 0,
    active_model: "llama3.2:3b",
    database_status: "healthy",
    database_backend: "sqlite",
    vector_store_status: "healthy",
    last_indexing_time: null,
    recent_queries: [],
    recent_documents: [],
    chunks_by_type: [],
  }),
  fetchQueriesAnalytics: vi.fn().mockResolvedValue({
    daily_activity: [],
    intent_breakdown: [],
    top_topics: [],
    recent_executions: [],
  }),
  fetchPerformanceAnalytics: vi.fn().mockResolvedValue({
    latency_series: [],
    agent_timings: [],
    stage_averages: {},
  }),
}));

describe("Enterprise AI Knowledge Hub App", () => {
  it("renders sidebar navigation and overview heading", async () => {
    render(<App />);
    expect(screen.getByText("Knowledge Hub")).toBeInTheDocument();
    expect(screen.getByText("AI Chat Assistant")).toBeInTheDocument();
    expect(screen.getByText("Document Management")).toBeInTheDocument();
    expect(screen.getByText("Agent Workflow")).toBeInTheDocument();
    expect(await screen.findByText("Enterprise AI Overview")).toBeInTheDocument();
  }, 20000);
});
