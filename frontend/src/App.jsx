import React, { useEffect, useState } from "react";
import { apiClient } from "./api/client";
import Sidebar from "./components/Sidebar";
import OverviewPage from "./pages/OverviewPage";
import DatasetPage from "./pages/DatasetPage";
import EvaluationsPage from "./pages/EvaluationsPage";
import MetricsPage from "./pages/MetricsPage";
import ComparePage from "./pages/ComparePage";

export default function App() {
  const [activePage, setActivePage] = useState("overview");
  const [health, setHealth] = useState(null);
  const [selectedBatchId, setSelectedBatchId] = useState("");
  const [selectedRunId, setSelectedRunId] = useState("");

  useEffect(() => {
    let cancelled = false;
    apiClient
      .getHealth()
      .then((res) => {
        if (!cancelled) setHealth(res);
      })
      .catch(() => {
        if (!cancelled) setHealth({ status: "offline", db_ok: false });
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-charcoal-900 text-gray-100">
      <Sidebar activePage={activePage} onNavigate={setActivePage} health={health} />

      <main className="flex-1 p-4 sm:p-6 lg:p-8 overflow-y-auto">
        <div className="max-w-7xl mx-auto">
          {activePage === "overview" && (
            <OverviewPage
              onNavigate={setActivePage}
              onSelectBatch={setSelectedBatchId}
              onSelectRun={setSelectedRunId}
            />
          )}
          {activePage === "dataset" && (
            <DatasetPage
              selectedBatchId={selectedBatchId}
              onSelectBatch={setSelectedBatchId}
            />
          )}
          {activePage === "evaluations" && (
            <EvaluationsPage
              selectedBatchId={selectedBatchId}
              onSelectRun={setSelectedRunId}
              onNavigate={setActivePage}
            />
          )}
          {activePage === "metrics" && (
            <MetricsPage
              selectedRunId={selectedRunId}
              onSelectRun={setSelectedRunId}
            />
          )}
          {activePage === "compare" && (
            <ComparePage
              selectedBatchId={selectedBatchId}
              onSelectBatch={setSelectedBatchId}
            />
          )}
        </div>
      </main>
    </div>
  );
}
