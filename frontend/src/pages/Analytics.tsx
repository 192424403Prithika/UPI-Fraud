import React from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import { ContributionBars } from "../components/ContributionBars";

export const AnalyticsPage: React.FC = () => {
  const { data: modelParams } = useQuery({
    queryKey: ["model-params"],
    queryFn: () => api.getModelParams(),
  });
  const { data: hourly = [] } = useQuery({
    queryKey: ["hourly-fraud-rate"],
    queryFn: () => api.getHourlyFraudRate(),
  });
  const { data: amountDist = [] } = useQuery({
    queryKey: ["amount-distribution"],
    queryFn: () => api.getAmountDistribution(),
  });
  const { data: speedRate = [] } = useQuery({
    queryKey: ["speed-fraud-rate"],
    queryFn: () => api.getSpeedFraudRate(),
  });
  const { data: highRiskExample } = useQuery({
    queryKey: ["analytics-high-risk-example"],
    queryFn: () => api.explainTransaction({ hour: 2, amount_inr: 15000, speed_kmph: 1100 }),
  });

  const classCounts = modelParams
    ? [
        { name: "Legitimate (0)", count: modelParams.class_totals.normal, fill: "#ABAEE8" },
        { name: "Fraud (1)", count: modelParams.class_totals.fraud, fill: "#212A4A" },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Pattern Analytics</h1>
        <p className="text-sm text-[#656D85] dark:text-slate-400">
          Distributions from sufficient statistics (synthetic baseline + analyst-verified updates)
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* 1. Fraud vs Legitimate */}
        <div className="daylight-card p-6">
          <h2 className="mb-3 text-base font-semibold">Fraud vs. Legitimate Counts</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={classCounts}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E0D8" opacity={0.45} vertical={false} />
                <XAxis dataKey="name" axisLine={false} tickLine={false} />
                <YAxis axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ borderRadius: 14, border: "1px solid #EAE6DF", backgroundColor: "#FCFBF8" }}
                  formatter={(v: number) => v.toLocaleString()}
                />
                <Bar dataKey="count" radius={[12, 12, 12, 12]}>
                  {classCounts.map((entry) => (
                    <Cell key={entry.name} fill={entry.fill} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 2. Fraud Rate by Hour */}
        <div className="daylight-card p-6">
          <h2 className="mb-3 text-base font-semibold">Fraud Rate (%) by Transaction Hour (0–23)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={hourly}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E0D8" opacity={0.45} vertical={false} />
                <XAxis dataKey="hour" tick={{ fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis unit="%" axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ borderRadius: 14, border: "1px solid #EAE6DF", backgroundColor: "#FCFBF8" }}
                  formatter={(v: number) => `${v.toFixed(2)}%`}
                />
                <Bar dataKey="fraud_rate_pct" name="Fraud Rate (%)" radius={[8, 8, 8, 8]}>
                  {hourly.map((h: any) => (
                    <Cell key={h.hour} fill={h.hour <= 5 ? "#F6DF87" : "#ABAEE8"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 3. Amount Distribution */}
        <div className="daylight-card p-6">
          <h2 className="mb-3 text-base font-semibold">Transaction Amount Distribution (% by Class, ₹k)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={amountDist}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E0D8" opacity={0.45} vertical={false} />
                <XAxis dataKey="amount_bin" axisLine={false} tickLine={false} />
                <YAxis unit="%" axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ borderRadius: 14, border: "1px solid #EAE6DF", backgroundColor: "#FCFBF8" }}
                  formatter={(v: number) => `${v.toFixed(2)}%`}
                />
                <Legend />
                <Bar dataKey="legitimate_pct" fill="#ABAEE8" name="Legitimate %" radius={[8, 8, 8, 8]} />
                <Bar dataKey="fraud_pct" fill="#212A4A" name="Fraud %" radius={[8, 8, 8, 8]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 4. Fraud Rate by Speed */}
        <div className="daylight-card p-6">
          <h2 className="mb-3 text-base font-semibold">Fraud Rate (%) by Travel Speed (km/h)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={speedRate}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E0D8" opacity={0.45} vertical={false} />
                <XAxis dataKey="speed_bin" axisLine={false} tickLine={false} />
                <YAxis unit="%" axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ borderRadius: 14, border: "1px solid #EAE6DF", backgroundColor: "#FCFBF8" }}
                  formatter={(v: number) => `${v.toFixed(2)}%`}
                />
                <Bar dataKey="fraud_rate_pct" fill="#F6DF87" name="Fraud Rate (%)" radius={[10, 10, 10, 10]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* 5. P(Fraud | Evidence) */}
      {highRiskExample && (
        <div className="daylight-card p-6">
          <h2 className="mb-1 text-base font-semibold">
            P(Fraud | Evidence) — Combining Weak Signals Into Strong Posterior Confidence
          </h2>
          <p className="mb-4 text-xs text-[#656D85]">
            Example transaction: Hour 02:00, Amount ₹15,000 (&gt;10k bin), Speed 1,100 km/h (&gt;900 bin)
          </p>
          <ContributionBars
            priorFraud={highRiskExample.prior_fraud}
            pTime={highRiskExample.p_time}
            pAmount={highRiskExample.p_amount}
            pLocation={highRiskExample.p_location}
            pJoint={highRiskExample.p_joint}
          />
        </div>
      )}
    </div>
  );
};
