import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import TaskModal from "../components/TaskModal";

function mockFetchRoutes(routes) {
  global.fetch = vi.fn((url) => {
    const u = String(url);
    for (const [pattern, handler] of routes) {
      if (u.includes(pattern)) {
        const result = typeof handler === "function" ? handler(u) : handler;
        if (result instanceof Error) {
          return Promise.reject(result);
        }
        const hasNumericStatus = typeof result.status === "number";
        return Promise.resolve({
          ok: hasNumericStatus ? result.status < 400 : true,
          status: hasNumericStatus ? result.status : 200,
          json: () => Promise.resolve(result.body ?? result),
        });
      }
    }
    return Promise.resolve({
      ok: true,
      status: 200,
      json: () => Promise.resolve({ items: [], total: 0 }),
    });
  });
}

describe("IndustrialVisionBench Dashboard", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders Overview KPIs from backend and navigates across all 5 pages", async () => {
    mockFetchRoutes([
      ["/api/v1/health", { status: "ok", version: "0.1.0", db_ok: true }],
      [
        "/api/v1/system/status",
        {
          status: "ok",
          counts: { batches: 2, valid_tasks: 16, rejected_tasks: 1, eval_runs: 3, predictions: 48 },
          supported_providers: ["mock", "ollama", "openai_compatible"],
        },
      ],
      ["/api/v1/batches/b1/comparison", { batch_id: "b1", dataset_hash: "abc", reports: [] }],
      [
        "/api/v1/batches/b1/tasks",
        {
          items: [
            {
              task_id: "t1",
              scene_task_id: "s1",
              batch_id: "b1",
              seed: 42,
              difficulty: "easy",
              category: "numeric_gauge_reading",
              trap_type: "none",
              prompt: "Read gauge.",
              answer_type: "float",
              image_url: "/api/v1/images/b1/s1.png",
              is_valid: true,
            },
          ],
          total: 1,
        },
      ],
      ["/api/v1/batches", { items: [{ id: "b1", name: "Batch 1", seed: 42, total_valid: 16, total_requested: 17 }], total: 1 }],
      ["/api/v1/evaluations/runs/r1/metrics", {
        run_id: "r1",
        batch_id: "b1",
        model_name: "mock-v1",
        provider: "mock",
        is_mock: true,
        dataset_hash: "abcdef123456",
        total_tasks: 16,
        evaluated_tasks: 16,
        error_count: 0,
        error_rate: 0,
        unparseable_count: 0,
        unparseable_rate: 0,
        overall_accuracy: 0.75,
        scored_accuracy: 0.75,
        numeric_mae: null,
        numeric_rmse: null,
        mean_latency_ms: 2.5,
        total_tokens: 100,
        accuracy_by_category: { threshold_safety_zone: { correct: 3, total: 4, scored_total: 4, accuracy: 0.75 } },
        accuracy_by_difficulty: { easy: { correct: 4, total: 4, scored_total: 4, accuracy: 1.0 } },
        confusion_matrices: {},
        minimal_pair_metrics: null,
      }],
      ["/api/v1/evaluations/runs/r1/predictions", { items: [], total: 0 }],
      ["/api/v1/evaluations/runs", { items: [{ id: "r1", batch_id: "b1", model_name: "mock-v1", adapter_type: "mock", status: "completed", completed_tasks: 16, total_valid_tasks: 16 }], total: 1 }],
    ]);

    render(<App />);

    await waitFor(() => expect(screen.getAllByText("16").length).toBeGreaterThan(0));
    expect(screen.getByText("Online")).toBeInTheDocument();

    // Navigate to Dataset Explorer
    fireEvent.click(screen.getByRole("button", { name: /Dataset Explorer/i }));
    await waitFor(() => expect(screen.getByText("Generate New Benchmark Batch")).toBeInTheDocument());

    // Navigate to Evaluations
    fireEvent.click(screen.getByRole("button", { name: /Evaluations/i }));
    await waitFor(() => expect(screen.getByText("Launch Evaluation Run")).toBeInTheDocument());

    // Navigate to Metrics & verify null numeric_mae renders N/A (never fabricated 0)
    fireEvent.click(screen.getByRole("button", { name: /Metrics & Run Details/i }));
    await waitFor(() => expect(screen.getAllByText("75.0%").length).toBeGreaterThan(0));
    expect(screen.getAllByText("N/A").length).toBeGreaterThan(0);

    // Navigate to Model Comparison
    fireEvent.click(screen.getByRole("button", { name: /Model Comparison/i }));
    await waitFor(() => expect(screen.getByText(/No completed evaluations for this batch/i)).toBeInTheDocument());
  });

  it("renders error state when backend fails", async () => {
    mockFetchRoutes([
      ["/api/v1/health", { status: "ok", version: "0.1.0", db_ok: true }],
      ["/api/v1/system/status", { status: 500, body: { detail: "DB offline", error_code: "HTTP_500" } }],
    ]);

    render(<App />);
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("DB offline"));
  });

  it("TaskModal displays sanitized validation without exposing ground truth", async () => {
    mockFetchRoutes([
      [
        "/api/v1/tasks/t_1/validation",
        {
          task_id: "t_1",
          passed: true,
          collision_score: 0.0,
          contrast_score: 0.82,
          sharpness_score: 1200.0,
          max_needle_angle_error_deg: 0.65,
          checks: [{ name: "global_contrast", passed: true, details: "OK" }],
          rejection_reasons: [],
        },
      ],
    ]);

    const task = {
      task_id: "t_1",
      scene_task_id: "s_1",
      batch_id: "b1",
      seed: 42,
      difficulty: "hard",
      category: "numeric_gauge_reading",
      trap_type: "none",
      prompt: "Read MAIN BOILER PRESSURE.",
      answer_type: "float",
      image_url: "/api/v1/images/b1/s_1.png",
      is_valid: true,
    };

    render(<TaskModal task={task} onClose={() => {}} />);
    await waitFor(() => expect(screen.getByText("global_contrast")).toBeInTheDocument());
    expect(screen.getByText(/Ground-truth answers are isolated/i)).toBeInTheDocument();
  });
});
