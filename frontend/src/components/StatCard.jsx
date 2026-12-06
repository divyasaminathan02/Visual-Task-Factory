import React from "react";

export default function StatCard({ label, value, subtext, accent = "default" }) {
  const accentClasses = {
    default: "border-charcoal-700",
    amber: "border-amber-500/30",
    emerald: "border-emerald-500/30",
    red: "border-red-500/30",
  };

  return (
    <div
      className={`bg-charcoal-800 border ${
        accentClasses[accent] || accentClasses.default
      } rounded-xl p-4`}
    >
      <p className="text-xs uppercase tracking-wider text-gray-400">{label}</p>
      <p className="text-2xl font-semibold font-mono text-gray-100 mt-1.5">{value}</p>
      {subtext && <p className="text-xs text-gray-400 mt-1">{subtext}</p>}
    </div>
  );
}
