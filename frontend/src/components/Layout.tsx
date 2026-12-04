import React, { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Bell,
  Calculator,
  FileText,
  Info,
  LogOut,
  Menu,
  Moon,
  Radio,
  Settings,
  Shield,
  Sun,
  X,
} from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import { useLiveStream } from "../hooks/useLiveStream";

export const Layout: React.FC = () => {
  const { user, theme, toggleTheme, logout } = useAuth();
  const { connectionStatus, retryCount, summary, openAlertsCount, toasts, dismissToast } =
    useLiveStream();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems = [
    { to: "/", label: "Today · Live", icon: Activity },
    { to: "/transactions", label: "Transactions", icon: FileText },
    { to: "/alerts", label: "Alerts", icon: Bell, badge: openAlertsCount },
    { to: "/analytics", label: "Analytics", icon: BarChart3 },
    { to: "/model-insights", label: "Model Insights", icon: Shield },
    { to: "/check", label: "Check Txn", icon: Calculator },
    ...(user?.role === "admin"
      ? [{ to: "/settings", label: "Settings", icon: Settings }]
      : []),
    { to: "/about", label: "About", icon: Info },
  ];

  const statusColor =
    connectionStatus === "connected"
      ? "bg-emerald-500"
      : connectionStatus === "reconnecting" || connectionStatus === "connecting"
      ? "bg-[#E6B83B] animate-pulse"
      : "bg-slate-400";

  return (
    <div className="flex min-h-screen bg-[#F6F4EF] text-[#1D2642] dark:bg-[#111629] dark:text-[#F4F2EC]">
      {/* Sidebar */}
      <aside
        aria-label="Primary navigation"
        className={`fixed inset-y-0 left-0 z-40 w-64 transform border-r border-[#EAE6DF] bg-[#FCFBF8] transition-transform dark:border-slate-800 dark:bg-[#161C33] lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-20 items-center justify-between border-b border-[#EAE6DF] px-5 dark:border-slate-800">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br from-[#ABAEE8] to-[#212A4A] text-white font-semibold tracking-wider shadow-sm">
              FW
            </div>
            <div>
              <div className="text-sm font-semibold tracking-[0.14em] uppercase text-[#1D2642] dark:text-white">
                FRAUDWATCH
              </div>
              <div className="text-[10px] tracking-[0.16em] uppercase text-[#8E94A6]">
                A CALMER UPI GUARD
              </div>
            </div>
          </div>
          <button
            type="button"
            className="lg:hidden rounded-full p-1.5 text-[#656D85]"
            aria-label="Close navigation menu"
            onClick={() => setMobileOpen(false)}
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="space-y-1.5 p-4">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `flex items-center justify-between rounded-full px-4 py-2.5 text-sm font-medium transition-all ${
                    isActive
                      ? "bg-[#212A4A] text-[#FAF9F6] shadow-sm dark:bg-[#ABAEE8] dark:text-[#19203A]"
                      : "text-[#5C647D] hover:bg-[#F2EFE8] hover:text-[#1D2642] dark:text-slate-300 dark:hover:bg-slate-800"
                  }`
                }
              >
                <span className="flex items-center gap-3">
                  <Icon className="h-4 w-4" aria-hidden="true" />
                  <span>{item.label}</span>
                </span>
                {item.badge !== undefined && item.badge > 0 && (
                  <span className="rounded-full bg-[#F6DF87] px-2.5 py-0.5 text-[11px] font-bold text-[#1D2642]">
                    {item.badge}
                  </span>
                )}
              </NavLink>
            );
          })}
        </nav>

        <div className="absolute bottom-0 left-0 right-0 border-t border-[#EAE6DF] bg-[#FCFBF8] p-4 dark:border-slate-800 dark:bg-[#161C33]">
          <p className="mb-3 font-serif italic text-xs text-[#656D85] dark:text-slate-400">
            &ldquo;Clarity in every probability, calm in every payment.&rdquo;
          </p>
          <div className="mb-2.5 flex items-center justify-between text-xs">
            <span className="truncate font-medium text-[#1D2642] dark:text-slate-200">{user?.email}</span>
            <span className="rounded-full bg-[#EAEBFA] px-2 py-0.5 text-[10px] font-semibold uppercase text-[#212A4A] dark:bg-slate-800 dark:text-indigo-300">
              {user?.role}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle dark or light theme"
              className="flex flex-1 items-center justify-center gap-1.5 rounded-full border border-[#EAE6DF] bg-[#F6F4EF] px-3 py-1.5 text-xs font-medium text-[#1D2642] hover:bg-[#EDE9DF] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              {theme === "dark" ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
              <span>{theme === "dark" ? "Daylight" : "Night"}</span>
            </button>
            <button
              type="button"
              onClick={logout}
              aria-label="Log out"
              className="flex items-center justify-center gap-1 rounded-full border border-[#F3C5C0] bg-[#FCE9E7] px-3 py-1.5 text-xs font-medium text-[#9F2E2B] hover:bg-[#FAD7D3] dark:border-red-900 dark:bg-red-950/40 dark:text-red-300"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span>Exit</span>
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-[#EAE6DF] bg-[#F6F4EF]/90 px-5 backdrop-blur-md dark:border-slate-800 dark:bg-[#111629]/90">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="lg:hidden rounded-full p-2 text-[#1D2642] dark:text-slate-300"
              aria-label="Open navigation menu"
              onClick={() => setMobileOpen(true)}
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="inline-flex items-center gap-2 rounded-full border border-[#EAE6DF] bg-[#FCFBF8] px-3 py-1 text-xs font-medium text-[#5C647D] dark:border-slate-800 dark:bg-[#19203A] dark:text-slate-300">
              <span className={`h-2 w-2 rounded-full ${statusColor}`} aria-hidden="true" />
              <span>
                Stream:{" "}
                {connectionStatus === "connected"
                  ? "Live"
                  : connectionStatus === "reconnecting"
                  ? `Reconnecting (#${retryCount})`
                  : connectionStatus}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-4 text-[11px] uppercase tracking-[0.14em] text-[#656D85] dark:text-slate-400">
            <span className="hidden md:inline">Breathe · Verify · Protect</span>
            {summary && (
              <span className="rounded-full bg-[#EAEBFA] px-3 py-1 font-semibold text-[#212A4A] tracking-normal dark:bg-indigo-950/60 dark:text-indigo-200">
                p95 Latency: {summary.p95_latency_ms.toFixed(2)} ms
              </span>
            )}
          </div>
        </header>

        {summary?.simulator_running && (
          <div
            role="status"
            className="flex items-center justify-center gap-2 border-b border-[#F2E09B] bg-[#FDF4D4] px-4 py-2 text-xs font-semibold text-[#6F4D0B] dark:border-amber-900 dark:bg-amber-950/70 dark:text-amber-200"
          >
            <Radio className="h-3.5 w-3.5 animate-pulse" aria-hidden="true" />
            <span>
              Simulated data — Synthetic transaction stream is active (source=simulator). Not live bank traffic.
            </span>
          </div>
        )}

        <main className="flex-1 p-5 md:p-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>

      {/* Live Toast Alerts */}
      <div className="fixed bottom-5 right-5 z-50 space-y-2.5 max-w-sm" aria-live="polite">
        {toasts.map((t) => (
          <div
            key={t.id}
            className="flex items-start justify-between gap-3 rounded-2xl border border-[#F3C5C0] bg-[#FCFBF8] p-4 shadow-daylightLg dark:border-red-800 dark:bg-[#19203A]"
          >
            <div>
              <div className="text-xs font-bold text-[#9F2E2B] dark:text-red-400">{t.title}</div>
              <div className="mt-0.5 text-xs text-[#5C647D] dark:text-slate-300">{t.detail}</div>
            </div>
            <button
              type="button"
              onClick={() => dismissToast(t.id)}
              aria-label="Dismiss notification"
              className="rounded-full p-1 text-[#8E94A6] hover:text-[#1D2642]"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
};
