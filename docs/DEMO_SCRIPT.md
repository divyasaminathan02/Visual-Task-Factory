# IndustrialVisionBench — 3-to-5 Minute Demo Script

## 0:00 – 0:30 | Problem & Overview (`http://127.0.0.1:5173` → Overview)
- **Narration:** "Static VLM benchmarks suffer from contamination and ambiguous labels. For Innodata Track 2 (Visual Task Factory), we built **IndustrialVisionBench**: an automated pipeline that synthesizes industrial control panels, independently verifies rendered pixels with OpenCV, and evaluates multimodal AI models."
- **Action:** Show the **Overview** page: Backend API **Online** badge, `100+` validated images, `641+` validated questions, and recent real vs. mock evaluation runs.

## 0:30 – 1:15 | Synthetic Generation & OpenCV Validation (Dataset Explorer)
- **Narration:** "In Dataset Explorer, every panel is generated deterministically from a seed and structured scene graph across four difficulty tiers—including reversed scales, distractor needles, dual-unit concentric rings, and perspective glare."
- **Action:**
  1. Select `batch_vtf_100` (`100/100` CV-validated images, `641` questions).
  2. Filter by `adversarial` or `dual_unit_scale`.
  3. Click a panel card to open the **Task Inspector** modal, toggle **Zoom**, and show the **Phase 3 OpenCV Validation Summary** (contrast, sharpness, collision score, needle angle error). Point out that ground truth is strictly isolated from public UI endpoints.

## 1:15 – 2:10 | Real Gemini Vision Evaluation & Failure Analysis (Evaluations → Metrics)
- **Narration:** "Our evaluation engine sends only the PNG image and prompt to multimodal models—zero ground-truth leakage. Here is our real 5-image pilot on Google's `gemini-3.5-flash-lite`."
- **Action:**
  1. Open **Evaluations** tab, show `Google Gemini (Vision API)` provider option (`GEMINI_API_KEY` read strictly on backend).
  2. Click **Inspect Metrics →** on `run_gemini_35_flash_lite_5`.
  3. Show **80.0% (4/5)** accuracy, **4.22 s** mean latency, **5,506** tokens, category-wise Plotly bar chart, and the **Predictions & Failure Analysis** table: highlight `batch_gemini_5_s5_q1` where Gemini misread the reversed-scale + distractor-needle gauge (`35` vs. `26.47`, numeric error `8.53`).

## 2:10 – 2:40 | Model Comparison (Model Comparison)
- **Narration:** "The Model Comparison view lets researchers compare multiple models side-by-side on identical dataset hashes using interactive Plotly charts."
- **Action:** Open **Model Comparison**, select `batch_gemini_5` (or `batch_777_ee7529`), and show the leaderboard table + grouped category chart.

## 2:40 – 3:00 | Reproducible Export (Dataset Explorer → Export Bundle)
- **Narration:** "Finally, one click exports a self-contained, secret-free benchmark bundle with manifest, dataset SHA-256 hash, ground-truth JSONL, validation reports, predictions, CSV summary, and PNGs."
- **Action:** Click **Export Bundle** in Dataset Explorer and show the generated `data/exports/batch_vtf_100_export/` directory.
