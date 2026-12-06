import React, { useEffect, useState } from "react";
import { CheckCircle2, ShieldCheck, X, XCircle, ZoomIn, ZoomOut } from "lucide-react";
import { apiClient } from "../api/client";
import StatusBadge from "./StatusBadge";
import { ErrorState, LoadingState } from "./StateBanner";

/**
 * Public Image & Task Inspector Modal.
 * Strictly displays ONLY sanitized task fields and Phase 3 validation summary
 * (never exposes ground_truth, tolerance, or internal expected values).
 */
export default function TaskModal({ task, onClose }) {
  const [validation, setValidation] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [zoomed, setZoomed] = useState(false);

  useEffect(() => {
    if (!task) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    apiClient
      .getTaskValidation(task.task_id)
      .then((res) => {
        if (!cancelled) setValidation(res);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [task]);

  if (!task) return null;

  return (
    <div
      className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Task Inspector"
    >
      <div className="bg-charcoal-800 border border-charcoal-700 rounded-2xl max-w-5xl w-full max-h-[90vh] overflow-y-auto shadow-2xl">
        <div className="flex items-center justify-between px-5 py-3.5 border-b border-charcoal-700 sticky top-0 bg-charcoal-800 z-10">
          <div className="flex items-center gap-2.5 flex-wrap">
            <span className="font-mono text-sm font-semibold text-gray-100">{task.task_id}</span>
            <StatusBadge value={task.difficulty} />
            <StatusBadge value={task.is_valid ? "valid" : "invalid"} label={task.is_valid ? "CV Validated" : "Rejected"} />
            {task.trap_type !== "none" && <StatusBadge value="hard" label={task.trap_type} />}
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setZoomed((z) => !z)}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-charcoal-700 hover:bg-charcoal-600 text-xs text-gray-200"
            >
              {zoomed ? <ZoomOut className="w-3.5 h-3.5" /> : <ZoomIn className="w-3.5 h-3.5" />}
              {zoomed ? "Fit View" : "Zoom"}
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close modal"
              className="p-1.5 rounded-lg text-gray-400 hover:text-gray-100 hover:bg-charcoal-700"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        <div className="p-5 grid grid-cols-1 lg:grid-cols-2 gap-5">
          <div className="bg-charcoal-950 border border-charcoal-700 rounded-xl p-2 overflow-auto">
            <img
              src={apiClient.imageUrl(task.image_url)}
              alt={`Synthetic panel for ${task.task_id}`}
              className={`rounded-lg mx-auto transition-transform ${
                zoomed ? "max-w-none w-[140%]" : "w-full h-auto"
              }`}
            />
          </div>

          <div className="space-y-4">
            <div className="bg-charcoal-900 border border-charcoal-700 rounded-xl p-4">
              <p className="text-xs uppercase tracking-wider text-gray-400 mb-1.5">
                Visual Reasoning Prompt ({task.category})
              </p>
              <p className="text-sm text-gray-100 leading-relaxed">{task.prompt}</p>
              <div className="mt-3 pt-3 border-t border-charcoal-700 flex flex-wrap gap-3 text-xs text-gray-400 font-mono">
                <span>Answer Type: {task.answer_type}</span>
                <span>Seed: {task.seed}</span>
                {task.minimal_pair_group_id && <span>Minimal Pair: {task.minimal_pair_group_id}</span>}
              </div>
              <p className="mt-2 text-[11px] text-amber-400/90">
                Ground-truth answers are isolated from public inspection endpoints.
              </p>
            </div>

            <div className="bg-charcoal-900 border border-charcoal-700 rounded-xl p-4">
              <div className="flex items-center gap-2 mb-3">
                <ShieldCheck className="w-4 h-4 text-emerald-400" />
                <h4 className="text-xs uppercase tracking-wider text-gray-300 font-semibold">
                  Phase 3 OpenCV Validation Summary
                </h4>
              </div>

              {loading && <LoadingState message="Loading validation summary..." />}
              {error && <ErrorState message={error} />}
              {validation && (
                <div className="space-y-3">
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs font-mono">
                    <div className="bg-charcoal-800 p-2 rounded-lg border border-charcoal-700">
                      <span className="text-gray-400 block">Contrast</span>
                      <span className="text-gray-100">{validation.contrast_score}</span>
                    </div>
                    <div className="bg-charcoal-800 p-2 rounded-lg border border-charcoal-700">
                      <span className="text-gray-400 block">Sharpness</span>
                      <span className="text-gray-100">{validation.sharpness_score}</span>
                    </div>
                    <div className="bg-charcoal-800 p-2 rounded-lg border border-charcoal-700">
                      <span className="text-gray-400 block">Collision</span>
                      <span className="text-gray-100">{validation.collision_score}</span>
                    </div>
                    <div className="bg-charcoal-800 p-2 rounded-lg border border-charcoal-700">
                      <span className="text-gray-400 block">Max Angle Err</span>
                      <span className="text-gray-100">{validation.max_needle_angle_error_deg}°</span>
                    </div>
                  </div>

                  <div className="space-y-1.5 max-h-44 overflow-y-auto pr-1">
                    {validation.checks.map((chk) => (
                      <div
                        key={chk.name}
                        className="flex items-center justify-between text-xs bg-charcoal-800/80 px-2.5 py-1.5 rounded border border-charcoal-700/70"
                      >
                        <span className="font-mono text-gray-300">{chk.name}</span>
                        <span className="inline-flex items-center gap-1 text-gray-300">
                          {chk.passed ? (
                            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                          ) : (
                            <XCircle className="w-3.5 h-3.5 text-red-400" />
                          )}
                          {chk.passed ? "Pass" : "Fail"}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
