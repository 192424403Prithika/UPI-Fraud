import React from "react";
import { AlertTriangle, CheckCircle2, ShieldAlert } from "lucide-react";
import type { RiskClass } from "../types";

interface RiskBadgeProps {
  riskClass: RiskClass | string;
  score?: number;
}

export const RiskBadge: React.FC<RiskBadgeProps> = ({ riskClass, score }) => {
  if (riskClass === "Potentially Fraudulent") {
    return (
      <span
        aria-label={`Risk level: Potentially Fraudulent${score !== undefined ? `, score ${score}` : ""}`}
        className="inline-flex items-center gap-1.5 rounded-full bg-[#FCE9E7] px-3 py-1 text-[11px] font-semibold text-[#9F2E2B] ring-1 ring-inset ring-[#F3C5C0] dark:bg-red-950/60 dark:text-red-300 dark:ring-red-400/30"
      >
        <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>Potentially Fraudulent</span>
      </span>
    );
  }
  if (riskClass === "Suspicious") {
    return (
      <span
        aria-label={`Risk level: Suspicious${score !== undefined ? `, score ${score}` : ""}`}
        className="inline-flex items-center gap-1.5 rounded-full bg-[#FDF3D1] px-3 py-1 text-[11px] font-semibold text-[#855C0E] ring-1 ring-inset ring-[#F5DF96] dark:bg-amber-950/60 dark:text-amber-300 dark:ring-amber-400/30"
      >
        <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>Suspicious</span>
      </span>
    );
  }
  return (
    <span
      aria-label={`Risk level: Normal${score !== undefined ? `, score ${score}` : ""}`}
      className="inline-flex items-center gap-1.5 rounded-full bg-[#E8F3EC] px-3 py-1 text-[11px] font-semibold text-[#296344] ring-1 ring-inset ring-[#C8E4D3] dark:bg-emerald-950/60 dark:text-emerald-300 dark:ring-emerald-400/30"
    >
      <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>Normal</span>
    </span>
  );
};
