import React, { useState } from "react";
import { Calculator } from "lucide-react";
import { api } from "../api/client";
import { ContributionBars } from "../components/ContributionBars";
import { RiskBadge } from "../components/RiskBadge";

export const CheckTransactionPage: React.FC = () => {
  const [hour, setHour] = useState(2);
  const [amountInr, setAmountInr] = useState(15000);
  const [mode, setMode] = useState<"speed" | "distance">("speed");
  const [speedKmph, setSpeedKmph] = useState(1100);
  const [distanceKm, setDistanceKm] = useState(400);
  const [timeMin, setTimeMin] = useState(20);
  const [regionChanged, setRegionChanged] = useState(true);
  const [result, setResult] = useState<any | null>(null);
  const [loading, setLoading] = useState(false);

  const handleEvaluate = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const payload =
        mode === "speed"
          ? { hour, amount_inr: amountInr, speed_kmph: speedKmph, region_changed: regionChanged }
          : {
              hour,
              amount_inr: amountInr,
              distance_km: distanceKm,
              time_since_last_min: timeMin,
              region_changed: regionChanged,
            };
      const res = await api.explainTransaction(payload);
      setResult(res);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Check a Transaction</h1>
        <p className="text-sm text-[#656D85] dark:text-slate-400">
          Test any combination of Time, Amount, and Travel Speed against the live Bayes model
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <form onSubmit={handleEvaluate} className="lg:col-span-5 daylit-form daylight-card space-y-4 p-6">
          <div>
            <label htmlFor="chk-hour" className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#656D85]">
              Transaction Hour (0–23): {hour}:00
            </label>
            <input
              id="chk-hour"
              type="range"
              min={0}
              max={23}
              value={hour}
              onChange={(e) => setHour(Number(e.target.value))}
              className="mt-2 w-full accent-[#212A4A]"
            />
          </div>

          <div>
            <label htmlFor="chk-amt" className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#656D85]">
              Amount (INR)
            </label>
            <input
              id="chk-amt"
              type="number"
              min={1}
              step={100}
              value={amountInr}
              onChange={(e) => setAmountInr(Number(e.target.value))}
              className="mt-1.5 w-full rounded-2xl border border-[#E2DDD4] bg-[#F8F6F1] px-4 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>

          <div>
            <span className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#656D85] mb-1.5">
              Location / Speed Input
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setMode("speed")}
                className={`flex-1 rounded-full px-3 py-1.5 text-xs font-semibold border transition-colors ${
                  mode === "speed"
                    ? "border-[#212A4A] bg-[#212A4A] text-white dark:border-[#ABAEE8] dark:bg-[#ABAEE8] dark:text-[#19203A]"
                    : "border-[#E2DDD4] bg-[#F8F6F1] text-[#5C647D] dark:border-slate-700 dark:bg-slate-800"
                }`}
              >
                Speed (km/h)
              </button>
              <button
                type="button"
                onClick={() => setMode("distance")}
                className={`flex-1 rounded-full px-3 py-1.5 text-xs font-semibold border transition-colors ${
                  mode === "distance"
                    ? "border-[#212A4A] bg-[#212A4A] text-white dark:border-[#ABAEE8] dark:bg-[#ABAEE8] dark:text-[#19203A]"
                    : "border-[#E2DDD4] bg-[#F8F6F1] text-[#5C647D] dark:border-slate-700 dark:bg-slate-800"
                }`}
              >
                Distance &amp; Time
              </button>
            </div>
          </div>

          {mode === "speed" ? (
            <div>
              <label htmlFor="chk-spd" className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#656D85]">
                Travel Speed (km/h)
              </label>
              <input
                id="chk-spd"
                type="number"
                min={0}
                step={25}
                value={speedKmph}
                onChange={(e) => setSpeedKmph(Number(e.target.value))}
                className="mt-1.5 w-full rounded-2xl border border-[#E2DDD4] bg-[#F8F6F1] px-4 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="chk-dist" className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#656D85]">
                  Distance (km)
                </label>
                <input
                  id="chk-dist"
                  type="number"
                  min={0}
                  value={distanceKm}
                  onChange={(e) => setDistanceKm(Number(e.target.value))}
                  className="mt-1.5 w-full rounded-2xl border border-[#E2DDD4] bg-[#F8F6F1] px-4 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
              <div>
                <label htmlFor="chk-mins" className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#656D85]">
                  Elapsed (min)
                </label>
                <input
                  id="chk-mins"
                  type="number"
                  min={1}
                  value={timeMin}
                  onChange={(e) => setTimeMin(Number(e.target.value))}
                  className="mt-1.5 w-full rounded-2xl border border-[#E2DDD4] bg-[#F8F6F1] px-4 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
            </div>
          )}

          <label className="flex items-center gap-2 text-xs font-medium text-[#5C647D] dark:text-slate-300">
            <input
              type="checkbox"
              checked={regionChanged}
              onChange={(e) => setRegionChanged(e.target.checked)}
              className="accent-[#212A4A]"
            />
            <span>Region changed from user&apos;s previous transaction</span>
          </label>

          <button
            type="submit"
            disabled={loading}
            className="daylight-pill-btn w-full bg-[#212A4A] py-3 text-sm text-[#FAF9F6] hover:bg-[#171E36] disabled:opacity-50 dark:bg-[#F6DF87] dark:text-[#1D2642]"
          >
            <Calculator className="h-4 w-4" />
            <span>{loading ? "Computing..." : "Compute Bayes Posterior"}</span>
          </button>
        </form>

        <div className="lg:col-span-7 daylight-card p-6">
          {!result ? (
            <div className="flex h-full min-h-[280px] items-center justify-center text-sm text-[#656D85]">
              Submit transaction parameters to view single-feature and joint Bayesian probabilities.
            </div>
          ) : (
            <div className="space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="text-xs uppercase tracking-wider text-[#8E94A6]">
                    Bins: Hour {result.time_bucket} · Amount {result.amount_bin}k · Speed {result.speed_bin} ({result.speed_kmph.toFixed(1)} km/h)
                  </div>
                  <div className="mt-1 text-3xl font-semibold">
                    Risk Score: {result.risk_score.toFixed(2)} / 100
                  </div>
                </div>
                <RiskBadge riskClass={result.risk_class} score={result.risk_score} />
              </div>

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-5 text-center text-xs">
                <div className="rounded-2xl bg-[#FDF4D4] p-3 text-[#6F4D0B] dark:bg-amber-950/40 dark:text-amber-200">
                  <div>Prior P(F)</div>
                  <div className="mt-0.5 text-sm font-bold">{(result.prior_fraud * 100).toFixed(2)}%</div>
                </div>
                <div className="rounded-2xl bg-[#F6F4EF] p-3 dark:bg-slate-800">
                  <div className="text-[#656D85]">P(F | Time)</div>
                  <div className="mt-0.5 text-sm font-bold">{(result.p_time * 100).toFixed(2)}%</div>
                </div>
                <div className="rounded-2xl bg-[#F6F4EF] p-3 dark:bg-slate-800">
                  <div className="text-[#656D85]">P(F | Amount)</div>
                  <div className="mt-0.5 text-sm font-bold">{(result.p_amount * 100).toFixed(2)}%</div>
                </div>
                <div className="rounded-2xl bg-[#F6F4EF] p-3 dark:bg-slate-800">
                  <div className="text-[#656D85]">P(F | Location)</div>
                  <div className="mt-0.5 text-sm font-bold">{(result.p_location * 100).toFixed(2)}%</div>
                </div>
                <div className="rounded-2xl bg-[#212A4A] p-3 text-[#FAF9F6]">
                  <div className="text-[#ABAEE8]">Joint P(F|T,A,L)</div>
                  <div className="mt-0.5 text-sm font-bold">
                    {(result.p_joint * 100).toFixed(2)}%
                  </div>
                </div>
              </div>

              <ContributionBars
                priorFraud={result.prior_fraud}
                pTime={result.p_time}
                pAmount={result.p_amount}
                pLocation={result.p_location}
                pJoint={result.p_joint}
                llrTime={result.llr_time}
                llrAmount={result.llr_amount}
                llrLocation={result.llr_location}
              />
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
