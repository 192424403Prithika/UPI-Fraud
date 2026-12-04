import React from "react";
import { Check, ChevronRight } from "lucide-react";
import type { Transaction } from "../types";
import { RiskBadge } from "./RiskBadge";

interface LiveFeedProps {
  items: Transaction[];
  onSelect?: (txn: Transaction) => void;
}

export const LiveFeed: React.FC<LiveFeedProps> = ({ items, onSelect }) => {
  if (items.length === 0) {
    return (
      <div className="rounded-3xl border border-dashed border-[#DFDAD0] bg-[#FCFBF8] p-10 text-center text-sm text-[#656D85] dark:border-slate-700 dark:bg-[#19203A] dark:text-slate-400">
        Waiting for live UPI transactions. Start the simulator or send a transaction to{" "}
        <code className="rounded-full bg-[#F2EFE8] px-2.5 py-0.5 text-xs text-[#1D2642] dark:bg-slate-800 dark:text-slate-200">
          /api/v1/transactions/ingest
        </code>
        .
      </div>
    );
  }

  return (
    <div
      className="max-h-[430px] overflow-y-auto rounded-3xl border border-[#EAE6DF] bg-[#FCFBF8] px-4 py-3 shadow-daylight dark:border-slate-800 dark:bg-[#19203A]"
      aria-label="Live transaction feed"
    >
      <div className="relative divide-y divide-[#F0ECE3] dark:divide-slate-800/80">
        {items.map((tx) => {
          const isHigh = tx.risk_class === "Potentially Fraudulent";
          const isSusp = tx.risk_class === "Suspicious";
          return (
            <button
              key={tx.external_txn_id}
              type="button"
              onClick={() => onSelect?.(tx)}
              className="flex w-full items-center justify-between gap-3 py-3 text-left transition-colors hover:bg-[#F6F4EF]/70 rounded-2xl px-2 dark:hover:bg-slate-800/40"
            >
              <div className="flex items-center gap-3.5 min-w-0">
                <span className="w-11 shrink-0 text-xs font-medium text-[#8E94A6] tabular-nums">
                  {tx.time_bucket}:00
                </span>
                <span
                  aria-hidden="true"
                  className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full border ${
                    isHigh
                      ? "border-[#DF6C66] bg-[#FCE9E7] text-[#9F2E2B]"
                      : isSusp
                      ? "border-[#E6C556] bg-[#FDF3D1] text-[#855C0E]"
                      : "border-[#212A4A] bg-[#212A4A] text-white"
                  }`}
                >
                  {!isHigh && !isSusp ? (
                    <Check className="h-3.5 w-3.5" />
                  ) : (
                    <span className="h-2 w-2 rounded-full bg-current" />
                  )}
                </span>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-[#1D2642] dark:text-slate-100 truncate">
                      {tx.external_txn_id}
                    </span>
                    <span className="text-xs font-semibold text-[#1D2642] dark:text-slate-200">
                      ₹{tx.amount_inr.toLocaleString("en-IN")}
                    </span>
                  </div>
                  <div className="mt-0.5 text-[11px] text-[#656D85] dark:text-slate-400">
                    {tx.region} · {tx.speed_kmph.toFixed(0)} km/h · Score{" "}
                    <strong className="text-[#1D2642] dark:text-slate-200">
                      {tx.risk_score.toFixed(1)}
                    </strong>{" "}
                    · {tx.source}
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <RiskBadge riskClass={tx.risk_class} score={tx.risk_score} />
                <ChevronRight className="h-4 w-4 text-[#A4A9B8]" aria-hidden="true" />
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
};
