import React, { useEffect, useState } from "react";
import { apiClient } from "../api/client";
import PlotlyChart from "../components/PlotlyChart";
import StatCard from "../components/StatCard";
import StatusBadge from "../components/StatusBadge";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBanner";

function fmtPct(v) {
  return v == null ? "N/A" : `${(v * 100).toFixed(1)}%`;
}

function fmtNum(v, suffix = "") {
  return v == null ? "N/A" : `${Number(v).toFixed(2)}${suffix}`;
}

export default function MetricsPage({ selectedRunId, onSelectRun }) {
  const [runs, setRuns] = useState([]);
  const [metrics, setMetrics] = useState(null);
  const [predictions, setPredictions] = useState([]);
  const [totalPreds, setTotalPreds] = useState(0);
  const [predOffset, setPredOffset] = useState(0);
  const predLimit = 20;

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    apiClient
      .listEvalRuns(null, 50, 0)
      .then((res) => {
        const items = res.items || [];
        setRuns(items);
        if (!selectedRunId && items.length > 0) {
          onSelectRun(items[0].id);
        }
      })
      .catch((err) => setError(err.message));
  }, []);

  const loadRunDetails = async (runId, offset = 0) => {
    if (!runId) return;
    setLoading(true);
    setError(null);
    try {
      const [m, p] = await Promise.all([
        apiClient.getEvalMetrics(runId),
        apiClient.getEvalPredictions(runId, predLimit, offset),
      ]);
      setMetrics(m);
      setPredictions(p.items || []);
      setTotalPreds(p.total || 0);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setPredOffset(0);
    loadRunDetails(selectedRunId, 0);
  }, [selectedRunId]);

  if (!selectedRunId && runs.length === 0 && !error) {
    return (
      <EmptyState
        title="No evaluation metrics available"
        description="Run an evaluation in the Evaluations tab to inspect accuracy, MAE, confusion matrices, and failure cases."
      />
    );
  }

  const catEntries = Object.entries(metrics?.accuracy_by_category || {});
  const diffEntries = Object.entries(metrics?.accuracy_by_difficulty || {});
  const trapEntries = Object.entries(metrics?.accuracy_by_trap || {});
  const cmEntries = Object.entries(metrics?.confusion_matrices || {});
  const numericErrors = predictions
    .map((p) => p.numeric_error)
    .filter((v) => v != null && !Number.isNaN(v));

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-gray-100">Metrics & Run Details</h2>
          <p className="text-sm text-gray-400 mt-1">
            Stratified accuracy, numeric error, minimal-pair distinction, and prediction audit.
          </p>
        </div>

        <select
          value={selectedRunId || ""}
          onChange={(e) => onSelectRun(e.target.value)}
          aria-label="Select Evaluation Run"
          className="bg-charcoal-800 border border-charcoal-700 rounded-lg px-3 py-2 text-sm text-gray-100 font-mono"
        >
          <option value="" disabled>
            Select run...
          </option>
          {runs.map((r) => (
            <option key={r.id} value={r.id}>
              {r.model_name} ({r.id})
            </option>
          ))}
        </select>
      </div>

      {loading && <LoadingState message="Loading run metrics and predictions..." />}
      {error && <ErrorState message={error} onRetry={() => loadRunDetails(selectedRunId, predOffset)} />}

      {!loading && !error && metrics && (
        <>
          <div className="flex items-center gap-2 flex-wrap text-xs font-mono text-gray-400">
            <StatusBadge
              value={metrics.is_mock ? "mock" : "real"}
              label={metrics.is_mock ? "Mock Evaluation" : `Real Model (${metrics.provider})`}
            />
            <span>Dataset Hash: {metrics.dataset_hash.slice(0, 12)}...</span>
            <span>•</span>
            <span>Errors: {metrics.error_count} ({fmtPct(metrics.error_rate)})</span>
            <span>•</span>
            <span>Unparseable: {metrics.unparseable_count} ({fmtPct(metrics.unparseable_rate)})</span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            <StatCard
              label="Overall Accuracy"
              value={fmtPct(metrics.overall_accuracy)}
              subtext={`${metrics.evaluated_tasks} / ${metrics.total_tasks} tasks`}
              accent="amber"
            />
            <StatCard
              label="Scored Accuracy"
              value={fmtPct(metrics.scored_accuracy)}
              subtext="Excluding errors & unparseable"
              accent="emerald"
            />
            <StatCard
              label="Numeric MAE / RMSE"
              value={fmtNum(metrics.numeric_mae)}
              subtext={`RMSE: ${fmtNum(metrics.numeric_rmse)}`}
            />
            <StatCard
              label="Minimal-Pair Distinction"
              value={
                metrics.minimal_pair_metrics
                  ? fmtPct(metrics.minimal_pair_metrics.distinguished_rate)
                  : "N/A"
              }
              subtext={
                metrics.minimal_pair_metrics
                  ? `${metrics.minimal_pair_metrics.distinguished_count} / ${metrics.minimal_pair_metrics.completed_pairs} pairs`
                  : "No pairs in batch"
              }
            />
            <StatCard
              label="Mean Latency"
              value={fmtNum(metrics.mean_latency_ms, " ms")}
              subtext={`Tokens: ${metrics.total_tokens}`}
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-charcoal-800 border border-charcoal-700 rounded-xl p-4">
              <h3 className="text-sm font-semibold text-gray-200 mb-2">
                Accuracy by Question Category (with sample sizes)
              </h3>
              {catEntries.length === 0 ? (
                <EmptyState title="No category data" />
              ) : (
                <PlotlyChart
                  data={[
                    {
                      type: "bar",
                      x: catEntries.map(([k]) => k),
                      y: catEntries.map(([, v]) => +(v.accuracy * 100).toFixed(1)),
                      text: catEntries.map(([, v]) => `n=${v.total}`),
                      textposition: "auto",
                      marker: { color: "#F59E0B" },
                    },
                  ]}
                  layout={{
                    yaxis: { title: "Accuracy (%)", range: [0, 105] },
                    xaxis: { tickangle: -25 },
                    margin: { l: 50, r: 15, t: 20, b: 100 },
                  }}
                />
              )}
            </div>

            <div className="bg-charcoal-800 border border-charcoal-700 rounded-xl p-4">
              <h3 className="text-sm font-semibold text-gray-200 mb-2">
                Accuracy by Difficulty Level (with sample sizes)
              </h3>
              {diffEntries.length === 0 ? (
                <EmptyState title="No difficulty data" />
              ) : (
                <PlotlyChart
                  data={[
                    {
                      type: "bar",
                      x: diffEntries.map(([k]) => k),
                      y: diffEntries.map(([, v]) => +(v.accuracy * 100).toFixed(1)),
                      text: diffEntries.map(([, v]) => `n=${v.total}`),
                      textposition: "auto",
                      marker: { color: "#3B82F6" },
                    },
                  ]}
                  layout={{
                    yaxis: { title: "Accuracy (%)", range: [0, 105] },
                    margin: { l: 50, r: 15, t: 20, b: 50 },
                  }}
                />
              )}
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-charcoal-800 border border-charcoal-700 rounded-xl p-4">
              <h3 className="text-sm font-semibold text-gray-200 mb-2">
                Adversarial & Trap Robustness (with sample sizes)
              </h3>
              {trapEntries.length === 0 ? (
                <EmptyState title="No trap breakdown available" />
              ) : (
                <PlotlyChart
                  data={[
                    {
                      type: "bar",
                      x: trapEntries.map(([k]) => k),
                      y: trapEntries.map(([, v]) => +(v.accuracy * 100).toFixed(1)),
                      text: trapEntries.map(([, v]) => `n=${v.total}`),
                      textposition: "auto",
                      marker: { color: "#EF4444" },
                    },
                  ]}
                  layout={{
                    yaxis: { title: "Accuracy (%)", range: [0, 105] },
                    margin: { l: 50, r: 15, t: 20, b: 60 },
                  }}
                />
              )}
            </div>

            <div className="bg-charcoal-800 border border-charcoal-700 rounded-xl p-4">
              <h3 className="text-sm font-semibold text-gray-200 mb-2">
                Numeric Error Distribution
              </h3>
              {numericErrors.length === 0 ? (
                <EmptyState title="No numeric predictions in current page" />
              ) : (
                <PlotlyChart
                  data={[
                    {
                      type: "histogram",
                      x: numericErrors,
                      marker: { color: "#10B981" },
                    },
                  ]}
                  layout={{
                    xaxis: { title: "Absolute Numeric Error" },
                    yaxis: { title: "Count" },
                    margin: { l: 50, r: 15, t: 20, b: 50 },
                  }}
                />
              )}
            </div>
          </div>

          {cmEntries.length > 0 && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {cmEntries.map(([cmName, cm]) => {
                const expectedLabels = Object.keys(cm.matrix);
                const z = expectedLabels.map((exp) => cm.labels.map((pred) => cm.matrix[exp][pred] || 0));
                return (
                  <div
                    key={cmName}
                    className="bg-charcoal-800 border border-charcoal-700 rounded-xl p-4"
                  >
                    <h3 className="text-sm font-semibold text-gray-200 mb-2">
                      Confusion Matrix: {cmName}
                    </h3>
                    <PlotlyChart
                      data={[
                        {
                          type: "heatmap",
                          x: cm.labels,
                          y: expectedLabels,
                          z,
                          colorscale: "YlOrRd",
                          showscale: true,
                        },
                      ]}
                      layout={{
                        xaxis: { title: "Predicted (incl. __UNKNOWN__)" },
                        yaxis: { title: "Expected", autorange: "reversed" },
                        margin: { l: 75, r: 20, t: 20, b: 60 },
                      }}
                      style={{ width: "100%", height: "280px" }}
                    />
                  </div>
                );
              })}
            </div>
          )}

          {/* Predictions & Failure Audit Table */}
          <div className="bg-charcoal-800 border border-charcoal-700 rounded-xl p-4 space-y-3">
            <h3 className="text-sm font-semibold text-gray-200">
              Predictions & Failure Analysis ({totalPreds} records)
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-charcoal-900 uppercase text-gray-400 border-b border-charcoal-700">
                  <tr>
                    <th className="px-3 py-2.5">Task ID</th>
                    <th className="px-3 py-2.5">Raw Response</th>
                    <th className="px-3 py-2.5">Parsed</th>
                    <th className="px-3 py-2.5">Status</th>
                    <th className="px-3 py-2.5">Correct</th>
                    <th className="px-3 py-2.5">Num Error</th>
                    <th className="px-3 py-2.5">Latency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-charcoal-700/70 font-mono">
                  {predictions.map((p) => (
                    <tr key={p.id} className="hover:bg-charcoal-700/30">
                      <td className="px-3 py-2 text-gray-200">{p.task_id}</td>
                      <td className="px-3 py-2 text-gray-300 max-w-xs truncate">
                        {p.error_message ? (
                          <span className="text-red-400">{p.error_message}</span>
                        ) : (
                          p.raw_response ?? "—"
                        )}
                      </td>
                      <td className="px-3 py-2 text-gray-200">{p.parsed_answer ?? "—"}</td>
                      <td className="px-3 py-2 text-gray-400">{p.parse_status ?? p.error_type ?? "—"}</td>
                      <td className="px-3 py-2">
                        <StatusBadge
                          value={p.is_correct ? "completed" : "failed"}
                          label={p.is_correct ? "Correct" : "Incorrect"}
                        />
                      </td>
                      <td className="px-3 py-2 text-gray-300">
                        {p.numeric_error != null ? p.numeric_error.toFixed(2) : "—"}
                      </td>
                      <td className="px-3 py-2 text-gray-400">{p.latency_ms.toFixed(1)} ms</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {totalPreds > predLimit && (
              <div className="flex justify-end gap-2 text-xs">
                <button
                  type="button"
                  disabled={predOffset === 0}
                  onClick={() => {
                    const next = Math.max(0, predOffset - predLimit);
                    setPredOffset(next);
                    loadRunDetails(selectedRunId, next);
                  }}
                  className="px-3 py-1 rounded bg-charcoal-700 disabled:opacity-40"
                >
                  Prev
                </button>
                <button
                  type="button"
                  disabled={predOffset + predLimit >= totalPreds}
                  onClick={() => {
                    const next = predOffset + predLimit;
                    setPredOffset(next);
                    loadRunDetails(selectedRunId, next);
                  }}
                  className="px-3 py-1 rounded bg-charcoal-700 disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
