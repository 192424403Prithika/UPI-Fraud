import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import { ConfusionMatrix } from "../components/ConfusionMatrix";

export const ModelInsightsPage: React.FC = () => {
  const [threshold, setThreshold] = useState(0.3);

  const { data: params } = useQuery({
    queryKey: ["model-params"],
    queryFn: () => api.getModelParams(),
  });

  const { data: perf } = useQuery({
    queryKey: ["performance", threshold],
    queryFn: () => api.getPerformance(threshold),
  });

  const m = perf?.metrics;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Model Insights &amp; Evaluation</h1>
        <p className="text-sm text-[#656D85] dark:text-slate-400">
          Live priors, Laplace-smoothed likelihoods, interactive threshold confusion matrix, and FP/FN error analysis
        </p>
      </div>

      {/* Priors summary */}
      {params && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
          <div className="daylight-card p-5">
            <div className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#656D85]">
              Prior P(Fraud)
            </div>
            <div className="mt-2 text-2xl font-semibold">{(params.priors.fraud * 100).toFixed(3)}%</div>
          </div>
          <div className="daylight-card p-5">
            <div className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#656D85]">
              Prior P(Normal)
            </div>
            <div className="mt-2 text-2xl font-semibold">{(params.priors.normal * 100).toFixed(3)}%</div>
          </div>
          <div className="daylight-card p-5">
            <div className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#656D85]">
              Total Fraud Counts
            </div>
            <div className="mt-2 text-2xl font-semibold">{params.class_totals.fraud.toLocaleString()}</div>
          </div>
          <div className="daylight-card p-5">
            <div className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#656D85]">
              Total Normal Counts
            </div>
            <div className="mt-2 text-2xl font-semibold">{params.class_totals.normal.toLocaleString()}</div>
          </div>
        </div>
      )}

      {/* Threshold Slider & Live Confusion Matrix */}
      <div className="daylight-card p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold">Live Evaluation on Labelled Transactions</h2>
            <p className="mt-0.5 text-xs text-[#855C0E] dark:text-amber-300">
              Note: Accuracy is misleading on ~1% fraud data; rely on Precision, Recall, F1 Score, and PR-AUC.
            </p>
          </div>
          <div className="flex items-center gap-3 rounded-full border border-[#EAE6DF] bg-[#F6F4EF] px-4 py-2 dark:border-slate-700 dark:bg-slate-800">
            <label htmlFor="thr-slider" className="text-xs font-semibold">
              Threshold: {threshold.toFixed(2)}
            </label>
            <input
              id="thr-slider"
              type="range"
              min={0.05}
              max={0.9}
              step={0.05}
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
              className="w-40 accent-[#212A4A]"
            />
          </div>
        </div>

        {m && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="space-y-4">
              <ConfusionMatrix tn={m.tn} fp={m.fp} fn={m.fn} tp={m.tp} />
              <div className="grid grid-cols-4 gap-2.5 text-center">
                <div className="rounded-2xl bg-[#F6F4EF] p-3 dark:bg-slate-800">
                  <div className="text-[11px] text-[#656D85]">Precision</div>
                  <div className="text-lg font-bold">{m.precision.toFixed(3)}</div>
                </div>
                <div className="rounded-2xl bg-[#F6F4EF] p-3 dark:bg-slate-800">
                  <div className="text-[11px] text-[#656D85]">Recall</div>
                  <div className="text-lg font-bold">{m.recall.toFixed(3)}</div>
                </div>
                <div className="rounded-2xl bg-[#F6F4EF] p-3 dark:bg-slate-800">
                  <div className="text-[11px] text-[#656D85]">F1 Score</div>
                  <div className="text-lg font-bold">{m.f1_score.toFixed(3)}</div>
                </div>
                <div className="rounded-2xl bg-[#EAEBFA] p-3 dark:bg-indigo-950/60">
                  <div className="text-[11px] text-[#4E5685] dark:text-indigo-200">PR-AUC</div>
                  <div className="text-lg font-bold">{m.pr_auc.toFixed(3)}</div>
                </div>
              </div>
            </div>

            <div>
              <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-[#656D85]">
                Precision–Recall Curve
              </h3>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={perf?.pr_curve ?? []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E5E0D8" opacity={0.45} />
                    <XAxis dataKey="recall" type="number" domain={[0, 1]} name="Recall" />
                    <YAxis domain={[0, 1]} name="Precision" />
                    <Tooltip
                      contentStyle={{ borderRadius: 14, border: "1px solid #EAE6DF", backgroundColor: "#FCFBF8" }}
                    />
                    <Line type="monotone" dataKey="precision" stroke="#212A4A" strokeWidth={2.5} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Threshold Comparison Table */}
      {perf?.threshold_comparison && (
        <div className="daylight-card p-6">
          <h2 className="mb-3 text-base font-semibold">Threshold Comparison (0.5 / 0.3 / 0.2 / 0.1)</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-[#F6F4EF] text-[11px] uppercase tracking-wider text-[#656D85] dark:bg-slate-800">
                <tr>
                  <th className="px-3 py-2.5">Threshold</th>
                  <th className="px-3 py-2.5">TN / FP / FN / TP</th>
                  <th className="px-3 py-2.5">Precision</th>
                  <th className="px-3 py-2.5">Recall</th>
                  <th className="px-3 py-2.5">F1 Score</th>
                  <th className="px-3 py-2.5">Accuracy</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F0ECE3] dark:divide-slate-800">
                {perf.threshold_comparison.map((row: any) => (
                  <tr key={row.threshold}>
                    <td className="px-3 py-2.5 font-bold">{row.threshold.toFixed(1)}</td>
                    <td className="px-3 py-2.5 font-mono text-xs">
                      {row.tn} / {row.fp} / {row.fn} / {row.tp}
                    </td>
                    <td className="px-3 py-2.5">{row.precision.toFixed(3)}</td>
                    <td className="px-3 py-2.5">{row.recall.toFixed(3)}</td>
                    <td className="px-3 py-2.5 font-semibold">{row.f1_score.toFixed(3)}</td>
                    <td className="px-3 py-2.5 text-[#656D85]">{row.accuracy.toFixed(4)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Likelihood Tables (Amount & Speed) */}
      {params && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {(["amount_bin", "speed_bin"] as const).map((feat) => (
            <div key={feat} className="daylight-card p-5">
              <h3 className="mb-3 text-xs font-semibold uppercase tracking-[0.14em] text-[#656D85]">
                Likelihood Table: {feat}
              </h3>
              <table className="w-full text-left text-xs">
                <thead className="bg-[#F6F4EF] text-[#656D85] dark:bg-slate-800">
                  <tr>
                    <th className="px-2.5 py-2">Bin</th>
                    <th className="px-2.5 py-2">P(X|Fraud)</th>
                    <th className="px-2.5 py-2">P(X|Normal)</th>
                    <th className="px-2.5 py-2">P(Fraud|X)</th>
                    <th className="px-2.5 py-2">LLR</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F0ECE3] dark:divide-slate-800">
                  {params.features[feat].map((r: any) => (
                    <tr key={r.bin}>
                      <td className="px-2.5 py-2 font-semibold">{r.bin}</td>
                      <td className="px-2.5 py-2">{(r.p_given_fraud * 100).toFixed(2)}%</td>
                      <td className="px-2.5 py-2">{(r.p_given_normal * 100).toFixed(2)}%</td>
                      <td className="px-2.5 py-2 font-bold">{(r.p_fraud_given_bin * 100).toFixed(2)}%</td>
                      <td className="px-2.5 py-2">{r.llr.toFixed(2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
        </div>
      )}

      {/* Error Analysis FP / FN */}
      {perf && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="daylight-card p-5">
            <h3 className="mb-2 text-sm font-semibold">Sample False Positives ({perf.false_positives.length})</h3>
            <div className="max-h-56 overflow-y-auto text-xs">
              <table className="w-full text-left">
                <thead>
                  <tr className="text-[#656D85]">
                    <th className="py-1.5">ID</th>
                    <th>Hour</th>
                    <th>Amount</th>
                    <th>Speed</th>
                    <th>Score</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F0ECE3] dark:divide-slate-800">
                  {perf.false_positives.map((r: any) => (
                    <tr key={r.id}>
                      <td className="py-1.5 font-mono">{r.external_txn_id}</td>
                      <td>{r.hour}</td>
                      <td>₹{r.amount_inr}</td>
                      <td>{r.speed_bin}</td>
                      <td>{r.risk_score}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="daylight-card p-5">
            <h3 className="mb-2 text-sm font-semibold">Sample False Negatives ({perf.false_negatives.length})</h3>
            <div className="max-h-56 overflow-y-auto text-xs">
              <table className="w-full text-left">
                <thead>
                  <tr className="text-[#656D85]">
                    <th className="py-1.5">ID</th>
                    <th>Hour</th>
                    <th>Amount</th>
                    <th>Speed</th>
                    <th>Score</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F0ECE3] dark:divide-slate-800">
                  {perf.false_negatives.map((r: any) => (
                    <tr key={r.id}>
                      <td className="py-1.5 font-mono">{r.external_txn_id}</td>
                      <td>{r.hour}</td>
                      <td>₹{r.amount_inr}</td>
                      <td>{r.speed_bin}</td>
                      <td>{r.risk_score}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
