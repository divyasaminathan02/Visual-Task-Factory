import React, { useEffect, useState } from "react";
import { apiClient } from "../api/client";
import StatCard from "../components/StatCard";
import StatusBadge from "../components/StatusBadge";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBanner";

export default function OverviewPage({ onNavigate, onSelectBatch, onSelectRun }) {
  const [statusData, setStatusData] = useState(null);
  const [mutMetrics, setMutMetrics] = useState(null);
  const [harborStatus, setHarborStatus] = useState(null);
  const [batches, setBatches] = useState([]);
  const [runs, setRuns] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [sys, bRes, rRes, mRes, hRes] = await Promise.all([
        apiClient.getSystemStatus(),
        apiClient.listBatches(5, 0),
        apiClient.listEvalRuns(null, 5, 0),
        apiClient.getValidationMutationMetrics().catch(() => null),
        apiClient.getHarborStatus().catch(() => null),
      ]);
      setStatusData(sys);
      setBatches(bRes.items || []);
      setRuns(rRes.items || []);
      setMutMetrics(mRes);
      setHarborStatus(hRes);
    } catch (err) {
      setError(err.message || "Failed to load overview metrics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading) return <LoadingState message="Loading benchmark overview..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  const counts = statusData?.counts || {};

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-gray-100">Benchmark Overview</h2>
        <p className="text-sm text-gray-400 mt-1">
          Real-time synthesis, OpenCV validation, and multimodal evaluation telemetry.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <StatCard label="Generated Batches" value={counts.batches ?? "—"} accent="amber" />
        <StatCard label="Validated Tasks" value={counts.valid_tasks ?? "—"} accent="emerald" />
        <StatCard label="Rejected Tasks" value={counts.rejected_tasks ?? "—"} accent="red" />
        <StatCard label="Evaluation Runs" value={counts.eval_runs ?? "—"} />
        <StatCard label="Total Predictions" value={counts.predictions ?? "—"} />
      </div>

      {harborStatus && (
        <div className="bg-charcoal-800 border border-charcoal-700 rounded-xl p-4 space-y-3">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-gray-200">
              Harbor v{harborStatus.harbor_version} Track 2 Task Factory & Upstream Baseline
            </h3>
            <span className="text-xs font-mono text-gray-400">
              {harborStatus.upstream_repository} @{" "}
              {harborStatus.upstream_baseline_sha
                ? harborStatus.upstream_baseline_sha.slice(0, 12)
                : "N/A"}
            </span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono">
            <div className="bg-charcoal-900 p-3 rounded-lg border border-charcoal-700">
              <span className="text-gray-400 block">Harbor Packages</span>
              <span className="text-lg text-amber-400 font-semibold">
                {harborStatus.passed_packages}/{harborStatus.total_packages}
              </span>
            </div>
            <div className="bg-charcoal-900 p-3 rounded-lg border border-charcoal-700">
              <span className="text-gray-400 block">Oracle Pass</span>
              <span className="text-lg text-emerald-400 font-semibold">
                {harborStatus.oracle_pass_count}/{harborStatus.total_packages}
              </span>
            </div>
            <div className="bg-charcoal-900 p-3 rounded-lg border border-charcoal-700">
              <span className="text-gray-400 block">Negative Reject</span>
              <span className="text-lg text-emerald-400 font-semibold">
                {harborStatus.negative_reject_count}/{harborStatus.total_packages}
              </span>
            </div>
            <div className="bg-charcoal-900 p-3 rounded-lg border border-charcoal-700">
              <span className="text-gray-400 block">Docker Daemon</span>
              <span
                className={`text-sm font-semibold ${
                  harborStatus.docker_daemon_available ? "text-emerald-400" : "text-amber-400"
                }`}
              >
                {harborStatus.docker_daemon_available ? "Running" : "Stopped / Blocked"}
              </span>
            </div>
          </div>
        </div>
      )}

      {mutMetrics && (
        <div className="bg-charcoal-800 border border-charcoal-700 rounded-xl p-4 space-y-3">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-gray-200">
              Visual Perturbation & Validator Reliability (CV + OCR)
            </h3>
            <span className="text-xs font-mono text-gray-400">
              {mutMetrics.detected_mutations}/{mutMetrics.total_mutations} perturbations detected •{" "}
              {mutMetrics.clean_passed}/{mutMetrics.clean_total} clean passed
            </span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs font-mono">
            <div className="bg-charcoal-900 p-3 rounded-lg border border-charcoal-700">
              <span className="text-gray-400 block">Precision</span>
              <span className="text-lg text-emerald-400 font-semibold">
                {(mutMetrics.precision * 100).toFixed(1)}%
              </span>
            </div>
            <div className="bg-charcoal-900 p-3 rounded-lg border border-charcoal-700">
              <span className="text-gray-400 block">Recall / Detection</span>
              <span className="text-lg text-amber-400 font-semibold">
                {(mutMetrics.recall * 100).toFixed(1)}%
              </span>
            </div>
            <div className="bg-charcoal-900 p-3 rounded-lg border border-charcoal-700">
              <span className="text-gray-400 block">F1 Score</span>
              <span className="text-lg text-emerald-400 font-semibold">
                {((mutMetrics.f1_score ?? mutMetrics.recall) * 100).toFixed(1)}%
              </span>
            </div>
            <div className="bg-charcoal-900 p-3 rounded-lg border border-charcoal-700">
              <span className="text-gray-400 block">False Acceptance (FAR)</span>
              <span className="text-lg text-gray-200 font-semibold">
                {(mutMetrics.false_acceptance_rate * 100).toFixed(1)}%
              </span>
            </div>
            <div className="bg-charcoal-900 p-3 rounded-lg border border-charcoal-700">
              <span className="text-gray-400 block">False Rejection (FRR)</span>
              <span className="text-lg text-emerald-400 font-semibold">
                {(mutMetrics.false_rejection_rate * 100).toFixed(1)}%
              </span>
            </div>
            <div className="bg-charcoal-900 p-3 rounded-lg border border-charcoal-700">
              <span className="text-gray-400 block">OCR Needs Review</span>
              <span className="text-lg text-sky-400 font-semibold">
                {((mutMetrics.needs_review_rate ?? 0) * 100).toFixed(1)}%
              </span>
            </div>
          </div>
          {mutMetrics.by_family && Object.keys(mutMetrics.by_family).length > 0 && (
            <div className="flex flex-wrap gap-2 pt-1">
              {Object.entries(mutMetrics.by_family).map(([fam, stats]) => (
                <span
                  key={fam}
                  className="px-2 py-1 rounded bg-charcoal-900 border border-charcoal-700 text-[11px] font-mono text-gray-300"
                >
                  {fam}: {stats.detected}/{stats.total}
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="bg-charcoal-800 border border-charcoal-700 rounded-xl p-4">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-gray-200">Recent Batches</h3>
            <button
              type="button"
              onClick={() => onNavigate("dataset")}
              className="text-xs text-amber-400 hover:text-amber-300"
            >
              Open Explorer →
            </button>
          </div>
          {batches.length === 0 ? (
            <EmptyState
              title="No batches generated yet"
              description="Generate a synthetic industrial panel batch in Dataset Explorer."
              action={
                <button
                  type="button"
                  onClick={() => onNavigate("dataset")}
                  className="px-3 py-1.5 rounded-lg bg-amber-500 text-charcoal-950 text-xs font-semibold"
                >
                  Generate First Batch
                </button>
              }
            />
          ) : (
            <div className="space-y-2">
              {batches.map((b) => (
                <div
                  key={b.id}
                  onClick={() => {
                    onSelectBatch(b.id);
                    onNavigate("dataset");
                  }}
                  className="flex items-center justify-between p-3 rounded-lg bg-charcoal-900/70 hover:bg-charcoal-700/50 border border-charcoal-700 cursor-pointer transition-colors"
                >
                  <div>
                    <p className="text-sm font-medium text-gray-100">{b.name}</p>
                    <p className="text-xs font-mono text-gray-400">
                      {b.id} • seed {b.seed}
                    </p>
                  </div>
                  <div className="text-right font-mono text-xs">
                    <span className="text-emerald-400">{b.total_valid}</span>
                    <span className="text-gray-500"> / {b.total_requested} valid</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="bg-charcoal-800 border border-charcoal-700 rounded-xl p-4">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-gray-200">Recent Evaluation Runs</h3>
            <button
              type="button"
              onClick={() => onNavigate("evaluations")}
              className="text-xs text-amber-400 hover:text-amber-300"
            >
              Launch Run →
            </button>
          </div>
          {runs.length === 0 ? (
            <EmptyState
              title="No evaluation runs recorded"
              description="Run a mock or live VLM evaluation against a validated batch."
            />
          ) : (
            <div className="space-y-2">
              {runs.map((r) => (
                <div
                  key={r.id}
                  onClick={() => {
                    onSelectRun(r.id);
                    onNavigate("metrics");
                  }}
                  className="flex items-center justify-between p-3 rounded-lg bg-charcoal-900/70 hover:bg-charcoal-700/50 border border-charcoal-700 cursor-pointer transition-colors"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <p className="text-sm font-medium text-gray-100">{r.model_name}</p>
                      <StatusBadge
                        value={r.adapter_type === "mock" ? "mock" : "real"}
                        label={r.adapter_type === "mock" ? "Mock" : r.adapter_type}
                      />
                    </div>
                    <p className="text-xs font-mono text-gray-400 mt-0.5">
                      {r.id} • {r.completed_tasks}/{r.total_valid_tasks} tasks
                    </p>
                  </div>
                  <StatusBadge value={r.status} />
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
