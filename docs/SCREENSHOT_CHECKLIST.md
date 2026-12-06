# IndustrialVisionBench — Screenshot Checklist

Capture live screenshots from `http://127.0.0.1:5173` (with backend running on `http://127.0.0.1:8000`) and save them under `docs/screenshots/` if you wish to embed them in `README.md`:

- [ ] **1. Overview Dashboard** (`docs/screenshots/01_overview.png`)
  - Shows `Online` backend status, KPI cards, recent batches (`batch_vtf_100`, `batch_gemini_5`), and recent runs.
- [ ] **2. Dataset Explorer & Task Gallery** (`docs/screenshots/02_dataset.png`)
  - Shows `batch_vtf_100` filtered gallery with difficulty/category/trap badges.
- [ ] **3. Task Inspector & OpenCV Validation Modal** (`docs/screenshots/03_validation_modal.png`)
  - Shows zoomed industrial panel PNG, prompt, and Phase 3 OpenCV Validation Summary (with no ground truth exposed).
- [ ] **4. Question & Trap Examples** (`docs/screenshots/04_adversarial_panel.png`)
  - Shows an adversarial panel with reversed scale, distractor needle, or dual-unit concentric ring.
- [ ] **5. Evaluations Launcher & Run History** (`docs/screenshots/05_evaluations.png`)
  - Shows `Google Gemini (Vision API)` selected (`gemini-3.5-flash-lite`) and completed run rows (`Mock` vs. `gemini` badges).
- [ ] **6. Metrics & Failure Analysis** (`docs/screenshots/06_metrics.png`)
  - Shows `run_gemini_35_flash_lite_5` KPIs (`80.0%`, `MAE 5.31`), Plotly charts, confusion matrix, and failure row (`35` vs `26.47`).
- [ ] **7. Model Comparison Page** (`docs/screenshots/07_comparison.png`)
  - Shows leaderboard table and Plotly grouped category-accuracy chart.
- [ ] **8. Exported Benchmark Bundle** (`docs/screenshots/08_export_bundle.png`)
  - Shows the green export confirmation banner and `manifest.json` / `summary.csv` / `ground_truth.jsonl` / `images/` on disk.
