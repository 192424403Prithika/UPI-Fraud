import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  ArrowRight,
  Bell,
  ChevronRight,
  Clock,
  Gauge,
  MapPin,
  Moon,
  Pause,
  Play,
  Sliders,
  Sparkles,
  Sun,
  Wallet,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import { ContributionBars } from "../components/ContributionBars";
import { KpiCard } from "../components/KpiCard";
import { LiveFeed } from "../components/LiveFeed";
import { RiskBadge } from "../components/RiskBadge";
import { useAuth } from "../hooks/useAuth";
import { useLiveStream } from "../hooks/useLiveStream";
import type { Transaction } from "../types";

export const LiveDashboardPage: React.FC = () => {
  const { user, theme, toggleTheme } = useAuth();
  const navigate = useNavigate();
  const {
    liveFeed,
    summary,
    openAlertsCount,
    soundEnabled,
    setSoundEnabled,
    refreshSummary,
  } = useLiveStream();

  const [selectedTxn, setSelectedTxn] = useState<Transaction | null>(null);
  const [simBusy, setSimBusy] = useState(false);

  const { data: timeseries = [] } = useQuery({
    queryKey: ["timeseries"],
    queryFn: () => api.getTimeseries(40),
    refetchInterval: 3000,
  });

  const { data: recentData } = useQuery({
    queryKey: ["recent-txns"],
    queryFn: () => api.listTransactions(new URLSearchParams({ page: "1", page_size: "15" })),
  });

  const { data: hourly = [] } = useQuery({
    queryKey: ["hourly-fraud-rate-mini"],
    queryFn: () => api.getHourlyFraudRate(),
  });

  const canControlSim = user?.role === "admin" || user?.role === "analyst";
  const displayedFeed = liveFeed.length > 0 ? liveFeed : (recentData?.items ?? []);

  const toggleSimulator = async () => {
    setSimBusy(true);
    try {
      if (summary?.simulator_running) {
        await api.stopSimulator();
      } else {
        await api.startSimulator();
      }
      await refreshSummary();
    } finally {
      setSimBusy(false);
    }
  };

  // Legitimate safety balance % (matches the iconic Daylight 73%-style ring)
  const totalTxns = summary?.total_transactions ?? 0;
  const flaggedTxns = summary?.flagged_transactions ?? 0;
  const safePct =
    totalTxns > 0
      ? Math.max(0, Math.min(100, Math.round(((totalTxns - flaggedTxns) / totalTxns) * 100)))
      : 99;

  // Compact 7-window sample from hourly data for the "Rhythm" capsule bar chart
  const rhythmSlots = hourly.length >= 24
    ? [
        { label: "00h", rate: hourly[2]?.fraud_rate_pct ?? 0, peak: true },
        { label: "04h", rate: hourly[4]?.fraud_rate_pct ?? 0, peak: true },
        { label: "08h", rate: hourly[8]?.fraud_rate_pct ?? 0, peak: false },
        { label: "12h", rate: hourly[12]?.fraud_rate_pct ?? 0, peak: false },
        { label: "16h", rate: hourly[16]?.fraud_rate_pct ?? 0, peak: false },
        { label: "20h", rate: hourly[20]?.fraud_rate_pct ?? 0, peak: false },
        { label: "23h", rate: hourly[23]?.fraud_rate_pct ?? 0, peak: false },
      ]
    : [];

  return (
    <div className="space-y-7">
      {/* Editorial Top Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="text-[11px] font-semibold uppercase tracking-[0.2em] text-[#8E94A6]">
            DAYLIGHT MONITOR · BAYES CONDITIONAL ENGINE
          </div>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight text-[#1D2642] dark:text-white">
            Your system is steady
          </h1>
          <p className="mt-1 text-sm text-[#656D85] dark:text-slate-400">
            Transparent real-time scoring for{" "}
            <span className="font-medium text-[#1D2642] dark:text-slate-200">
              P(Fraud | Time, Amount, Location)
            </span>
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs text-[#656D85] dark:text-slate-400">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#EAE6DF] bg-[#FCFBF8] px-3.5 py-1.5 dark:border-slate-800 dark:bg-[#19203A]">
            <Sun className="h-3.5 w-3.5 text-[#D8AE30]" aria-hidden="true" />
            <span>Seeded 100k Bayes Priors</span>
          </span>
        </div>
      </div>

      {/* Main Daylight 2-Column Editorial Grid */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* LEFT COLUMN (Hero Gauge + Gradient Banner + Live Timeline) */}
        <div className="xl:col-span-8 space-y-6">
          {/* Hero Balance Card */}
          <div className="relative overflow-hidden rounded-[28px] border border-[#EAE6DF] bg-[#FCFBF8] p-6 md:p-7 shadow-daylight dark:border-slate-800 dark:bg-[#19203A]">
            {/* Warm sunlit accent circle */}
            <div
              aria-hidden="true"
              className="pointer-events-none absolute -right-10 -top-10 h-44 w-44 rounded-full bg-[#F6DF87]/30 blur-2xl"
            />
            <div className="relative grid grid-cols-1 items-center gap-6 md:grid-cols-12">
              {/* Dual-Tone Daylight Ring Gauge */}
              <div className="md:col-span-5 flex flex-col items-center justify-center">
                <div className="relative flex h-44 w-44 items-center justify-center">
                  <svg viewBox="0 0 160 160" className="h-full w-full -rotate-90" aria-hidden="true">
                    <circle
                      cx="80"
                      cy="80"
                      r="64"
                      fill="none"
                      stroke="#ECE8DF"
                      strokeWidth="12"
                    />
                    {/* Periwinkle arc */}
                    <circle
                      cx="80"
                      cy="80"
                      r="64"
                      fill="none"
                      stroke="#ABAEE8"
                      strokeWidth="12"
                      strokeLinecap="round"
                      strokeDasharray={`${(safePct / 100) * 402} 402`}
                    />
                    {/* Sunlit gold secondary highlight */}
                    <circle
                      cx="80"
                      cy="80"
                      r="64"
                      fill="none"
                      stroke="#F6DF87"
                      strokeWidth="12"
                      strokeLinecap="round"
                      strokeDasharray="65 402"
                      strokeDashoffset={`-${Math.max(0, (safePct / 100) * 402 - 65)}`}
                    />
                  </svg>
                  <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
                    <span className="text-4xl font-semibold tracking-tight text-[#1D2642] dark:text-white">
                      {safePct}%
                    </span>
                    <span className="mt-0.5 text-xs font-medium text-[#656D85] dark:text-slate-400">
                      Safe payment rate
                    </span>
                  </div>
                </div>
              </div>

              {/* 4 Signature Icon Pillars (Time, Amount, Location, Latency) */}
              <div className="md:col-span-7 space-y-5">
                <div className="flex items-start justify-between">
                  <div>
                    <div className="text-xs font-medium text-[#656D85] dark:text-slate-400">
                      Model Snapshot
                    </div>
                    <div className="mt-0.5 text-lg font-semibold text-[#1D2642] dark:text-white">
                      {totalTxns.toLocaleString()} transactions scored
                    </div>
                  </div>
                  <span className="rounded-full bg-[#E8F3EC] px-3 py-1 text-xs font-semibold text-[#296344]">
                    {openAlertsCount} open alerts
                  </span>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1">
                  <div className="rounded-2xl bg-[#F6F4EF] p-3 text-center dark:bg-slate-800/60">
                    <Clock className="mx-auto h-4 w-4 text-[#212A4A] dark:text-[#ABAEE8]" />
                    <div className="mt-1.5 text-xs font-semibold">Time</div>
                    <div className="text-[11px] text-[#656D85]">0–23h Buckets</div>
                  </div>
                  <div className="rounded-2xl bg-[#F6F4EF] p-3 text-center dark:bg-slate-800/60">
                    <Wallet className="mx-auto h-4 w-4 text-[#212A4A] dark:text-[#ABAEE8]" />
                    <div className="mt-1.5 text-xs font-semibold">Amount</div>
                    <div className="text-[11px] text-[#656D85]">6 INR Bins</div>
                  </div>
                  <div className="rounded-2xl bg-[#F6F4EF] p-3 text-center dark:bg-slate-800/60">
                    <MapPin className="mx-auto h-4 w-4 text-[#212A4A] dark:text-[#ABAEE8]" />
                    <div className="mt-1.5 text-xs font-semibold">Travel</div>
                    <div className="text-[11px] text-[#656D85]">4 Speed Bins</div>
                  </div>
                  <div className="rounded-2xl bg-[#F6F4EF] p-3 text-center dark:bg-slate-800/60">
                    <Gauge className="mx-auto h-4 w-4 text-[#212A4A] dark:text-[#ABAEE8]" />
                    <div className="mt-1.5 text-xs font-semibold">Speed</div>
                    <div className="text-[11px] text-[#656D85]">
                      {summary ? `${summary.p95_latency_ms.toFixed(2)} ms` : "< 1 ms"}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Lavender Gradient Feature Banner ("Take a breath" inspired) */}
          <div className="relative overflow-hidden rounded-[28px] bg-gradient-to-r from-[#EAEBFA] via-[#E5E7F8] to-[#D8DCF5] p-6 md:p-7 shadow-daylight dark:from-[#232A4A] dark:via-[#262F54] dark:to-[#1C2340]">
            {/* Subtle layered hills SVG illustration */}
            <svg
              viewBox="0 0 400 160"
              className="pointer-events-none absolute bottom-0 right-0 h-full w-72 opacity-60"
              preserveAspectRatio="none"
              aria-hidden="true"
            >
              <circle cx="315" cy="48" r="24" fill="#F6DF87" opacity="0.85" />
              <path
                d="M80 160 Q180 85 280 125 T400 100 L400 160 Z"
                fill="#ABAEE8"
                opacity="0.55"
              />
              <path
                d="M150 160 Q245 100 330 130 T400 120 L400 160 Z"
                fill="#212A4A"
                opacity="0.35"
              />
            </svg>

            <div className="relative max-w-md space-y-3">
              <div className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#4E5685] dark:text-indigo-200">
                INSTANT WHAT-IF SCORING
              </div>
              <h2 className="text-2xl font-semibold leading-snug text-[#1D2642] dark:text-white">
                Inspect any transaction in milliseconds
              </h2>
              <p className="text-xs text-[#4C547A] dark:text-slate-300">
                Test late-night hours, high INR amounts, and impossible travel speeds to see how
                every feature shifts P(Fraud | Evidence).
              </p>
              <button
                type="button"
                onClick={() => navigate("/check")}
                className="daylight-pill-btn bg-[#212A4A] text-[#FAF9F6] hover:bg-[#161D35] dark:bg-[#F6DF87] dark:text-[#1D2642]"
              >
                <span>Check a transaction</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>

          {/* KPI Summary Strip */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <KpiCard
              title="Transactions / min"
              value={summary ? Math.round(summary.txns_per_min).toLocaleString() : "—"}
              subtitle="Live rolling throughput"
              icon={<Activity className="h-4 w-4" />}
            />
            <KpiCard
              title="Labelled Fraud Rate"
              value={summary ? `${summary.fraud_rate_pct.toFixed(2)}%` : "—"}
              subtitle={`${summary?.labelled_fraud.toLocaleString() ?? 0} verified fraud`}
              accent="danger"
            />
            <KpiCard
              title="Avg Risk Score"
              value={summary ? summary.avg_risk_score.toFixed(2) : "—"}
              subtitle="Posterior × 100 scale"
              accent="warning"
            />
          </div>

          {/* Today · Live Stream Timeline */}
          <div className="space-y-3">
            <div className="flex items-center justify-between px-1">
              <h2 className="text-lg font-semibold text-[#1D2642] dark:text-white">
                Today&apos;s Live Stream
              </h2>
              <button
                type="button"
                onClick={() => navigate("/transactions")}
                className="inline-flex items-center gap-1 text-xs font-medium text-[#656D85] hover:text-[#1D2642] dark:text-slate-400"
              >
                <span>See all</span>
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
            <LiveFeed items={displayedFeed} onSelect={setSelectedTxn} />
          </div>
        </div>

        {/* RIGHT COLUMN (Controls Card + Capsule Bar Chart + Midnight Simulator Player) */}
        <div className="xl:col-span-4 space-y-6">
          {/* Daylight Settings-Style Controls Card */}
          <div className="rounded-[28px] border border-[#EAE6DF] bg-[#FCFBF8] p-6 shadow-daylight dark:border-slate-800 dark:bg-[#19203A]">
            <div className="mb-4 flex items-start justify-between">
              <div>
                <h2 className="text-lg font-semibold text-[#1D2642] dark:text-white">Controls</h2>
                <p className="text-xs text-[#656D85] dark:text-slate-400">
                  Tune Daylight monitoring for your rhythm.
                </p>
              </div>
              <Sliders className="h-4 w-4 text-[#656D85]" aria-hidden="true" />
            </div>

            <div className="divide-y divide-[#F0ECE3] dark:divide-slate-800">
              {/* Alert Sound Toggle */}
              <div className="flex items-center justify-between py-3.5">
                <div className="flex items-center gap-3">
                  <Bell className="h-4 w-4 text-[#212A4A] dark:text-[#ABAEE8]" />
                  <div>
                    <div className="text-sm font-medium">Alert chimes</div>
                    <div className="text-[11px] text-[#656D85]">Soft ping on high-risk alerts</div>
                  </div>
                </div>
                <button
                  type="button"
                  role="switch"
                  aria-checked={soundEnabled}
                  aria-label={soundEnabled ? "Mute alert sound" : "Enable alert sound"}
                  onClick={() => setSoundEnabled(!soundEnabled)}
                  className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
                    soundEnabled ? "bg-[#F6DF87]" : "bg-[#E2DDD4] dark:bg-slate-700"
                  }`}
                >
                  <span
                    className={`inline-block h-4 w-4 transform rounded-full bg-white shadow transition-transform ${
                      soundEnabled ? "translate-x-6" : "translate-x-1"
                    }`}
                  />
                </button>
              </div>

              {/* Theme Toggle */}
              <div className="flex items-center justify-between py-3.5">
                <div className="flex items-center gap-3">
                  <Moon className="h-4 w-4 text-[#212A4A] dark:text-[#ABAEE8]" />
                  <div>
                    <div className="text-sm font-medium">Quiet night theme</div>
                    <div className="text-[11px] text-[#656D85]">
                      {theme === "dark" ? "Midnight mode active" : "Daylight cream active"}
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  role="switch"
                  aria-checked={theme === "dark"}
                  aria-label="Toggle quiet night theme"
                  onClick={toggleTheme}
                  className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
                    theme === "dark" ? "bg-[#F6DF87]" : "bg-[#E2DDD4] dark:bg-slate-700"
                  }`}
                >
                  <span
                    className={`inline-block h-4 w-4 transform rounded-full bg-white shadow transition-transform ${
                      theme === "dark" ? "translate-x-6" : "translate-x-1"
                    }`}
                  />
                </button>
              </div>

              {/* Navigation links */}
              <button
                type="button"
                onClick={() => navigate("/model-insights")}
                className="flex w-full items-center justify-between py-3.5 text-left hover:opacity-80"
              >
                <div className="flex items-center gap-3">
                  <Sparkles className="h-4 w-4 text-[#212A4A] dark:text-[#ABAEE8]" />
                  <div>
                    <div className="text-sm font-medium">Model insights</div>
                    <div className="text-[11px] text-[#656D85]">Confusion matrix &amp; PR curve</div>
                  </div>
                </div>
                <ChevronRight className="h-4 w-4 text-[#8E94A6]" />
              </button>
            </div>
          </div>

          {/* "This week" style Capsule Bar Chart (Hourly Fraud Rhythm) */}
          <div className="rounded-[28px] border border-[#EAE6DF] bg-[#FCFBF8] p-6 shadow-daylight dark:border-slate-800 dark:bg-[#19203A]">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-lg font-semibold text-[#1D2642] dark:text-white">Hourly rhythm</h2>
              <span className="text-[11px] font-medium text-[#8E94A6]">Fraud rate %</span>
            </div>

            <div className="h-40 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={rhythmSlots} margin={{ top: 6, right: 4, left: -24, bottom: 0 }}>
                  <XAxis
                    dataKey="label"
                    tick={{ fontSize: 11, fill: "#656D85" }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis tick={{ fontSize: 10, fill: "#8E94A6" }} axisLine={false} tickLine={false} />
                  <Tooltip
                    contentStyle={{
                      borderRadius: 14,
                      border: "1px solid #EAE6DF",
                      backgroundColor: "#FCFBF8",
                    }}
                    formatter={(v: number) => [`${v.toFixed(2)}%`, "Fraud Rate"]}
                  />
                  <Bar dataKey="rate" radius={[12, 12, 12, 12]} barSize={20}>
                    {rhythmSlots.map((slot) => (
                      <Cell
                        key={slot.label}
                        fill={slot.peak ? "#F6DF87" : "#ABAEE8"}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>

            <p className="mt-3 font-serif italic text-xs text-[#656D85] dark:text-slate-400">
              &ldquo;Late-night hours (00:00–05:00) carry the strongest temporal signal.&rdquo;
            </p>
          </div>

          {/* Midnight Navy Feature Card ("A Softer Mind" inspired Simulator Player) */}
          <div className="relative overflow-hidden rounded-[28px] bg-gradient-to-br from-[#212A4A] to-[#171E38] p-6 text-[#FAF9F6] shadow-daylightLg">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="text-[10px] font-semibold uppercase tracking-[0.2em] text-[#ABAEE8]">
                  LIVE STREAM SIMULATOR
                </div>
                <h2 className="mt-1.5 text-xl font-semibold">Synthetic Traffic</h2>
                <p className="mt-1 text-xs text-[#BFC5DE]">
                  {summary?.simulator_running
                    ? "Streaming simulated UPI payments in real time."
                    : "Start the simulator to watch live Bayesian scoring."}
                </p>
              </div>
              <div className="h-14 w-14 shrink-0 rounded-full bg-gradient-to-br from-[#D5D7FA] via-[#ABAEE8] to-[#57619D] p-1 shadow-inner">
                <div className="h-full w-full rounded-full bg-[#F6DF87]/35" />
              </div>
            </div>

            {/* Progress / activity bar */}
            <div className="mt-5">
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/15">
                <div
                  className={`h-full rounded-full bg-[#F6DF87] transition-all duration-500 ${
                    summary?.simulator_running ? "w-2/3 animate-pulse" : "w-1/5"
                  }`}
                />
              </div>
              <div className="mt-1.5 flex justify-between text-[11px] text-[#BFC5DE]">
                <span>{summary ? `${Math.round(summary.txns_per_min)} tx/min` : "0 tx/min"}</span>
                <span>{summary?.simulator_running ? "Active" : "Paused"}</span>
              </div>
            </div>

            {canControlSim && (
              <div className="mt-4 flex items-center justify-center">
                <button
                  type="button"
                  disabled={simBusy}
                  onClick={toggleSimulator}
                  aria-label={summary?.simulator_running ? "Stop Simulator" : "Start Simulator"}
                  className="flex h-12 w-12 items-center justify-center rounded-full bg-[#F6DF87] text-[#1D2642] shadow-md transition-transform hover:scale-105 active:scale-95 disabled:opacity-50"
                >
                  {summary?.simulator_running ? (
                    <Pause className="h-5 w-5 fill-current" />
                  ) : (
                    <Play className="h-5 w-5 fill-current ml-0.5" />
                  )}
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Volume Chart & Selected Transaction Breakdown */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div
          className={`${
            selectedTxn ? "lg:col-span-7" : "lg:col-span-12"
          } rounded-[28px] border border-[#EAE6DF] bg-[#FCFBF8] p-6 shadow-daylight dark:border-slate-800 dark:bg-[#19203A]`}
        >
          <h2 className="mb-3 text-base font-semibold text-[#1D2642] dark:text-white">
            Volume &amp; Alerts Over Time
          </h2>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={timeseries}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E0D8" opacity={0.45} />
                <XAxis dataKey="time" tick={{ fontSize: 10, fill: "#656D85" }} />
                <YAxis tick={{ fontSize: 11, fill: "#656D85" }} />
                <Tooltip
                  contentStyle={{
                    borderRadius: 14,
                    border: "1px solid #EAE6DF",
                    backgroundColor: "#FCFBF8",
                  }}
                />
                <Legend />
                <Line type="monotone" dataKey="volume" stroke="#212A4A" strokeWidth={2.2} dot={false} name="Volume" />
                <Line type="monotone" dataKey="alerts" stroke="#D97067" strokeWidth={2.2} dot={false} name="Alerts" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {selectedTxn && (
          <div className="lg:col-span-5 rounded-[28px] border border-[#EAE6DF] bg-[#FCFBF8] p-6 shadow-daylight dark:border-slate-800 dark:bg-[#19203A]">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <div className="font-mono text-xs text-[#8E94A6]">{selectedTxn.external_txn_id}</div>
                <div className="text-base font-semibold">
                  ₹{selectedTxn.amount_inr.toLocaleString("en-IN")} · Score {selectedTxn.risk_score.toFixed(1)}
                </div>
              </div>
              <RiskBadge riskClass={selectedTxn.risk_class} />
            </div>
            <ContributionBars
              priorFraud={0.0105}
              pTime={selectedTxn.p_time}
              pAmount={selectedTxn.p_amount}
              pLocation={selectedTxn.p_location}
              pJoint={selectedTxn.p_joint}
              llrTime={selectedTxn.llr_time}
              llrAmount={selectedTxn.llr_amount}
              llrLocation={selectedTxn.llr_location}
            />
          </div>
        )}
      </div>
    </div>
  );
};
