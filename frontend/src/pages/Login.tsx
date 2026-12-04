import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Sun } from "lucide-react";
import { useAuth } from "../hooks/useAuth";

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("admin@fraudwatch.local");
  const [password, setPassword] = useState("AdminPass123!");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
      navigate("/");
    } catch (err: any) {
      setError(err.message || "Login failed");
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = (demoEmail: string, demoPwd: string) => {
    setEmail(demoEmail);
    setPassword(demoPwd);
  };

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-[#F6F4EF] p-5 dark:bg-[#111629]">
      {/* Subtle Daylight sunlit & lavender ambient glows */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-24 right-1/4 h-72 w-72 rounded-full bg-[#F6DF87]/35 blur-3xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-24 left-1/4 h-80 w-80 rounded-full bg-[#ABAEE8]/30 blur-3xl"
      />

      <div className="relative w-full max-w-md rounded-[32px] border border-[#EAE6DF] bg-[#FCFBF8] p-8 md:p-10 shadow-daylightLg dark:border-slate-800 dark:bg-[#19203A]">
        <div className="mb-8 text-center">
          <div className="mx-auto mb-3 inline-flex h-12 w-12 items-center justify-center rounded-full bg-[#FDF4D4] text-[#855C0E] dark:bg-amber-950/60 dark:text-amber-300">
            <Sun className="h-6 w-6" aria-hidden="true" />
          </div>
          <h1 className="text-3xl font-light tracking-[0.22em] uppercase text-[#1D2642] dark:text-white">
            FRAUDWATCH
          </h1>
          <p className="mt-1.5 text-[11px] font-medium tracking-[0.18em] uppercase text-[#8E94A6]">
            A SAFER PAYMENT, A CALMER TOMORROW
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label
              htmlFor="email"
              className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#656D85]"
            >
              Email
            </label>
            <input
              id="email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-1.5 w-full rounded-2xl border border-[#E2DDD4] bg-[#F8F6F1] px-4 py-2.5 text-sm text-[#1D2642] focus:border-[#ABAEE8] focus:bg-white focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            />
          </div>

          <div>
            <label
              htmlFor="password"
              className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#656D85]"
            >
              Password
            </label>
            <input
              id="password"
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1.5 w-full rounded-2xl border border-[#E2DDD4] bg-[#F8F6F1] px-4 py-2.5 text-sm text-[#1D2642] focus:border-[#ABAEE8] focus:bg-white focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            />
          </div>

          {error && (
            <div
              role="alert"
              className="rounded-2xl bg-[#FCE9E7] p-3 text-xs text-[#9F2E2B] dark:bg-red-950/60 dark:text-red-300"
            >
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="mt-2 inline-flex w-full items-center justify-center gap-2 rounded-full bg-[#212A4A] px-5 py-3 text-sm font-semibold text-[#FAF9F6] shadow-sm transition-all hover:bg-[#171E36] disabled:opacity-50 dark:bg-[#ABAEE8] dark:text-[#19203A]"
          >
            <span>{submitting ? "Signing in..." : "Enter Workspace"}</span>
            <ArrowRight className="h-4 w-4" />
          </button>
        </form>

        <div className="mt-7 border-t border-[#EAE6DF] pt-5 dark:border-slate-800">
          <div className="mb-2.5 text-center text-[11px] font-medium uppercase tracking-[0.14em] text-[#8E94A6]">
            Demo Role Presets
          </div>
          <div className="flex justify-center gap-2">
            <button
              type="button"
              onClick={() => fillDemo("admin@fraudwatch.local", "AdminPass123!")}
              className="rounded-full border border-[#EAE6DF] bg-[#F6F4EF] px-3.5 py-1.5 text-xs font-medium text-[#1D2642] hover:bg-[#EAEBFA] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              Admin
            </button>
            <button
              type="button"
              onClick={() => fillDemo("analyst@fraudwatch.local", "AnalystPass123!")}
              className="rounded-full border border-[#EAE6DF] bg-[#F6F4EF] px-3.5 py-1.5 text-xs font-medium text-[#1D2642] hover:bg-[#EAEBFA] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              Analyst
            </button>
            <button
              type="button"
              onClick={() => fillDemo("viewer@fraudwatch.local", "ViewerPass123!")}
              className="rounded-full border border-[#EAE6DF] bg-[#F6F4EF] px-3.5 py-1.5 text-xs font-medium text-[#1D2642] hover:bg-[#EAEBFA] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              Viewer
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
