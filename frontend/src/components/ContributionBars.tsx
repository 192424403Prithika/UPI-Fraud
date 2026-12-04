import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

interface ContributionBarsProps {
  priorFraud: number;
  pTime: number;
  pAmount: number;
  pLocation: number;
  pJoint: number;
  llrTime?: number;
  llrAmount?: number;
  llrLocation?: number;
}

export const ContributionBars: React.FC<ContributionBarsProps> = ({
  priorFraud,
  pTime,
  pAmount,
  pLocation,
  pJoint,
  llrTime,
  llrAmount,
  llrLocation,
}) => {
  const evidenceData = [
    { name: "Prior P(F)", pct: Number((priorFraud * 100).toFixed(2)) },
    { name: "Time P(F|T)", pct: Number((pTime * 100).toFixed(2)) },
    { name: "Amount P(F|A)", pct: Number((pAmount * 100).toFixed(2)) },
    { name: "Location P(F|L)", pct: Number((pLocation * 100).toFixed(2)) },
    { name: "Joint P(F|T,A,L)", pct: Number((pJoint * 100).toFixed(2)) },
  ];

  const llrData =
    llrTime !== undefined && llrAmount !== undefined && llrLocation !== undefined
      ? [
          { feature: "Time", llr: Number(llrTime.toFixed(3)) },
          { feature: "Amount", llr: Number(llrAmount.toFixed(3)) },
          { feature: "Location", llr: Number(llrLocation.toFixed(3)) },
        ]
      : null;

  return (
    <div className="space-y-5">
      <div>
        <h4 className="mb-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-[#656D85] dark:text-slate-400">
          Bayesian Evidence Progression (%)
        </h4>
        <div className="h-52 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={evidenceData} margin={{ top: 8, right: 12, left: 0, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E5E0D8" opacity={0.5} vertical={false} />
              <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#656D85" }} axisLine={false} tickLine={false} />
              <YAxis unit="%" domain={[0, 100]} tick={{ fontSize: 11, fill: "#656D85" }} axisLine={false} tickLine={false} />
              <Tooltip
                contentStyle={{ borderRadius: 16, border: "1px solid #EAE6DF", backgroundColor: "#FCFBF8" }}
                formatter={(val: number) => [`${val.toFixed(2)}%`, "P(Fraud | Evidence)"]}
              />
              <Bar dataKey="pct" radius={[10, 10, 10, 10]}>
                {evidenceData.map((entry, idx) => (
                  <Cell
                    key={entry.name}
                    fill={
                      idx === evidenceData.length - 1
                        ? "#212A4A"
                        : idx === 0
                        ? "#F6DF87"
                        : "#ABAEE8"
                    }
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {llrData && (
        <div>
          <h4 className="mb-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-[#656D85] dark:text-slate-400">
            Log-Likelihood Ratio Contributions (&gt; 0 increases fraud odds)
          </h4>
          <div className="h-36 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={llrData}
                layout="vertical"
                margin={{ top: 4, right: 16, left: 20, bottom: 4 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E0D8" opacity={0.5} horizontal={false} />
                <XAxis type="number" tick={{ fontSize: 11, fill: "#656D85" }} axisLine={false} tickLine={false} />
                <YAxis type="category" dataKey="feature" tick={{ fontSize: 11, fill: "#656D85" }} width={64} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ borderRadius: 16, border: "1px solid #EAE6DF", backgroundColor: "#FCFBF8" }}
                  formatter={(val: number) => [val.toFixed(3), "Log-Likelihood Ratio"]}
                />
                <Bar dataKey="llr" radius={[8, 8, 8, 8]}>
                  {llrData.map((item) => (
                    <Cell
                      key={item.feature}
                      fill={item.llr >= 0 ? "#D97067" : "#ABAEE8"}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  );
};
