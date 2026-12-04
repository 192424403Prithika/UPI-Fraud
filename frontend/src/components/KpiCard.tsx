import React from "react";

interface KpiCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon?: React.ReactNode;
  accent?: "default" | "danger" | "warning" | "success";
}

export const KpiCard: React.FC<KpiCardProps> = ({
  title,
  value,
  subtitle,
  icon,
  accent = "default",
}) => {
  const pillColor =
    accent === "danger"
      ? "bg-[#FCE9E7] text-[#9F2E2B] dark:bg-red-950/60 dark:text-red-300"
      : accent === "warning"
      ? "bg-[#FDF3D1] text-[#855C0E] dark:bg-amber-950/60 dark:text-amber-300"
      : accent === "success"
      ? "bg-[#E8F3EC] text-[#296344] dark:bg-emerald-950/60 dark:text-emerald-300"
      : "bg-[#EAEBFA] text-[#3F4887] dark:bg-indigo-950/60 dark:text-indigo-300";

  return (
    <div className="rounded-3xl border border-[#EAE6DF] bg-[#FCFBF8] p-5 shadow-daylight transition-transform hover:-translate-y-0.5 dark:border-slate-800 dark:bg-[#19203A]">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#656D85] dark:text-slate-400">
          {title}
        </span>
        {icon && (
          <span className={`flex h-8 w-8 items-center justify-center rounded-2xl ${pillColor}`}>
            {icon}
          </span>
        )}
      </div>
      <div className="mt-3 text-3xl font-semibold tracking-tight text-[#1D2642] dark:text-[#F4F2EC]">
        {value}
      </div>
      {subtitle && (
        <div className="mt-1.5 text-xs text-[#656D85] dark:text-slate-400">{subtitle}</div>
      )}
    </div>
  );
};
