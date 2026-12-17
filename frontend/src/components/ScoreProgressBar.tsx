import React from "react";

interface ScoreProgressBarProps {
  label: string;
  score: number;
  maxScore: number;
  formula?: string;
  colorClass?: string;
}

export const ScoreProgressBar: React.FC<ScoreProgressBarProps> = ({
  label,
  score,
  maxScore,
  formula,
  colorClass = "bg-[#2E5BFF]",
}) => {
  const pct = maxScore > 0 ? Math.min(100, Math.round((score / maxScore) * 100)) : 0;

  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between text-xs">
        <span className="font-medium text-slate-700">{label}</span>
        <span className="font-semibold text-slate-900 tabular-nums">
          {score} / {maxScore}
        </span>
      </div>
      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
        <div
          className={`h-full rounded-full transition-all duration-300 ${colorClass}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      {formula && <p className="text-[11px] text-slate-500 leading-snug">{formula}</p>}
    </div>
  );
};
