import React, { useEffect, useState } from "react";
import { Download, Plus, RefreshCw } from "lucide-react";
import { apiClient } from "../api/client";
import StatusBadge from "../components/StatusBadge";
import TaskModal from "../components/TaskModal";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBanner";

const DIFFICULTIES = ["", "easy", "medium", "hard", "adversarial"];
const CATEGORIES = [
  "",
  "numeric_gauge_reading",
  "tick_mark_interpretation",
  "unit_identification",
  "warning_indicator_detection",
  "spatial_relationship",
  "multiple_gauge_comparison",
  "threshold_safety_zone",
  "adversarial_trap_interpretation",
];
const TRAPS = [
  "",
  "none",
  "reversed_scale",
  "distractor_needle",
  "closely_spaced_ticks",
  "similar_gauges",
  "dual_unit_scale",
  "perspective_glare",
];

export default function DatasetPage({ selectedBatchId, onSelectBatch }) {
  const [batches, setBatches] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [totalTasks, setTotalTasks] = useState(0);
  const [offset, setOffset] = useState(0);
  const limit = 12;

  const [difficulty, setDifficulty] = useState("");
  const [category, setCategory] = useState("");
  const [trapType, setTrapType] = useState("");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [activeTask, setActiveTask] = useState(null);

  // Batch generator form state
  const [genName, setGenName] = useState("Hackathon Industrial Batch");
  const [genSeed, setGenSeed] = useState(42);
  const [genPanels, setGenPanels] = useState(2);
  const [genBg, setGenBg] = useState(true);
  const [genStatus, setGenStatus] = useState(null);
  const [genError, setGenError] = useState(null);
  const [exportMsg, setExportMsg] = useState(null);

  const loadBatches = async () => {
    try {
      const res = await apiClient.listBatches(50, 0);
      setBatches(res.items || []);
      if (!selectedBatchId && res.items?.length > 0) {
        onSelectBatch(res.items[0].id);
      }
    } catch (err) {
      setError(err.message);
    }
  };

  const loadTasks = async (batchId, curOffset = offset) => {
    if (!batchId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.listBatchTasks(batchId, {
        difficulty: difficulty || undefined,
        category: category || undefined,
        trap_type: trapType || undefined,
        limit,
        offset: curOffset,
      });
      setTasks(res.items || []);
      setTotalTasks(res.total || 0);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadBatches();
  }, []);

  useEffect(() => {
    setOffset(0);
    loadTasks(selectedBatchId, 0);
  }, [selectedBatchId, difficulty, category, trapType]);

  // Poll background batch generation job if active
  useEffect(() => {
    if (!genStatus || genStatus.status !== "running") return;
    const timer = setInterval(async () => {
      try {
        const j = await apiClient.getJobStatus(genStatus.id);
        setGenStatus(j);
        if (j.status !== "running") {
          clearInterval(timer);
          await loadBatches();
          if (j.result_id) onSelectBatch(j.result_id);
        }
      } catch (err) {
        clearInterval(timer);
        setGenError(err.message);
      }
    }, 600);
    return () => clearInterval(timer);
  }, [genStatus]);

  const handleGenerate = async (e) => {
    e.preventDefault();
    setGenError(null);
    setGenStatus(null);
    try {
      const res = await apiClient.generateBatch({
        name: genName,
        seed: Number(genSeed),
        num_panels: Number(genPanels),
        include_minimal_pairs: true,
        run_in_background: genBg,
      });
      if (res.job_type) {
        setGenStatus(res);
      } else {
        await loadBatches();
        onSelectBatch(res.id);
      }
    } catch (err) {
      setGenError(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-gray-100">Dataset Explorer</h2>
          <p className="text-sm text-gray-400 mt-1">
            Generate deterministic panels and inspect Phase 3-validated tasks.
          </p>
        </div>
        <div className="flex items-center gap-2 self-start">
          {selectedBatchId && (
            <button
              type="button"
              onClick={async () => {
                setExportMsg(null);
                try {
                  const res = await apiClient.exportBatch(selectedBatchId);
                  setExportMsg(`Exported to ${res.bundle_path} (${res.manifest.task_count} tasks)`);
                } catch (err) {
                  setError(err.message);
                }
              }}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-charcoal-800 hover:bg-charcoal-700 border border-charcoal-700 text-xs text-amber-400"
            >
              <Download className="w-3.5 h-3.5" />
              Export Bundle
            </button>
          )}
          <button
            type="button"
            onClick={() => {
              loadBatches();
              loadTasks(selectedBatchId, offset);
            }}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-charcoal-800 hover:bg-charcoal-700 border border-charcoal-700 text-xs text-gray-200"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
        </div>
      </div>
      {exportMsg && (
        <div className="px-4 py-2.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-xs font-mono text-emerald-300">
          {exportMsg}
        </div>
      )}

      {/* Batch Generator Form */}
      <form
        onSubmit={handleGenerate}
        className="bg-charcoal-800 border border-charcoal-700 rounded-xl p-4 space-y-3"
      >
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-gray-200">Generate New Benchmark Batch</h3>
          {genStatus && (
            <span className="text-xs font-mono text-amber-400">
              Job {genStatus.id}: {genStatus.status} ({genStatus.progress_current}/
              {genStatus.progress_total})
            </span>
          )}
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
          <input
            type="text"
            value={genName}
            onChange={(e) => setGenName(e.target.value)}
            placeholder="Batch name"
            required
            className="bg-charcoal-900 border border-charcoal-700 rounded-lg px-3 py-2 text-sm text-gray-100"
          />
          <input
            type="number"
            value={genSeed}
            onChange={(e) => setGenSeed(e.target.value)}
            min={0}
            aria-label="Seed"
            className="bg-charcoal-900 border border-charcoal-700 rounded-lg px-3 py-2 text-sm text-gray-100 font-mono"
          />
          <input
            type="number"
            value={genPanels}
            onChange={(e) => setGenPanels(e.target.value)}
            min={1}
            max={50}
            aria-label="Panels"
            className="bg-charcoal-900 border border-charcoal-700 rounded-lg px-3 py-2 text-sm text-gray-100 font-mono"
          />
          <div className="flex items-center gap-3">
            <label className="inline-flex items-center gap-1.5 text-xs text-gray-300">
              <input
                type="checkbox"
                checked={genBg}
                onChange={(e) => setGenBg(e.target.checked)}
                className="rounded border-charcoal-600 bg-charcoal-900"
              />
              Background
            </label>
            <button
              type="submit"
              className="ml-auto inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-amber-500 hover:bg-amber-400 text-charcoal-950 text-xs font-semibold"
            >
              <Plus className="w-3.5 h-3.5" />
              Generate
            </button>
          </div>
        </div>
        {genError && <ErrorState message={genError} />}
      </form>

      {/* Filters */}
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 bg-charcoal-800 border border-charcoal-700 rounded-xl p-4">
        <select
          value={selectedBatchId || ""}
          onChange={(e) => onSelectBatch(e.target.value)}
          aria-label="Select Batch"
          className="bg-charcoal-900 border border-charcoal-700 rounded-lg px-3 py-2 text-sm text-gray-100"
        >
          <option value="" disabled>
            Select batch...
          </option>
          {batches.map((b) => (
            <option key={b.id} value={b.id}>
              {b.name} ({b.total_valid} valid)
            </option>
          ))}
        </select>

        <select
          value={difficulty}
          onChange={(e) => setDifficulty(e.target.value)}
          aria-label="Filter Difficulty"
          className="bg-charcoal-900 border border-charcoal-700 rounded-lg px-3 py-2 text-sm text-gray-100"
        >
          {DIFFICULTIES.map((d) => (
            <option key={d || "all"} value={d}>
              {d ? `Difficulty: ${d}` : "All Difficulties"}
            </option>
          ))}
        </select>

        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          aria-label="Filter Category"
          className="bg-charcoal-900 border border-charcoal-700 rounded-lg px-3 py-2 text-sm text-gray-100"
        >
          {CATEGORIES.map((c) => (
            <option key={c || "all"} value={c}>
              {c || "All Categories"}
            </option>
          ))}
        </select>

        <select
          value={trapType}
          onChange={(e) => setTrapType(e.target.value)}
          aria-label="Filter Trap"
          className="bg-charcoal-900 border border-charcoal-700 rounded-lg px-3 py-2 text-sm text-gray-100"
        >
          {TRAPS.map((t) => (
            <option key={t || "all"} value={t}>
              {t ? `Trap: ${t}` : "All Trap Types"}
            </option>
          ))}
        </select>
      </div>

      {/* Gallery */}
      {loading && <LoadingState message="Loading validated tasks..." />}
      {error && <ErrorState message={error} onRetry={() => loadTasks(selectedBatchId, offset)} />}
      {!loading && !error && tasks.length === 0 && (
        <EmptyState
          title="No validated tasks match your filters"
          description="Select a batch or generate a new one above."
        />
      )}

      {!loading && !error && tasks.length > 0 && (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {tasks.map((t, idx) => (
              <div
                key={t.task_id || idx}
                onClick={() => setActiveTask(t)}
                className="bg-charcoal-800 border border-charcoal-700 hover:border-amber-500/50 rounded-xl overflow-hidden cursor-pointer transition-colors flex flex-col"
              >
                <div className="bg-charcoal-950 p-2 border-b border-charcoal-700">
                  <img
                    src={apiClient.imageUrl(t.image_url)}
                    alt={t.task_id}
                    className="w-full h-44 object-contain rounded"
                    loading="lazy"
                  />
                </div>
                <div className="p-3.5 flex-1 flex flex-col justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-1.5 flex-wrap mb-2">
                      <StatusBadge value={t.difficulty} />
                      <StatusBadge value="valid" label="CV Valid" />
                      {t.trap_type !== "none" && <StatusBadge value="hard" label={t.trap_type} />}
                    </div>
                    <p className="text-xs text-gray-200 line-clamp-3">{t.prompt}</p>
                  </div>
                  <p className="text-[11px] font-mono text-gray-500 pt-2 border-t border-charcoal-700/60">
                    {t.task_id} • {t.category}
                  </p>
                </div>
              </div>
            ))}
          </div>

          <div className="flex items-center justify-between text-xs text-gray-400">
            <span>
              Showing {offset + 1}–{Math.min(offset + limit, totalTasks)} of {totalTasks} validated
              tasks
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={offset === 0}
                onClick={() => {
                  const next = Math.max(0, offset - limit);
                  setOffset(next);
                  loadTasks(selectedBatchId, next);
                }}
                className="px-3 py-1.5 rounded-lg bg-charcoal-800 border border-charcoal-700 disabled:opacity-40"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={offset + limit >= totalTasks}
                onClick={() => {
                  const next = offset + limit;
                  setOffset(next);
                  loadTasks(selectedBatchId, next);
                }}
                className="px-3 py-1.5 rounded-lg bg-charcoal-800 border border-charcoal-700 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </>
      )}

      <TaskModal task={activeTask} onClose={() => setActiveTask(null)} />
    </div>
  );
}
