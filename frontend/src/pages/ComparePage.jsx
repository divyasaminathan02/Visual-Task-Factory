import React, { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { apiClient } from "../api/client";
import PlotlyChart from "../components/PlotlyChart";
import StatusBadge from "../components/StatusBadge";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBanner";

const COLORS = ["#F59E0B", "#3B82F6", "#10B981", "#EC4899", "#8B5CF6"];

export default function ComparePage({ selectedBatchId, onSelectBatch }) {
  const [batches, setBatches] = useState([]);
  const [comparison, setComparison] = useState(null);
  const [exportMsg, setExportMsg] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    apiClient
      .listBatches(50, 0)
      .then((res) => {
        const items = res.items || [];
        setBatches(items);
        if (!selectedBatchId && items.length > 0) {
          onSelectBatch(items[0].id);
        }
      })
      .catch((err) => setError(err.message));
  }, []);

  const loadComparison = async (batchId) => {
    if (!batchId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.getBatchComparison(batchId);
      setComparison(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadComparison(selectedBatchId);
  }, [selectedBatchId]);

  const reports = comparison?.reports || [];
  const allCategories = Array.from(
    new Set(reports.flatMap((r) => Object.keys(r.accuracy_by_category || {})))
  ).sort();

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-gray-100">Model Comparison</h2>
          <p className="text-sm text-gray-400 mt-1">
            Side-by-side leaderboard and Plotly capability breakdown on identical validated tasks.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {selectedBatchId && (
            <button
              type="button"
              onClick={async () => {
                setExportMsg(null);
                try {
                  const res = await apiClient.exportBatch(selectedBatchId);
                  setExportMsg(`Exported to ${res.bundle_path}`);
                } catch (err) {
                  setError(err.message);
                }
              }}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-charcoal-800 hover:bg-charcoal-700 border border-charcoal-700 text-xs text-amber-400"
            >
              <Download className="w-3.5 h-3.5" />
              Export Report
            </button>
          )}
          <select
            value={selectedBatchId || ""}
            onChange={(e) => onSelectBatch(e.target.value)}
            aria-label="Comparison Batch"
            className="bg-charcoal-800 border border-charcoal-700 rounded-lg px-3 py-2 text-sm text-gray-100"
          >
            <option value="" disabled>
              Select batch...
            </option>
            {batches.map((b) => (
              <option key={b.id} value={b.id}>
                {b.name} ({b.id})
              </option>
            ))}
          </select>
        </div>
      </div>

      {exportMsg && (
        <div className="px-4 py-2.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-xs font-mono text-emerald-300">
          {exportMsg}
        </div>
      )}

      {loading && <LoadingState message="Loading model comparison..." />}
      {error && <ErrorState message={error} onRetry={() => loadComparison(selectedBatchId)} />}

      {!loading && !error && reports.length === 0 && (
        <EmptyState
          title="No completed evaluations for this batch"
          description="Evaluate at least one model on this batch in the Evaluations tab to populate the leaderboard."
        />
      )}

      {!loading && !error && reports.length > 0 && (
        <>
          <div className="bg-charcoal-800 border border-charcoal-700 rounded-xl overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-charcoal-900 text-xs uppercase text-gray-400 border-b border-charcoal-700">
                <tr>
                  <th className="px-4 py-3">Model</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Overall Acc</th>
                  <th className="px-4 py-3">Scored Acc</th>
                  <th className="px-4 py-3">Numeric MAE</th>
                  <th className="px-4 py-3">MP Distinction</th>
                  <th className="px-4 py-3">Mean Latency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-charcoal-700/70 font-mono text-xs">
                {reports.map((r) => (
                  <tr key={r.run_id} className="hover:bg-charcoal-700/30">
                    <td className="px-4 py-3 font-sans font-medium text-gray-100">
                      {r.model_name}
                      <span className="block font-mono text-[11px] text-gray-500">{r.run_id}</span>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge
                        value={r.is_mock ? "mock" : "real"}
                        label={r.is_mock ? "Mock" : r.provider}
                      />
                    </td>
                    <td className="px-4 py-3 text-amber-400 font-semibold">
                      {(r.overall_accuracy * 100).toFixed(1)}%
                    </td>
                    <td className="px-4 py-3 text-emerald-400">
                      {r.scored_accuracy != null ? `${(r.scored_accuracy * 100).toFixed(1)}%` : "N/A"}
                    </td>
                    <td className="px-4 py-3 text-gray-200">
                      {r.numeric_mae != null ? r.numeric_mae.toFixed(2) : "N/A"}
                    </td>
                    <td className="px-4 py-3 text-gray-200">
                      {r.minimal_pair_metrics
                        ? `${(r.minimal_pair_metrics.distinguished_rate * 100).toFixed(1)}%`
                        : "N/A"}
                    </td>
                    <td className="px-4 py-3 text-gray-300">{r.mean_latency_ms.toFixed(1)} ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="bg-charcoal-800 border border-charcoal-700 rounded-xl p-4">
            <h3 className="text-sm font-semibold text-gray-200 mb-2">
              Category-Wise Accuracy Comparison
            </h3>
            <PlotlyChart
              data={reports.map((r, idx) => ({
                type: "bar",
                name: `${r.model_name} (${r.run_id})`,
                x: allCategories,
                y: allCategories.map((c) => {
                  const m = r.accuracy_by_category?.[c];
                  return m ? +(m.accuracy * 100).toFixed(1) : null;
                }),
                marker: { color: COLORS[idx % COLORS.length] },
              }))}
              layout={{
                barmode: "group",
                yaxis: { title: "Accuracy (%)", range: [0, 105] },
                xaxis: { tickangle: -20 },
                margin: { l: 50, r: 20, t: 30, b: 100 },
                legend: { orientation: "h", y: 1.15 },
              }}
              style={{ width: "100%", height: "380px" }}
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-charcoal-800 border border-charcoal-700 rounded-xl p-4">
              <h3 className="text-sm font-semibold text-gray-200 mb-2">
                Mean Latency Comparison (ms)
              </h3>
              <PlotlyChart
                data={[
                  {
                    type: "bar",
                    x: reports.map((r) => `${r.model_name} (${r.run_id.slice(0, 10)})`),
                    y: reports.map((r) => +r.mean_latency_ms.toFixed(1)),
                    marker: { color: "#3B82F6" },
                  },
                ]}
                layout={{
                  yaxis: { title: "Latency (ms)" },
                  margin: { l: 55, r: 15, t: 20, b: 80 },
                }}
              />
            </div>

            <div className="bg-charcoal-800 border border-charcoal-700 rounded-xl p-4">
              <h3 className="text-sm font-semibold text-gray-200 mb-2">
                Total Token Usage Comparison
              </h3>
              <PlotlyChart
                data={[
                  {
                    type: "bar",
                    x: reports.map((r) => `${r.model_name} (${r.run_id.slice(0, 10)})`),
                    y: reports.map((r) => r.total_tokens),
                    marker: { color: "#10B981" },
                  },
                ]}
                layout={{
                  yaxis: { title: "Total Tokens" },
                  margin: { l: 55, r: 15, t: 20, b: 80 },
                }}
              />
            </div>
          </div>
        </>
      )}
    </div>
  );
}
