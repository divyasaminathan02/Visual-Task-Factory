/**
 * Centralized API client for IndustrialVisionBench FastAPI backend.
 * Uses relative /api/v1 paths (proxied by Vite in dev or configurable via VITE_API_BASE).
 */

const API_BASE = import.meta.env.VITE_API_BASE || "";

export class ApiError extends Error {
  constructor(message, status, code = "API_ERROR") {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    let code = `HTTP_${res.status}`;
    try {
      const errBody = await res.json();
      if (errBody?.detail) detail = errBody.detail;
      if (errBody?.error_code) code = errBody.error_code;
    } catch {
      // ignore non-JSON error body
    }
    throw new ApiError(detail, res.status, code);
  }
  return res.json();
}

export const apiClient = {
  getHealth: () => request("/api/v1/health"),
  getSystemStatus: () => request("/api/v1/system/status"),
  getValidationMutationMetrics: () => request("/api/v1/validation/mutation-metrics"),
  getHarborStatus: () => request("/api/v1/harbor/status"),

  listBatches: (limit = 50, offset = 0) =>
    request(`/api/v1/batches?limit=${limit}&offset=${offset}`),
  getBatch: (batchId) => request(`/api/v1/batches/${encodeURIComponent(batchId)}`),
  generateBatch: (payload) =>
    request("/api/v1/batches/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getJobStatus: (jobId) => request(`/api/v1/jobs/${encodeURIComponent(jobId)}`),
  exportBatch: (batchId) =>
    request(`/api/v1/batches/${encodeURIComponent(batchId)}/export`, {
      method: "POST",
    }),

  listBatchTasks: (batchId, { difficulty, category, trap_type, limit = 12, offset = 0 } = {}) => {
    const params = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    if (difficulty) params.set("difficulty", difficulty);
    if (category) params.set("category", category);
    if (trap_type) params.set("trap_type", trap_type);
    return request(`/api/v1/batches/${encodeURIComponent(batchId)}/tasks?${params.toString()}`);
  },
  getTaskValidation: (taskId) =>
    request(`/api/v1/tasks/${encodeURIComponent(taskId)}/validation`),
  imageUrl: (relativePath) => `${API_BASE}${relativePath}`,

  createEvalRun: (payload) =>
    request("/api/v1/evaluations/runs", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listEvalRuns: (batchId = null, limit = 50, offset = 0) => {
    const params = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    if (batchId) params.set("batch_id", batchId);
    return request(`/api/v1/evaluations/runs?${params.toString()}`);
  },
  getEvalRun: (runId) => request(`/api/v1/evaluations/runs/${encodeURIComponent(runId)}`),
  getEvalPredictions: (runId, limit = 25, offset = 0) =>
    request(`/api/v1/evaluations/runs/${encodeURIComponent(runId)}/predictions?limit=${limit}&offset=${offset}`),
  getEvalMetrics: (runId) =>
    request(`/api/v1/evaluations/runs/${encodeURIComponent(runId)}/metrics`),
  getBatchComparison: (batchId) =>
    request(`/api/v1/batches/${encodeURIComponent(batchId)}/comparison`),
};
