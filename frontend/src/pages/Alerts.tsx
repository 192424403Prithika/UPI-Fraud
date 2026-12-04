import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, ShieldAlert } from "lucide-react";
import { api } from "../api/client";
import { RiskBadge } from "../components/RiskBadge";
import { useAuth } from "../hooks/useAuth";
import type { AlertItem } from "../types";

export const AlertsPage: React.FC = () => {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState("open");
  const [notesById, setNotesById] = useState<Record<number, string>>({});
  const [feedbackMsg, setFeedbackMsg] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["alerts", statusFilter],
    queryFn: () => api.listAlerts(statusFilter === "all" ? undefined : statusFilter),
  });

  const canReview = user?.role === "admin" || user?.role === "analyst";

  const handleReview = async (id: number, decision: "confirmed_fraud" | "false_alarm") => {
    try {
      await api.reviewAlert(id, decision, notesById[id]);
      setFeedbackMsg(
        `Alert #${id} marked as ${decision === "confirmed_fraud" ? "Confirmed Fraud" : "False Alarm"}. Model probabilities updated online.`
      );
      queryClient.invalidateQueries({ queryKey: ["alerts"] });
      queryClient.invalidateQueries({ queryKey: ["model-params"] });
      queryClient.invalidateQueries({ queryKey: ["performance"] });
    } catch (err: any) {
      setFeedbackMsg(`Error: ${err.message}`);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Alerts Queue</h1>
          <p className="text-sm text-[#656D85] dark:text-slate-400">
            Analyst feedback increments Bayesian counts online in real time
          </p>
        </div>

        <select
          aria-label="Filter alerts by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-full border border-[#EAE6DF] bg-[#FCFBF8] px-4 py-2 text-sm shadow-sm dark:border-slate-700 dark:bg-[#19203A]"
        >
          <option value="open">Open Alerts</option>
          <option value="confirmed_fraud">Confirmed Fraud</option>
          <option value="false_alarm">False Alarm</option>
          <option value="all">All Alerts</option>
        </select>
      </div>

      {feedbackMsg && (
        <div className="rounded-2xl border border-[#C8E4D3] bg-[#E8F3EC] px-4 py-2.5 text-xs text-[#296344] dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-200">
          {feedbackMsg}
        </div>
      )}

      {isLoading ? (
        <div className="p-10 text-center text-sm text-[#656D85]">Loading alerts...</div>
      ) : (data?.items?.length ?? 0) === 0 ? (
        <div className="rounded-3xl border border-dashed border-[#DFDAD0] bg-[#FCFBF8] p-10 text-center text-sm text-[#656D85] dark:border-slate-700 dark:bg-[#19203A]">
          No alerts matching filter &ldquo;{statusFilter}&rdquo;.
        </div>
      ) : (
        <div className="space-y-3.5">
          {data.items.map((alert: AlertItem) => {
            const tx = alert.transaction;
            return (
              <div
                key={alert.id}
                className="rounded-3xl border border-[#EAE6DF] bg-[#FCFBF8] p-5 shadow-daylight dark:border-slate-800 dark:bg-[#19203A]"
              >
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold">
                        {tx?.external_txn_id ?? `TXN#${alert.transaction_id}`}
                      </span>
                      {tx && <RiskBadge riskClass={tx.risk_class} score={tx.risk_score} />}
                      <span className="rounded-full bg-[#F2EFE8] px-2.5 py-0.5 text-[11px] font-medium uppercase text-[#5C647D] dark:bg-slate-800 dark:text-slate-300">
                        {alert.status}
                      </span>
                    </div>
                    {tx && (
                      <div className="text-xs text-[#656D85] dark:text-slate-300">
                        Amount: <strong>₹{tx.amount_inr.toLocaleString("en-IN")}</strong> ({tx.amount_bin}k) ·
                        Hour: <strong>{tx.time_bucket}:00</strong> · Speed:{" "}
                        <strong>{tx.speed_kmph.toFixed(1)} km/h</strong> ({tx.speed_bin}) · Joint P(F|T,A,L):{" "}
                        <strong>{(tx.p_joint * 100).toFixed(2)}%</strong>
                      </div>
                    )}
                    {alert.reviewed_by && (
                      <div className="text-[11px] text-[#8E94A6]">
                        Reviewed by {alert.reviewed_by} {alert.notes ? `— "${alert.notes}"` : ""}
                      </div>
                    )}
                  </div>

                  {canReview && alert.status === "open" && (
                    <div className="flex flex-wrap items-center gap-2">
                      <input
                        type="text"
                        placeholder="Analyst notes..."
                        value={notesById[alert.id] ?? ""}
                        onChange={(e) =>
                          setNotesById((prev) => ({ ...prev, [alert.id]: e.target.value }))
                        }
                        className="rounded-full border border-[#E2DDD4] bg-[#F8F6F1] px-3.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
                      />
                      <button
                        type="button"
                        onClick={() => handleReview(alert.id, "confirmed_fraud")}
                        className="daylight-pill-btn bg-[#212A4A] text-[#FAF9F6] hover:bg-[#171E36]"
                      >
                        <ShieldAlert className="h-3.5 w-3.5 text-[#F6DF87]" />
                        <span>Confirm Fraud</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => handleReview(alert.id, "false_alarm")}
                        className="daylight-pill-btn bg-[#E8F3EC] text-[#296344] hover:bg-[#D5E9DC]"
                      >
                        <Check className="h-3.5 w-3.5" />
                        <span>False Alarm</span>
                      </button>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
