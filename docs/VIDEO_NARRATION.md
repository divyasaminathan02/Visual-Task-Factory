# IndustrialVisionBench — Timed Demo Video Narration (`docs/VIDEO_NARRATION.md`)

**Target Duration:** 3:30 – 4:00 minutes  
**Recording Setup:** Start backend (`uvicorn src.api.main:app --host 127.0.0.1 --port 8000`) and frontend (`npm run dev -- --host 127.0.0.1 --port 5173`) and open `http://127.0.0.1:5173` at 1920×1080.

---

### [0:00 – 0:30] 1. Introduction & Problem Statement (Overview Page)
- **Screen:** `Overview` tab (`http://127.0.0.1:5173`).
- **Narration:** *"Hi, I'm presenting IndustrialVisionBench for the Innodata Frontier AI Hackathon 2026, Track 2: Visual Task Factory. Static VLM benchmarks suffer from contamination and noisy labels. IndustrialVisionBench is a reproducible factory that synthesizes industrial control panels, independently verifies rendered pixels with OpenCV, and stress-tests multimodal models on real failure modes."*
- **Point out:** Backend API **Online** badge, `batch_vtf_100` (`100` images, `641` validated tasks), and the **OpenCV Validator Reliability** card (`Precision 100%`, `Recall 90%`, `FRR 0%`).

### [0:30 – 1:10] 2. Synthetic Generation & OpenCV Validation (Dataset Explorer)
- **Screen:** `Dataset Explorer` tab → select `batch_vtf_100` → filter `adversarial` → click a panel card.
- **Narration:** *"Every panel is deterministically rendered from a seed and scene graph across four difficulty tiers, including reversed scales, blue distractor needles, dual-unit concentric rings, and perspective glare. Opening a task shows the zoomed PNG, prompt, and Phase 3 OpenCV validation checks—while strictly isolating ground-truth answers from public endpoints."*

### [1:10 – 1:45] 3. Visual Mutation Testing & Ground-Truth Integrity (Terminal / Code or Overview)
- **Screen:** Briefly show `tests/test_visual_mutations.py` or `docs/VISUAL_MUTATION_REPORT.md` (or mention the Overview card).
- **Narration:** *"To prove our validator catches real rendering bugs, we built a 10-type visual mutation suite—testing needle displacement, occlusion, missing labels, low contrast, and perspective clipping—achieving 100% precision and 90% recall with zero false rejections."*

### [1:45 – 2:35] 4. Real Gemini Vision Evaluation & Failure Analysis (Evaluations → Metrics)
- **Screen:** `Evaluations` tab → `Metrics & Run Details` (`run_gemini_35_flash_lite_5`).
- **Narration:** *"Our evaluation pipeline sends only the PNG and question to Google's `gemini-3.5-flash-lite` model. On our 5-image pilot, Gemini scored 80% overall—100% on standard gauges, safety zones, units, and warnings—but failed on our adversarial reversed-scale plus distractor-needle gauge, predicting 35 instead of 26.47."*
- **Point out:** Category/difficulty Plotly charts, Adversarial & Trap Robustness chart, Numeric Error Distribution, and the failure row in the Predictions table.

### [2:35 – 3:05] 5. Model Comparison & Reproducible Export (Compare → Export)
- **Screen:** `Model Comparison` tab (`batch_777_ee7529` or `batch_gemini_5`) → click **Export Report** (or **Export Bundle** in Dataset Explorer).
- **Narration:** *"The Model Comparison view benchmarks models side-by-side on accuracy, latency, and token usage. Finally, one click exports a secret-free benchmark bundle containing `manifest.json` with dataset SHA-256 hash, `ground_truth.jsonl`, `validation_reports.jsonl`, `predictions.jsonl`, `summary.csv`, and PNGs."*

### [3:05 – 3:30] 6. Closing Impact
- **Screen:** Return to `Overview` or `README.md`.
- **Narration:** *"IndustrialVisionBench delivers a fully tested, deterministic, and extensible Visual Task Factory—backed by 59+ automated tests, CI, and real VLM failure insights. Thank you!"*
