import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Search, Upload, X } from "lucide-react";
import { api } from "../api/client";
import { ContributionBars } from "../components/ContributionBars";
import { RiskBadge } from "../components/RiskBadge";
import { useAuth } from "../hooks/useAuth";
import type { Transaction } from "../types";

export const TransactionsPage: React.FC = () => {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const [riskClass, setRiskClass] = useState("");
  const [source, setSource] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [drawerTxnId, setDrawerTxnId] = useState<number | null>(null);
  const [csvMsg, setCsvMsg] = useState<string | null>(null);

  const params = new URLSearchParams({ page: String(page), page_size: "20" });
  if (riskClass) params.set("risk_class", riskClass);
  if (source) params.set("source", source);
  if (search.trim()) params.set("search", search.trim());

  const { data, isLoading } = useQuery({
    queryKey: ["transactions", riskClass, source, search, page],
    queryFn: () => api.listTransactions(params),
  });

  const { data: detail } = useQuery({
    queryKey: ["txn-detail", drawerTxnId],
    queryFn: () => api.getTransactionDetail(drawerTxnId!),
    enabled: drawerTxnId !== null,
  });

  const handleCsvUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setCsvMsg("Uploading & scoring...");
    try {
      const res = await api.uploadCsv(file);
      setCsvMsg(`Imported ${res.accepted} transactions (${res.duplicates} duplicates, ${res.errors} errors).`);
      queryClient.invalidateQueries({ queryKey: ["transactions"] });
    } catch (err: any) {
      setCsvMsg(`Upload error: ${err.message}`);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Transactions</h1>
          <p className="text-sm text-[#656D85] dark:text-slate-400">
            Search scored UPI transactions and inspect per-feature Bayes explanations
          </p>
        </div>

        {(user?.role === "admin" || user?.role === "analyst") && (
          <label className="daylight-pill-btn cursor-pointer bg-[#212A4A] text-[#FAF9F6] hover:bg-[#171E36] dark:bg-[#ABAEE8] dark:text-[#19203A]">
            <Upload className="h-4 w-4" />
            <span>Upload CSV</span>
            <input type="file" accept=".csv" className="hidden" onChange={handleCsvUpload} />
          </label>
        )}
      </div>

      {csvMsg && (
        <div className="rounded-2xl border border-[#D4D6F5] bg-[#EAEBFA] px-4 py-2.5 text-xs text-[#212A4A] dark:border-indigo-900 dark:bg-indigo-950/50 dark:text-indigo-200">
          {csvMsg}
        </div>
      )}

      {/* Filters */}
      <div className="flex flex-wrap gap-3 rounded-3xl border border-[#EAE6DF] bg-[#FCFBF8] p-4 shadow-daylight dark:border-slate-800 dark:bg-[#19203A]">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="absolute left-3.5 top-2.5 h-4 w-4 text-[#8E94A6]" />
          <input
            type="text"
            placeholder="Search Transaction ID or Region..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            className="w-full rounded-full border border-[#E2DDD4] bg-[#F8F6F1] py-2 pl-10 pr-4 text-sm focus:border-[#ABAEE8] focus:outline-none dark:border-slate-700 dark:bg-slate-800"
          />
        </div>
        <select
          aria-label="Filter by risk class"
          value={riskClass}
          onChange={(e) => {
            setRiskClass(e.target.value);
            setPage(1);
          }}
          className="rounded-full border border-[#E2DDD4] bg-[#F8F6F1] px-4 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
        >
          <option value="">All Risk Classes</option>
          <option value="Normal">Normal</option>
          <option value="Suspicious">Suspicious</option>
          <option value="Potentially Fraudulent">Potentially Fraudulent</option>
        </select>
        <select
          aria-label="Filter by source"
          value={source}
          onChange={(e) => {
            setSource(e.target.value);
            setPage(1);
          }}
          className="rounded-full border border-[#E2DDD4] bg-[#F8F6F1] px-4 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
        >
          <option value="">All Sources</option>
          <option value="api">API</option>
          <option value="simulator">Simulator</option>
          <option value="csv">CSV</option>
          <option value="seed">Seed</option>
        </select>
      </div>

      {/* Table */}
      <div className="overflow-x-auto rounded-3xl border border-[#EAE6DF] bg-[#FCFBF8] shadow-daylight dark:border-slate-800 dark:bg-[#19203A]">
        {isLoading ? (
          <div className="p-10 text-center text-sm text-[#656D85]">Loading transactions...</div>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="bg-[#F6F4EF] text-[11px] uppercase tracking-wider text-[#656D85] dark:bg-slate-800 dark:text-slate-400">
              <tr>
                <th className="px-4 py-3.5">Transaction ID</th>
                <th className="px-4 py-3.5">Amount (INR)</th>
                <th className="px-4 py-3.5">Hour</th>
                <th className="px-4 py-3.5">Speed</th>
                <th className="px-4 py-3.5">P(F | T,A,L)</th>
                <th className="px-4 py-3.5">Risk Class</th>
                <th className="px-4 py-3.5">Source</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F0ECE3] dark:divide-slate-800">
              {(data?.items ?? []).map((tx: Transaction) => (
                <tr
                  key={tx.id}
                  onClick={() => setDrawerTxnId(tx.id)}
                  className="cursor-pointer transition-colors hover:bg-[#F6F4EF]/70 dark:hover:bg-slate-800/50"
                >
                  <td className="px-4 py-3 font-mono text-xs font-medium">{tx.external_txn_id}</td>
                  <td className="px-4 py-3 font-semibold">₹{tx.amount_inr.toLocaleString("en-IN")}</td>
                  <td className="px-4 py-3">{tx.time_bucket}:00</td>
                  <td className="px-4 py-3">{tx.speed_kmph.toFixed(0)} km/h</td>
                  <td className="px-4 py-3 font-semibold">{(tx.p_joint * 100).toFixed(2)}%</td>
                  <td className="px-4 py-3">
                    <RiskBadge riskClass={tx.risk_class} score={tx.risk_score} />
                  </td>
                  <td className="px-4 py-3 text-xs uppercase text-[#8E94A6]">{tx.source}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Pagination */}
      <div className="flex items-center justify-between text-xs text-[#656D85]">
        <span>Total matching: {(data?.total ?? 0).toLocaleString()}</span>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => setPage((p) => p - 1)}
            className="rounded-full border border-[#EAE6DF] bg-[#FCFBF8] px-4 py-1.5 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800"
          >
            Previous
          </button>
          <span className="py-1.5 font-medium">Page {page}</span>
          <button
            type="button"
            disabled={(data?.items?.length ?? 0) < 20}
            onClick={() => setPage((p) => p + 1)}
            className="rounded-full border border-[#EAE6DF] bg-[#FCFBF8] px-4 py-1.5 disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800"
          >
            Next
          </button>
        </div>
      </div>

      {/* Detail Drawer */}
      {drawerTxnId !== null && detail && (
        <div className="fixed inset-y-0 right-0 z-50 w-full max-w-lg overflow-y-auto border-l border-[#EAE6DF] bg-[#FCFBF8] p-7 shadow-2xl dark:border-slate-800 dark:bg-[#19203A]">
          <div className="mb-5 flex items-center justify-between">
            <div>
              <h2 className="text-xl font-semibold">Why Was This Flagged?</h2>
              <div className="font-mono text-xs text-[#8E94A6]">
                {detail.transaction.external_txn_id}
              </div>
            </div>
            <button
              type="button"
              aria-label="Close transaction detail"
              onClick={() => setDrawerTxnId(null)}
              className="rounded-full p-2 hover:bg-[#F2EFE8] dark:hover:bg-slate-800"
            >
              <X className="h-5 w-5" />
            </button>
          </div>

          <div className="mb-5 grid grid-cols-2 gap-3 rounded-2xl bg-[#F6F4EF] p-4 text-xs dark:bg-slate-800/60">
            <div>
              <span className="text-[#656D85]">Amount:</span>{" "}
              <strong>₹{detail.transaction.amount_inr.toLocaleString("en-IN")}</strong> ({detail.explanation.amount_bin}k)
            </div>
            <div>
              <span className="text-[#656D85]">Time:</span>{" "}
              <strong>{detail.explanation.time_bucket}:00</strong>
            </div>
            <div>
              <span className="text-[#656D85]">Speed:</span>{" "}
              <strong>{detail.transaction.speed_kmph.toFixed(1)} km/h</strong> ({detail.explanation.speed_bin})
            </div>
            <div>
              <span className="text-[#656D85]">Risk Score:</span>{" "}
              <strong>{detail.transaction.risk_score.toFixed(2)}</strong>
            </div>
          </div>

          <ContributionBars
            priorFraud={detail.explanation.prior_fraud}
            pTime={detail.explanation.p_time}
            pAmount={detail.explanation.p_amount}
            pLocation={detail.explanation.p_location}
            pJoint={detail.explanation.p_joint}
            llrTime={detail.explanation.llr_time}
            llrAmount={detail.explanation.llr_amount}
            llrLocation={detail.explanation.llr_location}
          />
        </div>
      )}
    </div>
  );
};
