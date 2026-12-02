import React, { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import ReactMarkdown from "react-markdown";
import {
  AlertTriangle,
  Bot,
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  Loader2,
  Plus,
  RefreshCw,
  Send,
  ShieldCheck,
  Trash2,
  User,
} from "lucide-react";
import {
  deleteConversation,
  fetchChatHistory,
  streamChat,
} from "../services/api";
import type { AgentStep, ChatMessageItem, SourceCitation } from "../types/api";

const SAMPLE_PROMPTS = [
  "Who is the customer for order 10718?",
  "What is the total price of order 10718?",
  "Summarize stock report condiments",
  "What is the shipping country for order 10448?",
];

export const ChatPage: React.FC = () => {
  const queryClient = useQueryClient();
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessageItem[]>([]);
  const [input, setInput] = useState("");
  const [retrievalMode, setRetrievalMode] = useState("hybrid");
  const [isStreaming, setIsStreaming] = useState(false);
  const [liveSteps, setLiveSteps] = useState<AgentStep[]>([]);
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);
  const [expandedSources, setExpandedSources] = useState<Record<number, boolean>>({});
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  const { data: historyData } = useQuery({
    queryKey: ["chat-history"],
    queryFn: fetchChatHistory,
  });

  const deleteMutation = useMutation({
    mutationFn: deleteConversation,
    onSuccess: (_, deletedId) => {
      if (activeConvId === deletedId) {
        setActiveConvId(null);
        setMessages([]);
      }
      queryClient.invalidateQueries({ queryKey: ["chat-history"] });
    },
  });

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, liveSteps]);

  const selectConversation = (convId: string) => {
    const conv = historyData?.conversations.find((c) => c.id === convId);
    if (conv) {
      setActiveConvId(conv.id);
      setMessages(conv.messages);
      setErrorMsg(null);
    }
  };

  const startNewConversation = () => {
    setActiveConvId(null);
    setMessages([]);
    setLiveSteps([]);
    setErrorMsg(null);
  };

  const sendQuestion = async (questionText: string) => {
    const q = questionText.trim();
    if (!q || isStreaming) return;

    setErrorMsg(null);
    setInput("");
    setIsStreaming(true);
    setLiveSteps([]);

    const userMsg: ChatMessageItem = { role: "user", content: q };
    const assistantPlaceholder: ChatMessageItem = {
      role: "assistant",
      content: "",
      sources: [],
      source_details: {},
      follow_up_questions: [],
    };
    setMessages((prev) => [...prev, userMsg, assistantPlaceholder]);

    try {
      await streamChat(
        {
          question: q,
          conversation_id: activeConvId,
          retrieval_mode: retrievalMode,
          use_reranker: true,
        },
        {
          onConversation: (cid) => setActiveConvId(cid),
          onStep: (step) => setLiveSteps((prev) => [...prev, step]),
          onToken: (token) => {
            setMessages((prev) => {
              const updated = [...prev];
              const last = { ...updated[updated.length - 1] };
              last.content += token;
              updated[updated.length - 1] = last;
              return updated;
            });
          },
          onCompleted: (finalRes) => {
            setActiveConvId(finalRes.conversation_id);
            setMessages((prev) => {
              const updated = [...prev];
              updated[updated.length - 1] = {
                role: "assistant",
                content: finalRes.answer,
                execution_id: finalRes.execution_id,
                sources: finalRes.sources,
                source_details: finalRes.source_details,
                follow_up_questions: finalRes.follow_up_questions,
                validation_status: finalRes.validation_status,
                confidence_score: finalRes.confidence_score,
                retrieval_ms: finalRes.timings.retrieval_ms,
                total_ms: finalRes.timings.total_ms,
                is_unknown_answer: finalRes.is_unknown_answer,
              };
              return updated;
            });
            queryClient.invalidateQueries({ queryKey: ["chat-history"] });
            queryClient.invalidateQueries({ queryKey: ["analytics-overview"] });
          },
          onError: (err) => setErrorMsg(err),
        }
      );
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : "Failed to reach chat stream endpoint.");
    } finally {
      setIsStreaming(false);
    }
  };

  const handleCopy = (idx: number, text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedIdx(idx);
    setTimeout(() => setCopiedIdx(null), 1500);
  };

  const handleRegenerate = () => {
    const lastUser = [...messages].reverse().find((m) => m.role === "user");
    if (lastUser) sendQuestion(lastUser.content);
  };

  return (
    <div className="flex h-[calc(100vh-7rem)] gap-4">
      {/* Conversation History Sidebar */}
      <div className="hidden md:flex w-64 flex-col rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] p-3">
        <button
          onClick={startNewConversation}
          className="flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-3 py-2.5 text-sm font-medium text-white shadow-sm hover:opacity-95 transition"
        >
          <Plus className="h-4 w-4" /> New Conversation
        </button>

        <div className="mt-4 flex-1 space-y-1.5 overflow-y-auto">
          {(historyData?.conversations ?? []).map((conv) => (
            <div
              key={conv.id}
              onClick={() => selectConversation(conv.id)}
              className={`group flex items-center justify-between rounded-xl px-3 py-2 text-xs cursor-pointer transition ${
                activeConvId === conv.id
                  ? "bg-blue-500/15 text-blue-600 dark:text-blue-400 border border-blue-500/25"
                  : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800/60"
              }`}
            >
              <span className="truncate font-medium">{conv.title}</span>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  deleteMutation.mutate(conv.id);
                }}
                aria-label="Delete conversation"
                className="opacity-0 group-hover:opacity-100 text-slate-400 hover:text-rose-500 p-1"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Main Chat Panel */}
      <div className="flex flex-1 flex-col rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-[#0E1422] overflow-hidden">
        {/* Header Bar */}
        <div className="flex items-center justify-between border-b border-slate-200/80 dark:border-slate-800/80 px-5 py-3">
          <div>
            <h1 className="text-sm font-semibold">AI Chat Assistant</h1>
            <p className="text-xs text-slate-500">
              Grounded Multi-Agent RAG with streaming generation & verifiable citations
            </p>
          </div>
          <div className="flex items-center gap-2">
            <select
              value={retrievalMode}
              onChange={(e) => setRetrievalMode(e.target.value)}
              className="rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-2.5 py-1.5 text-xs"
            >
              <option value="hybrid">Hybrid (Semantic + BM25)</option>
              <option value="semantic">Semantic Only</option>
              <option value="keyword">BM25 Keyword</option>
            </select>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto p-5 space-y-5">
          {messages.length === 0 && (
            <div className="flex flex-col items-center justify-center h-full text-center max-w-xl mx-auto">
              <div className="h-12 w-12 rounded-2xl bg-gradient-to-br from-blue-600 to-violet-600 text-white flex items-center justify-center mb-4">
                <Bot className="h-6 w-6" />
              </div>
              <h2 className="text-lg font-semibold">Ask Enterprise AI Knowledge Hub</h2>
              <p className="text-sm text-slate-500 mt-1 mb-6">
                Every answer is retrieved from indexed documents, verified by Validation & Fact Checker agents, and accompanied by source citations.
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 w-full">
                {SAMPLE_PROMPTS.map((sample) => (
                  <button
                    key={sample}
                    onClick={() => sendQuestion(sample)}
                    className="rounded-xl border border-slate-200 dark:border-slate-800 p-3 text-left text-xs hover:border-blue-500/50 hover:bg-blue-500/5 transition"
                  >
                    {sample}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((msg, idx) => (
            <div key={idx} className={`flex gap-3 ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
              {msg.role === "assistant" && (
                <div className="h-8 w-8 shrink-0 rounded-xl bg-gradient-to-br from-blue-600 to-violet-600 text-white flex items-center justify-center">
                  <Bot className="h-4 w-4" />
                </div>
              )}

              <div
                className={`max-w-3xl rounded-2xl px-4 py-3 text-sm ${
                  msg.role === "user"
                    ? "bg-blue-600 text-white"
                    : "border border-slate-200/80 dark:border-slate-800 bg-slate-50/80 dark:bg-slate-900/70"
                }`}
              >
                {msg.role === "assistant" ? (
                  <div className="space-y-3">
                    {/* Generated Answer */}
                    <div className="prose prose-sm dark:prose-invert max-w-none">
                      <ReactMarkdown>{msg.content || (isStreaming ? "Thinking..." : "")}</ReactMarkdown>
                    </div>

                    {/* Validation & Timing Strip */}
                    {msg.validation_status && (
                      <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-200/70 dark:border-slate-800 text-xs">
                        <span
                          className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-medium ${
                            msg.validation_status === "passed"
                              ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                              : "bg-amber-500/10 text-amber-600 dark:text-amber-400"
                          }`}
                        >
                          {msg.validation_status === "passed" ? (
                            <ShieldCheck className="h-3.5 w-3.5" />
                          ) : (
                            <AlertTriangle className="h-3.5 w-3.5" />
                          )}
                          Validation: {msg.validation_status}
                        </span>

                        {typeof msg.confidence_score === "number" && (
                          <span className="text-slate-500 font-mono">
                            Score: {(msg.confidence_score * 100).toFixed(0)}%
                          </span>
                        )}
                        {typeof msg.retrieval_ms === "number" && (
                          <span className="text-slate-500 font-mono">
                            Retrieval: {msg.retrieval_ms.toFixed(0)} ms
                          </span>
                        )}
                        {typeof msg.total_ms === "number" && (
                          <span className="text-slate-500 font-mono">
                            Total: {msg.total_ms.toFixed(0)} ms
                          </span>
                        )}

                        <div className="ml-auto flex items-center gap-1">
                          <button
                            onClick={() => handleCopy(idx, msg.content)}
                            className="rounded-lg p-1 text-slate-400 hover:text-slate-200"
                            title="Copy response"
                          >
                            {copiedIdx === idx ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                          </button>
                          {idx === messages.length - 1 && (
                            <button
                              onClick={handleRegenerate}
                              className="rounded-lg p-1 text-slate-400 hover:text-slate-200"
                              title="Regenerate answer"
                            >
                              <RefreshCw className="h-3.5 w-3.5" />
                            </button>
                          )}
                        </div>
                      </div>
                    )}

                    {/* Source Metadata Summary */}
                    {msg.source_details && Object.keys(msg.source_details).length > 0 && (
                      <div className="flex flex-wrap gap-2 text-xs">
                        {Object.entries(msg.source_details).map(([k, v]) => (
                          <span
                            key={k}
                            className="rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800/70 px-2 py-1"
                          >
                            <span className="text-slate-500">{k}:</span>{" "}
                            <span className="font-medium">{v}</span>
                          </span>
                        ))}
                      </div>
                    )}

                    {/* Expandable Retrieved Source References */}
                    {msg.sources && msg.sources.length > 0 && (
                      <div>
                        <button
                          onClick={() =>
                            setExpandedSources((prev) => ({ ...prev, [idx]: !prev[idx] }))
                          }
                          className="flex items-center gap-1.5 text-xs font-medium text-blue-600 dark:text-blue-400 hover:underline"
                        >
                          {expandedSources[idx] ? (
                            <ChevronUp className="h-3.5 w-3.5" />
                          ) : (
                            <ChevronDown className="h-3.5 w-3.5" />
                          )}
                          {msg.sources.length} Retrieved Source Citation(s)
                        </button>

                        {expandedSources[idx] && (
                          <div className="mt-2 space-y-2">
                            {msg.sources.map((src: SourceCitation, sIdx: number) => (
                              <div
                                key={sIdx}
                                className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0B101B] p-3 text-xs"
                              >
                                <div className="flex items-center justify-between mb-1">
                                  <span className="font-semibold text-blue-500">
                                    #{src.rank} · {src.source_name} ({src.label})
                                  </span>
                                  <span className="font-mono text-slate-500">
                                    Relevance {(src.relevance_score * 100).toFixed(0)}% · {src.match_type}
                                  </span>
                                </div>
                                <p className="text-slate-600 dark:text-slate-300 leading-relaxed">
                                  {src.excerpt}
                                </p>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}

                    {/* Follow-up Suggestions */}
                    {msg.follow_up_questions && msg.follow_up_questions.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {msg.follow_up_questions.map((fq) => (
                          <button
                            key={fq}
                            onClick={() => sendQuestion(fq)}
                            className="rounded-full border border-blue-500/30 bg-blue-500/5 px-2.5 py-1 text-xs text-blue-600 dark:text-blue-400 hover:bg-blue-500/15 transition"
                          >
                            {fq}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                ) : (
                  <span>{msg.content}</span>
                )}
              </div>

              {msg.role === "user" && (
                <div className="h-8 w-8 shrink-0 rounded-xl bg-slate-200 dark:bg-slate-800 flex items-center justify-center">
                  <User className="h-4 w-4" />
                </div>
              )}
            </div>
          ))}

          {isStreaming && liveSteps.length > 0 && (
            <div className="flex items-center gap-2 text-xs text-slate-500 pl-11">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-blue-500" />
              <span>
                Running: {liveSteps[liveSteps.length - 1]?.agent_name} (
                {liveSteps[liveSteps.length - 1]?.duration_ms.toFixed(0)} ms)
              </span>
            </div>
          )}

          {errorMsg && (
            <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-500">
              {errorMsg}
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Input Bar */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendQuestion(input);
          }}
          className="border-t border-slate-200/80 dark:border-slate-800/80 p-4 flex items-center gap-3"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a question about orders, invoices, or uploaded company documents..."
            disabled={isStreaming}
            className="flex-1 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-4 py-2.5 text-sm focus:border-blue-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={isStreaming || !input.trim()}
            className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2.5 text-sm font-medium text-white disabled:opacity-50 hover:opacity-95 transition"
          >
            {isStreaming ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
            Send
          </button>
        </form>
      </div>
    </div>
  );
};
