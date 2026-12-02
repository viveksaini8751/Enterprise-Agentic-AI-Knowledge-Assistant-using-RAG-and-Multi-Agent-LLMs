import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  Bell,
  Bot,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Database,
  FileText,
  History,
  LayoutDashboard,
  MessageSquare,
  Moon,
  Search,
  Server,
  Settings,
  Sparkles,
  Sun,
  User,
} from "lucide-react";
import { fetchHealth, fetchOverview } from "../services/api";
import { useTheme } from "../context/ThemeContext";

const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: LayoutDashboard },
  { to: "/chat", label: "AI Chat Assistant", icon: MessageSquare },
  { to: "/knowledge-base", label: "Knowledge Base", icon: Search },
  { to: "/documents", label: "Document Management", icon: FileText },
  { to: "/agents", label: "Agent Workflow", icon: Bot },
  { to: "/analytics", label: "Analytics", icon: Activity },
  { to: "/history", label: "Query History", icon: History },
  { to: "/settings", label: "Settings", icon: Settings },
];

export const DashboardLayout: React.FC = () => {
  const [collapsed, setCollapsed] = useState(false);
  const [searchTerm, setSearchTerm] = useState("");
  const [notifOpen, setNotifOpen] = useState(false);
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();

  const { data: health, isError: healthError } = useQuery({
    queryKey: ["health"],
    queryFn: fetchHealth,
    refetchInterval: 20000,
    retry: 1,
  });

  const { data: overview } = useQuery({
    queryKey: ["overview-notif"],
    queryFn: fetchOverview,
    refetchInterval: 30000,
  });

  const handleGlobalSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (searchTerm.trim()) {
      navigate(`/knowledge-base?q=${encodeURIComponent(searchTerm.trim())}`);
    }
  };

  const backendOk = !healthError && !!health;
  const ollamaOk = health?.ollama?.reachable && health?.ollama?.model_available;
  const dbOk = health?.database?.connected && health?.vector_store?.status === "healthy";

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50 text-slate-900 dark:bg-[#070B14] dark:text-slate-100">
      {/* Collapsible Sidebar */}
      <aside
        className={`flex flex-col border-r border-slate-200/80 dark:border-slate-800/80 bg-white/80 dark:bg-[#0B101B]/95 backdrop-blur-xl transition-all duration-200 ${
          collapsed ? "w-[72px]" : "w-64"
        }`}
      >
        <div className="flex h-16 items-center justify-between px-4 border-b border-slate-200/80 dark:border-slate-800/80">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-violet-600 text-white shadow-md shadow-blue-500/20">
              <Sparkles className="h-5 w-5" />
            </div>
            {!collapsed && (
              <div className="min-w-0">
                <p className="text-xs font-bold tracking-wider text-blue-600 dark:text-blue-400 uppercase truncate">
                  Enterprise AI
                </p>
                <p className="text-sm font-semibold text-slate-900 dark:text-white truncate">
                  Knowledge Hub
                </p>
              </div>
            )}
          </div>
          <button
            onClick={() => setCollapsed((c) => !c)}
            aria-label="Toggle sidebar"
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>

        <nav className="flex-1 space-y-1 p-3 overflow-y-auto">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all ${
                  isActive
                    ? "bg-gradient-to-r from-blue-600/15 to-violet-600/15 text-blue-600 dark:text-blue-400 border border-blue-500/25 shadow-sm"
                    : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800/60 hover:text-slate-900 dark:hover:text-slate-100"
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              {!collapsed && <span className="truncate">{label}</span>}
            </NavLink>
          ))}
        </nav>

        {!collapsed && (
          <div className="p-3 m-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/80 dark:bg-slate-900/60 text-xs">
            <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 mb-1">
              <span>Indexed Chunks</span>
              <span className="font-mono font-semibold text-slate-800 dark:text-slate-200">
                {health?.vector_store?.count?.toLocaleString() ?? "—"}
              </span>
            </div>
            <div className="flex items-center justify-between text-slate-500 dark:text-slate-400">
              <span>Active Model</span>
              <span className="font-mono text-violet-600 dark:text-violet-400">
                {health?.ollama?.active_model ?? "llama3.2:3b"}
              </span>
            </div>
          </div>
        )}
      </aside>

      {/* Main Content Shell */}
      <div className="flex flex-1 flex-col min-w-0 overflow-hidden">
        {/* Top Navigation */}
        <header className="flex h-16 shrink-0 items-center justify-between gap-4 border-b border-slate-200/80 dark:border-slate-800/80 bg-white/75 dark:bg-[#0B101B]/80 backdrop-blur-xl px-6">
          <form onSubmit={handleGlobalSearch} className="relative flex-1 max-w-md">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search knowledge base, orders, invoices..."
              className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-100/70 dark:bg-slate-900/70 pl-9 pr-4 py-2 text-sm text-slate-900 dark:text-slate-100 placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
            />
          </form>

          <div className="flex items-center gap-2.5">
            {/* Status Badges */}
            <div className="hidden lg:flex items-center gap-2">
              <StatusPill
                icon={<Server className="h-3.5 w-3.5" />}
                label="API"
                ok={backendOk}
                detail={backendOk ? "Connected" : "Offline"}
              />
              <StatusPill
                icon={<Cpu className="h-3.5 w-3.5" />}
                label={health?.ollama?.active_model ?? "Ollama"}
                ok={!!ollamaOk}
                detail={ollamaOk ? "Ready" : "Unavailable"}
              />
              <StatusPill
                icon={<Database className="h-3.5 w-3.5" />}
                label={health?.database?.backend?.toUpperCase() ?? "DB"}
                ok={!!dbOk}
                detail={dbOk ? "Healthy" : "Check"}
              />
            </div>

            {/* Notifications */}
            <div className="relative">
              <button
                onClick={() => setNotifOpen((o) => !o)}
                aria-label="Notifications"
                className="relative rounded-xl border border-slate-200 dark:border-slate-800 p-2 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
              >
                <Bell className="h-4 w-4" />
                {(overview?.recent_queries?.length ?? 0) > 0 && (
                  <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-blue-500" />
                )}
              </button>
              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111827] p-4 shadow-xl z-50">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                    Recent System Activity
                  </p>
                  <div className="space-y-2 max-h-60 overflow-y-auto">
                    {overview?.recent_queries?.length ? (
                      overview.recent_queries.slice(0, 4).map((q) => (
                        <div
                          key={q.execution_id}
                          className="rounded-lg bg-slate-50 dark:bg-slate-900/70 p-2 text-xs"
                        >
                          <p className="font-medium truncate">{q.question}</p>
                          <p className="text-slate-500 mt-0.5">
                            {q.intent} · {q.total_duration_ms.toFixed(0)} ms
                          </p>
                        </div>
                      ))
                    ) : (
                      <p className="text-xs text-slate-500">No recent queries recorded yet.</p>
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Theme Switcher */}
            <button
              onClick={toggleTheme}
              aria-label="Toggle theme"
              className="rounded-xl border border-slate-200 dark:border-slate-800 p-2 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            {/* User Profile */}
            <div className="flex items-center gap-2 rounded-xl border border-slate-200 dark:border-slate-800 px-2.5 py-1.5">
              <div className="flex h-6 w-6 items-center justify-center rounded-full bg-gradient-to-br from-blue-600 to-violet-600 text-white">
                <User className="h-3.5 w-3.5" />
              </div>
              <span className="hidden sm:inline text-xs font-medium">Enterprise Admin</span>
            </div>
          </div>
        </header>

        {/* Route Outlet */}
        <main className="flex-1 overflow-y-auto p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
};

const StatusPill: React.FC<{
  icon: React.ReactNode;
  label: string;
  ok: boolean;
  detail: string;
}> = ({ icon, label, ok, detail }) => (
  <div
    title={`${label}: ${detail}`}
    className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium ${
      ok
        ? "border-emerald-500/25 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
        : "border-amber-500/25 bg-amber-500/10 text-amber-600 dark:text-amber-400"
    }`}
  >
    <span className={`h-1.5 w-1.5 rounded-full ${ok ? "bg-emerald-500" : "bg-amber-500"}`} />
    {icon}
    <span>{label}</span>
  </div>
);
