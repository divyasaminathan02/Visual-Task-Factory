import React from "react";
import {
  LayoutDashboard,
  Images,
  PlayCircle,
  BarChart3,
  GitCompare,
  Cpu,
} from "lucide-react";

const NAV_ITEMS = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "dataset", label: "Dataset Explorer", icon: Images },
  { id: "evaluations", label: "Evaluations", icon: PlayCircle },
  { id: "metrics", label: "Metrics & Run Details", icon: BarChart3 },
  { id: "compare", label: "Model Comparison", icon: GitCompare },
];

export default function Sidebar({ activePage, onNavigate, health }) {
  const isHealthy = health?.status === "ok" && health?.db_ok;

  return (
    <aside className="w-full md:w-64 bg-charcoal-950 border-b md:border-b-0 md:border-r border-charcoal-700 flex flex-col shrink-0">
      <div className="px-5 py-4 border-b border-charcoal-700 flex items-center gap-3">
        <div className="p-2 rounded-lg bg-amber-500/15 border border-amber-500/30 text-amber-400">
          <Cpu className="w-5 h-5" />
        </div>
        <div>
          <h1 className="text-sm font-semibold tracking-wide text-gray-100">
            IndustrialVisionBench
          </h1>
          <p className="text-[11px] text-gray-400 font-mono">Track 2 • Visual Task Factory</p>
        </div>
      </div>

      <nav className="flex md:flex-col gap-1 p-3 overflow-x-auto" aria-label="Main Navigation">
        {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
          const active = activePage === id;
          return (
            <button
              key={id}
              type="button"
              onClick={() => onNavigate(id)}
              aria-current={active ? "page" : undefined}
              className={`flex items-center gap-2.5 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors whitespace-nowrap ${
                active
                  ? "bg-amber-500/15 text-amber-400 border border-amber-500/30"
                  : "text-gray-400 hover:text-gray-200 hover:bg-charcoal-800 border border-transparent"
              }`}
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{label}</span>
            </button>
          );
        })}
      </nav>

      <div className="mt-auto hidden md:block p-4 border-t border-charcoal-700">
        <div className="flex items-center justify-between text-xs">
          <span className="text-gray-400">Backend API</span>
          <span className="inline-flex items-center gap-1.5 font-mono">
            <span
              className={`w-2 h-2 rounded-full ${
                health == null
                  ? "bg-gray-500"
                  : isHealthy
                  ? "bg-emerald-400"
                  : "bg-red-400"
              }`}
            />
            <span className={isHealthy ? "text-emerald-400" : "text-gray-300"}>
              {health == null ? "Checking..." : isHealthy ? "Online" : "Degraded"}
            </span>
          </span>
        </div>
        {health?.version && (
          <p className="text-[11px] text-gray-500 font-mono mt-1">v{health.version}</p>
        )}
      </div>
    </aside>
  );
}
