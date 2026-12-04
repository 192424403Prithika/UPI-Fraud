import React from "react";

interface ConfusionMatrixProps {
  tn: number;
  fp: number;
  fn: number;
  tp: number;
}

export const ConfusionMatrix: React.FC<ConfusionMatrixProps> = ({ tn, fp, fn, tp }) => {
  return (
    <div className="overflow-hidden rounded-2xl border border-[#EAE6DF] dark:border-slate-800">
      <table className="w-full text-center text-sm" aria-label="Confusion matrix">
        <thead className="bg-[#F6F4EF] text-[11px] uppercase tracking-wider text-[#656D85] dark:bg-slate-800 dark:text-slate-300">
          <tr>
            <th className="p-3 text-left">Actual \ Predicted</th>
            <th className="p-3">Pred Legitimate (0)</th>
            <th className="p-3">Pred Fraud (1)</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[#EAE6DF] dark:divide-slate-800">
          <tr>
            <th className="bg-[#FCFBF8] p-3 text-left font-medium dark:bg-slate-900">
              Actual Legitimate (0)
            </th>
            <td className="bg-[#E8F3EC]/80 p-4 font-bold text-[#296344] dark:bg-emerald-950/30 dark:text-emerald-300">
              <div className="text-[11px] font-medium uppercase opacity-75">True Negative (TN)</div>
              <div className="text-xl">{tn.toLocaleString()}</div>
            </td>
            <td className="bg-[#FDF3D1]/80 p-4 font-bold text-[#855C0E] dark:bg-amber-950/30 dark:text-amber-300">
              <div className="text-[11px] font-medium uppercase opacity-75">False Positive (FP)</div>
              <div className="text-xl">{fp.toLocaleString()}</div>
            </td>
          </tr>
          <tr>
            <th className="bg-[#FCFBF8] p-3 text-left font-medium dark:bg-slate-900">
              Actual Fraud (1)
            </th>
            <td className="bg-[#FCE9E7]/80 p-4 font-bold text-[#9F2E2B] dark:bg-rose-950/30 dark:text-rose-300">
              <div className="text-[11px] font-medium uppercase opacity-75">False Negative (FN)</div>
              <div className="text-xl">{fn.toLocaleString()}</div>
            </td>
            <td className="bg-[#E8E9FB]/80 p-4 font-bold text-[#2F3A7D] dark:bg-indigo-950/30 dark:text-indigo-300">
              <div className="text-[11px] font-medium uppercase opacity-75">True Positive (TP)</div>
              <div className="text-xl">{tp.toLocaleString()}</div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  );
};
