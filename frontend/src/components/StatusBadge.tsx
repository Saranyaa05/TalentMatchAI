import React from "react";

const VARIANT_MAP: Record<string, string> = {
  Shortlist: "bg-emerald-50 text-emerald-700 border-emerald-200",
  Direct: "bg-emerald-50 text-emerald-700 border-emerald-200",
  ANALYSED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  EXTRACTED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  READY: "bg-emerald-50 text-emerald-700 border-emerald-200",
  Complete: "bg-emerald-50 text-emerald-700 border-emerald-200",
  High: "bg-emerald-50 text-emerald-700 border-emerald-200",
  "PROJECT VERIFICATION": "bg-emerald-50 text-emerald-700 border-emerald-200",

  "Human Review": "bg-amber-50 text-amber-800 border-amber-200",
  Partial: "bg-amber-50 text-amber-800 border-amber-200",
  Unclear: "bg-amber-50 text-amber-800 border-amber-200",
  "Needs Review": "bg-amber-50 text-amber-800 border-amber-200",
  Medium: "bg-amber-50 text-amber-800 border-amber-200",
  "MISSING SKILL": "bg-amber-50 text-amber-800 border-amber-200",
  "UNCLEAR CLAIM": "bg-amber-50 text-amber-800 border-amber-200",

  Reject: "bg-red-50 text-red-700 border-red-200",
  Missing: "bg-red-50 text-red-700 border-red-200",
  FAILED: "bg-red-50 text-red-700 border-red-200",
  Low: "bg-red-50 text-red-700 border-red-200",

  PROCESSING: "bg-blue-50 text-blue-700 border-blue-200",
  Processing: "bg-blue-50 text-blue-700 border-blue-200",
  TECHNICAL: "bg-blue-50 text-blue-700 border-blue-200",
  REQUIRED: "bg-blue-50 text-blue-700 border-blue-200",

  Hold: "bg-slate-100 text-slate-700 border-slate-200",
  DRAFT: "bg-slate-100 text-slate-600 border-slate-200",
  PREFERRED: "bg-slate-100 text-slate-700 border-slate-200",
};

interface StatusBadgeProps {
  label: string;
  size?: "sm" | "md";
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ label, size = "sm" }) => {
  const cls = VARIANT_MAP[label] || "bg-slate-100 text-slate-700 border-slate-200";
  return (
    <span
      className={`inline-flex items-center rounded-md border font-medium whitespace-nowrap ${cls} ${
        size === "sm" ? "px-2 py-0.5 text-[11px]" : "px-2.5 py-1 text-xs"
      }`}
    >
      {label}
    </span>
  );
};
