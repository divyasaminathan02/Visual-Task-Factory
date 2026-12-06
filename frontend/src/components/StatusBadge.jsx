import React from "react";

const STYLES = {
  easy: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  medium: "bg-blue-500/15 text-blue-300 border-blue-500/30",
  hard: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  adversarial: "bg-red-500/15 text-red-300 border-red-500/30",
  completed: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  running: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  failed: "bg-red-500/15 text-red-300 border-red-500/30",
  interrupted: "bg-orange-500/15 text-orange-300 border-orange-500/30",
  mock: "bg-purple-500/15 text-purple-300 border-purple-500/30",
  real: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  valid: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  invalid: "bg-red-500/15 text-red-300 border-red-500/30",
};

export default function StatusBadge({ value, label }) {
  const key = String(value || "").toLowerCase();
  const cls = STYLES[key] || "bg-charcoal-700 text-gray-300 border-charcoal-600";
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-mono border ${cls}`}
    >
      {label || value}
    </span>
  );
}
