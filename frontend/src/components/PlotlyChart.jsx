import React, { Suspense, lazy } from "react";

const LazyPlotlyInner = lazy(() => import("./PlotlyInner"));

export default function PlotlyChart(props) {
  return (
    <Suspense
      fallback={
        <div className="flex items-center justify-center h-[280px] text-xs font-mono text-gray-500 bg-charcoal-900/60 rounded-lg border border-charcoal-700/60">
          Loading interactive chart...
        </div>
      }
    >
      <LazyPlotlyInner {...props} />
    </Suspense>
  );
}
