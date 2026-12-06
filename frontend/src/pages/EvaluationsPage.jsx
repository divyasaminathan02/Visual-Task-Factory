import React, { useEffect, useState } from "react";
import { Play, RefreshCw } from "lucide-react";
import { apiClient } from "../api/client";
import StatusBadge from "../components/StatusBadge";
import { EmptyState, ErrorState, LoadingState } from "../components/StateBanner";

export default function EvaluationsPage({ selectedBatchId, onSelectRun, onNavigate }) {
  const [batches, setBatches] = useState([]);
  const [runs, setRuns] = useState([]);
  const [batchId, setBatchId] = useState(selectedBatchId || "");
  const [provider, setProvider] = useState("mock");
  const [modelName, setModelName] = useState("mock-deterministic-v1");
  const [baseUrl, setBaseUrl] = useState("");
  const [apiKeyEnv, setApiKeyEnv] = useState("");
  const [seed, setSeed] = useState(42);
  const [runBg, setRunBg] = useState(true);

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [bRes, rRes] = await Promise.all([
        apiClient.listBatches(50, 0),
        apiClient.listEvalRuns(null, 50, 0),
      ]);
      const bItems = bRes.items || [];
      setBatches(bItems);
      setRuns(rRes.items || []);
      if (!batchId && bItems.length > 0) setBatchId(bItems[0].id);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  // Poll only while any run is actively running
  useEffect(() => {
    const activeRuns = runs.filter((r) => r.status === "running");
    if (activeRuns.length === 0) return;

    const timer = setInterval(async () => {
      try {
        const rRes = await apiClient.listEvalRuns(null, 50, 0);
        setRuns(rRes.items || []);
      } catch {
        // stop silent polling errors on next cycle if resolved
      }
    }, 800);
    return () => clearInterval(timer);
  }, [runs]);

  const handleLaunch = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const payload = {
        batch_id: batchId,
        provider_config: {
          provider,
          model_name: modelName,
          base_url: baseUrl.trim() || null,
          api_key_env:
            provider === "gemini"
              ? "GEMINI_API_KEY"
              : provider === "openai_compatible"
              ? apiKeyEnv.trim() || "VLM_API_KEY"
              : null,
          temperature: 0.0,
          seed: Number(seed),
        },
        run_in_background: runBg,
      };
      const created = await apiClient.createEvalRun(payload);
      onSelectRun(created.id);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold text-gray-100">Model Evaluations</h2>
          <p className="text-sm text-gray-400 mt-1">
            Evaluate mock or live multimodal models strictly on Phase 3-validated tasks.
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-charcoal-800 border border-charcoal-700 text-xs text-gray-200"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Refresh
        </button>
      </div>

      <form
        onSubmit={handleLaunch}
        className="bg-charcoal-800 border border-charcoal-700 rounded-xl p-4 space-y-4"
      >
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-gray-200">Launch Evaluation Run</h3>
          <StatusBadge
            value={provider === "mock" ? "mock" : "real"}
            label={provider === "mock" ? "Simulated Mock Provider" : `Live Provider (${provider})`}
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          <select
            value={batchId}
            onChange={(e) => setBatchId(e.target.value)}
            required
            aria-label="Target Batch"
            className="bg-charcoal-900 border border-charcoal-700 rounded-lg px-3 py-2 text-sm text-gray-100"
          >
            <option value="" disabled>
              Select validated batch...
            </option>
            {batches.map((b) => (
              <option key={b.id} value={b.id}>
                {b.name} ({b.total_valid} valid)
              </option>
            ))}
          </select>

          <select
            value={provider}
            onChange={(e) => {
              const p = e.target.value;
              setProvider(p);
              if (p === "mock") setModelName("mock-deterministic-v1");
              if (p === "gemini") setModelName("gemini-3.5-flash-lite");
              if (p === "ollama") setModelName("qwen2.5vl:7b");
              if (p === "openai_compatible") setModelName("gpt-4o-mini");
            }}
            aria-label="Provider"
            className="bg-charcoal-900 border border-charcoal-700 rounded-lg px-3 py-2 text-sm text-gray-100"
          >
            <option value="mock">Mock (Offline Deterministic)</option>
            <option value="gemini">Google Gemini (Vision API)</option>
            <option value="ollama">Ollama (Local Vision Model)</option>
            <option value="openai_compatible">OpenAI-Compatible API</option>
          </select>

          <input
            type="text"
            value={modelName}
            onChange={(e) => setModelName(e.target.value)}
            placeholder="Model name"
            required
            aria-label="Model Name"
            className="bg-charcoal-900 border border-charcoal-700 rounded-lg px-3 py-2 text-sm text-gray-100 font-mono"
          />

          {provider !== "mock" && (
            <input
              type="text"
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder={
                provider === "ollama"
                  ? "http://localhost:11434"
                  : provider === "gemini"
                  ? "https://generativelanguage.googleapis.com/v1beta/openai"
                  : "https://api.openai.com/v1"
              }
              aria-label="Base URL"
              className="bg-charcoal-900 border border-charcoal-700 rounded-lg px-3 py-2 text-sm text-gray-100 font-mono"
            />
          )}

          {provider === "openai_compatible" && (
            <input
              type="text"
              value={apiKeyEnv}
              onChange={(e) => setApiKeyEnv(e.target.value)}
              placeholder="Env Var Name (e.g. OPENAI_API_KEY)"
              aria-label="API Key Env Var"
              className="bg-charcoal-900 border border-charcoal-700 rounded-lg px-3 py-2 text-sm text-gray-100 font-mono"
            />
          )}

          <div className="flex items-center gap-3">
            <input
              type="number"
              value={seed}
              onChange={(e) => setSeed(e.target.value)}
              aria-label="Eval Seed"
              className="w-24 bg-charcoal-900 border border-charcoal-700 rounded-lg px-3 py-2 text-sm text-gray-100 font-mono"
            />
            <label className="inline-flex items-center gap-1.5 text-xs text-gray-300">
              <input
                type="checkbox"
                checked={runBg}
                onChange={(e) => setRunBg(e.target.checked)}
              />
              Background
            </label>
            <button
              type="submit"
              disabled={submitting || !batchId}
              className="ml-auto inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-amber-500 hover:bg-amber-400 disabled:opacity-50 text-charcoal-950 text-xs font-semibold"
            >
              <Play className="w-3.5 h-3.5" />
              {submitting ? "Starting..." : "Run Evaluation"}
            </button>
          </div>
        </div>
        {provider === "openai_compatible" && (
          <p className="text-[11px] text-gray-400">
            Security: Enter only the server-side environment variable name (never a raw API key).
          </p>
        )}
      </form>

      {error && <ErrorState message={error} />}

      {loading ? (
        <LoadingState message="Loading evaluation runs..." />
      ) : runs.length === 0 ? (
        <EmptyState
          title="No evaluation runs yet"
          description="Select a validated batch and launch your first evaluation above."
        />
      ) : (
        <div className="bg-charcoal-800 border border-charcoal-700 rounded-xl overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-charcoal-900 text-xs uppercase text-gray-400 border-b border-charcoal-700">
              <tr>
                <th className="px-4 py-3">Run ID</th>
                <th className="px-4 py-3">Model</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Batch</th>
                <th className="px-4 py-3">Progress</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-charcoal-700/70">
              {runs.map((r) => (
                <tr key={r.id} className="hover:bg-charcoal-700/30">
                  <td className="px-4 py-3 font-mono text-xs text-gray-200">{r.id}</td>
                  <td className="px-4 py-3 font-medium text-gray-100">{r.model_name}</td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      value={r.adapter_type === "mock" ? "mock" : "real"}
                      label={r.adapter_type === "mock" ? "Mock" : r.adapter_type}
                    />
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-gray-400">{r.batch_id}</td>
                  <td className="px-4 py-3 font-mono text-xs text-gray-300">
                    {r.completed_tasks} / {r.total_valid_tasks}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge value={r.status} />
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => {
                        onSelectRun(r.id);
                        onNavigate("metrics");
                      }}
                      className="text-xs text-amber-400 hover:text-amber-300 font-medium"
                    >
                      Inspect Metrics →
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
