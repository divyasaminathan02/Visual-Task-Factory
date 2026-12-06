# IndustrialVisionBench

**Deterministic Synthetic Visual Benchmark Generation, Independent OpenCV + OCR Verification & Multimodal AI Evaluation Platform**

[![Innodata Hackathon](https://img.shields.io/badge/Innodata_Hackathon_2026-Track_2:_Visual_Task_Factory-f59e0b)](docs/HACKATHON_SUBMISSION.md)
[![CI](https://github.com/divyasaminathan02/Visual-Task-Factory/actions/workflows/ci.yml/badge.svg)](https://github.com/divyasaminathan02/Visual-Task-Factory/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776ab)](requirements.txt)
[![Node 22+](https://img.shields.io/badge/Node.js-22%2B-339933)](frontend/package.json)
[![License: MIT](https://img.shields.io/badge/License-MIT-emerald)](LICENSE)

---

## 1. Project Overview & Track 2 Positioning

**IndustrialVisionBench** is an end-to-end **Visual Task Factory** built for **Innodata Frontier AI Hackathon 2026 (Track 2 — Visual Task Factory)**. Instead of relying on static, internet-scraped datasets, it programmatically synthesizes **Industrial Instrument & Telemetry Panels**, derives mathematically grounded visual reasoning tasks across eight categories, independently verifies rendered pixels with OpenCV and unit-label OCR before admission, evaluates Vision-Language Models (VLMs) with strict ground-truth isolation, and exports reproducible benchmark bundles.

---

## 2. Problem Statement & Why Reproducible Task Factories Matter

1. **Benchmark Contamination:** Static public VLM benchmarks are frequently memorized during pretraining, inflating apparent reasoning scores.
2. **Ambiguous Ground Truth:** Crowdsourced annotations often contain label noise, boundary-straddling cases, or unanswerable prompts.
3. **Hidden Failure Modes in Industrial AI:** In manufacturing, energy, and aviation control rooms, misreading a reversed gauge scale, confusing a secondary reference needle for the primary needle, or misinterpreting minor-tick subdivisions can cause operational failures.

IndustrialVisionBench solves these gaps with **seeded, pixel-verified, adversarial-aware** task synthesis on demand.

---

## 3. Solution Overview & Competitive Advantages

- **Deterministic Synthetic Panel Engine:** Bit-for-bit reproducible PNG + `PanelSceneGraph` JSON generation (`PCG64` seeded RNG) across 4 difficulty tiers (`easy`, `medium`, `hard`, `adversarial`).
- **Independent OpenCV + OCR Gate:** Verifies primary/distractor needle angles, safety-zone arc HSV colors, major-tick counts, LED HSV states, LCD contrast/phosphor ratio, warning readability, perspective quad integrity, and gauge unit-label OCR (`PASS` / `FAIL` / `NEEDS_REVIEW`) before admitting tasks.
- **Controlled Minimal Pairs:** Paired panels isolating a single gauge's numeric reading or safety-zone shift while holding layout, lighting, and distortions constant.
- **Strict Ground-Truth Isolation:** `BaseVLMClient.predict(image_path, prompt)` receives only the PNG and question string; public API/UI endpoints strip `ground_truth`, `tolerance`, and `evidence`.
- **Visual Perturbation & Validator Reliability Suite:** Quantitative precision/recall/F1/FAR/FRR auditing of the validator itself across 6 defect families and 3 severities.
- **Harbor v0.25.0 Visual Task Factory (`src/harbor_factory/`):** Converts CV-validated tasks into standardized Harbor `schema_version = "1.4"` packages (`artifacts = ["/app/answer.txt"]`, `environment_mode = "separate"`) linked to **`pallets/click`** (`08b803cf32ceb2ae6a772c62d5da42757a897d44`). Verified with `harbor lint` (`[]`), Docker `29.8.2` **`--agent oracle` (`8/8` `Reward = 1.0`, `0` exceptions)**, and **`--agent nop` (`8/8` `Reward = 0.0`, `0` exceptions)**.
- **Full-Stack Platform:** FastAPI backend + React/Tailwind/Plotly dashboard + one-click reproducible export bundles.

---

## 4. Eight Visual Task Categories

| # | Category | Description |
| :-: | :--- | :--- |
| 1 | `numeric_gauge_reading` | Read the primary red needle on an analog dial or numeric value on a digital LCD display. |
| 2 | `tick_mark_interpretation` | Determine the value of one minor-tick interval or count subdivisions between major ticks. |
| 3 | `unit_identification` | Identify the primary measurement unit (`PSI`, `bar`, `kPa`, `°C`, `°F`) of a named gauge. |
| 4 | `warning_indicator_detection` | Detect active/inactive annunciator warning tiles (`OVERPRESSURE`, `HIGH TEMP`, `LOW FLOW`, `VALVE FAULT`). |
| 5 | `spatial_relationship` | Resolve spatial ordering and adjacency (e.g., LED immediately right of a named LED, ordinal gauge position). |
| 6 | `multiple_gauge_comparison` | Compare same-unit gauges (with tie-breaking gap guard) or count gauges in the `danger` zone. |
| 7 | `threshold_safety_zone` | Classify a gauge reading into `safe` (green), `caution` (amber), or `danger` (red). |
| 8 | `adversarial_trap_interpretation` | Read gauges combining reversed scales and/or blue distractor reference needles. |

---

## 5. Synthetic Dataset Generation, Ground Truth & OpenCV Validation

- **Verified 100-Image Standard Suite (`batch_vtf_100`):**
  - **100 distinct images** generated deterministically (seeds `2000–2089` + 5 minimal pairs `3000–3004`), **`100 / 100` passed OpenCV validation**.
  - **641 validated questions** across all 4 difficulties (`easy`: `171`, `medium`: `182`, `hard`: `144`, `adversarial`: `144`) and all 8 categories.
- **Adversarial & Trap Variants:** `reversed_scale`, `distractor_needle`, `dual_unit_scale` (concentric inner converted ring), `closely_spaced_ticks`, `similar_gauges`, and `perspective_glare` (radial glare, Gaussian noise, contrast shift, perspective homography).
- **Independent Ground Truth & Ambiguity Guards (`src/factory/question_engine.py`):** `angle_to_value(...)` independently recomputes values from needle angle and scale geometry; boundary guard rejects `threshold_safety_zone` tasks within `1.5%` of zone borders; gap guard rejects near-tie comparisons (`< 2 * tolerance`); unique-label guard prevents ambiguous references.
- **OpenCV Pixel Gates (`src/validation/cv_verifier.py`):** Needle angle error (`<= 5.0°` primary, `<= 6.5°` distractor), safety-zone arc HSV verification (`0.785r`), major-tick radial peaks (`0.73r`), dial occlusion ratio (`>= 0.45`), label-plate presence, LED median HSV, LCD contrast/foreground ratio, warning HSV readability, Michelson contrast (`>= 0.35`), Laplacian sharpness (`>= 25.0`), and perspective quad integrity (`>= 0.70` area ratio).

---

## 6. Industrial Visual Perturbation & Validator Reliability Framework

Unlike conventional **source-code mutation testing** (which injects syntactic operators into program code to evaluate unit-test coverage), our **Industrial Visual Perturbation & Validator Reliability Framework** (`src/validation/mutation_testing.py`) injects controlled, seeded visual and metadata defects into paired `(image, PanelSceneGraph)` artifacts across **6 defect families** and **3 severities** (`mild`, `moderate`, `severe`) to measure whether `VisualValidator` rejects corrupted samples without falsely rejecting clean ones:

```mermaid
flowchart LR
    A["Original Generated Panel<br/>(Clean Image + Scene Graph)"] --> B["Controlled Visual/Metadata Perturbation<br/>(6 Families x 3 Severities, Seeded)"]
    B --> C["Expected Outcome<br/>(Clean=PASS, Perturbed=FAIL)"]
    C --> D["Independent CV + OCR Verifier<br/>(VisualValidator)"]
    D --> E["PASS / FAIL / NEEDS_REVIEW"]
    E --> F["Reliability Metrics<br/>(Precision, Recall, F1, FAR, FRR)"]
    F --> G["Exportable JSON / API Report"]
```

| Perturbation Family | Perturbation Types | Verified Detection (Multi-Severity) |
| :--- | :--- | ---: |
| `instrument_geometry` | `needle_displacement`, `scale_reversal`, `metadata_gt_mismatch` | **9 / 9** (100.0%) |
| `semantic_labels` | `unit_label_substitution`, `missing_label` | **6 / 6** (100.0%) |
| `indicator_state` | `warning_indicator_color_change` | **3 / 3** (100.0%) |
| `visual_quality` | `low_contrast`, `occlusion` | **6 / 6** (100.0%) |
| `perspective_layout` | `perspective_distortion` | **2 / 3** (66.7%) |
| `adversarial_ambiguity` | `distractor_needle` | **3 / 3** (100.0%) |

- **Severe Suite (4 clean + 10 severe perturbations):** **`10 / 10` detected** (`Precision = 1.0000`, `Recall = 1.0000`, `F1 = 1.0000`, `FRR = 0.0000`, `FAR = 0.0000`, `NEEDS_REVIEW = 7.14%`).
- **Multi-Severity Sweep (4 clean + 30 perturbations across `mild` / `moderate` / `severe`):** **`29 / 30` detected** (`Precision = 1.0000`, `Recall = 0.9667`, `F1 = 0.9831`, `FRR = 0.0000`, `FAR = 0.0333`, `NEEDS_REVIEW = 2.94%`).
- *Honest Scope Note:* A 10-type curated perturbation suite tests known failure modes and does not by itself prove general robustness against arbitrary real-world camera artifacts. See [VISUAL_PERTURBATION_AND_VALIDATOR_RELIABILITY.md](docs/VISUAL_PERTURBATION_AND_VALIDATOR_RELIABILITY.md).

### Independent Unit-Label OCR Validation & Limitations (`src/validation/ocr_verifier.py`)
- Multi-font, multi-scale OpenCV normalized cross-correlation with HSV needle-pixel suppression returns explicit **`PASS`**, **`FAIL`**, or **`NEEDS_REVIEW`** statuses for `PSI`, `bar`, `kPa`, `°C`, and `°F`.
- **Empirical Benchmark on `batch_vtf_100` (315 gauges across 100 unwarped images):** **`303 PASS` (96.19%)**, **`11 NEEDS_REVIEW` (3.49%)**, **`1 FAIL` (0.32%)**, mean confidence **`0.8425`**.
- **Limitation:** OCR currently verifies analog gauge unit labels only; full OCR on tick numerals and digital LCD segments remains future work. See [OCR_VALIDATION_REPORT.md](docs/OCR_VALIDATION_REPORT.md).

---

## 7. Multimodal Evaluation Methodology & Verified Gemini Results

### 40-Image Stratified Evaluation (`gemini-3.5-flash-lite`)
- **Run ID:** `run_gemini_35_flash_lite_40` | **Batch:** `batch_vtf_100` | **Mode:** Real Gemini API (`is_mock=false`, zero GT leakage)
- **Sampling:** Deterministic stratified sample (`seed=2026`) of **40 unique tasks across 40 unique CV-validated images** (5 per each of 8 categories, covering all 4 difficulties).

| Metric | Value |
| :--- | :--- |
| Evaluated Tasks / Errors / Unparseable | **40 / 0 / 0** |
| Overall & Scored Accuracy | **60.0%** (24 / 40) |
| Numeric MAE / RMSE | **3.8906** / **6.6683** |
| Mean / Median Latency | **3,197.32 ms** / **3,049.07 ms** |
| Total Tokens | **44,017** |

| Category (`n=5` each) | Accuracy | Difficulty / Trap | Accuracy |
| :--- | ---: | :--- | ---: |
| `unit_identification` | **100.0%** (5/5) | `easy` (`n=12`) | **58.3%** (7/12) |
| `multiple_gauge_comparison` | **80.0%** (4/5) | `medium` (`n=8`) | **87.5%** (7/8) |
| `threshold_safety_zone` | **80.0%** (4/5) | `hard` (`n=10`) | **50.0%** (5/10) |
| `warning_indicator_detection` | **80.0%** (4/5) | `adversarial` (`n=10`) | **50.0%** (5/10) |
| `numeric_gauge_reading` | **60.0%** (3/5) | `distractor_needle` trap (`n=5`) | **20.0%** (1/5) |
| `spatial_relationship` | **60.0%** (3/5) | `dual_unit_scale` trap (`n=1`) | **100.0%** (1/1) |
| `adversarial_trap_interpretation` | **20.0%** (1/5) | `none` trap (`n=34`) | **64.7%** (22/34) |
| `tick_mark_interpretation` | **0.0%** (0/5) | — | — |

- **Preserved 5-Image Pilot:** `run_gemini_35_flash_lite_5` on `batch_gemini_5` (`80.0%`, `4/5`, mean latency `4.22 s`, `5,506` tokens) remains preserved in SQLite.
- **Second Cloud VLM Status:** OpenRouter (`nvidia/nemotron-3.5-super-vl:free` / `openrouter/free`) is supported via `OpenAICompatibleVLMClient` (`free` tier only), but `OPENROUTER_API_KEY` is not configured in the environment, so no second-model requests were run. See [GEMINI_40_IMAGE_EVALUATION.md](docs/GEMINI_40_IMAGE_EVALUATION.md) and [SECOND_MODEL_EVALUATION.md](docs/SECOND_MODEL_EVALUATION.md).

---

## 8. System Architecture & Technology Stack

```mermaid
flowchart TB
    UI["React 18 + Tailwind CSS + Plotly Dashboard<br/>(Overview, Dataset Explorer, Evaluations, Metrics, Compare)"]
    API["FastAPI Backend (/api/v1)<br/>Batches, Tasks, Eval Runner, Export, Concurrency Lock"]
    FAC["Task Factory<br/>(Pillow + NumPy + QuestionEngine)"]
    VAL["CV & OCR Validator<br/>(OpenCV + UnitLabelOCRVerifier)"]
    EVAL["VLM Evaluation & Scoring<br/>(Gemini / Ollama / OpenAI-Compatible / Mock)"]
    DB["SQLite (WAL) + Artifact & Export Store"]

    UI <-->|REST JSON + Static PNGs| API
    API --> FAC
    FAC --> VAL
    VAL --> EVAL
    FAC --> DB
    VAL --> DB
    EVAL --> DB
```

- **Backend:** Python 3.11+, FastAPI, Pydantic v2, Pillow, NumPy, OpenCV (`opencv-python-headless`), HTTPX, SQLite (WAL), Pytest.
- **Frontend:** React 18, Vite, Tailwind CSS, Plotly (`plotly.js-dist-min`), Lucide Icons, Vitest.

### Key Backend API Endpoints (`/api/v1`)
- `GET /api/v1/health` — Backend health and DB connectivity.
- `POST /api/v1/batches/generate` & `GET /api/v1/batches` — Generate/list synthetic panel batches.
- `GET /api/v1/tasks` & `GET /api/v1/tasks/{task_id}` — Paginated validated tasks & sanitized CV evidence (no GT leakage).
- `POST /api/v1/evaluations` & `GET /api/v1/evaluations/{run_id}/metrics` — Launch resumable evaluations and retrieve stratified metrics.
- `GET /api/v1/evaluations/compare` — Side-by-side multi-model comparison.
- `GET /api/v1/validation/mutation-metrics` — Visual perturbation & validator reliability report.
- `GET /api/v1/harbor/status` & `POST /api/v1/harbor/generate` — Harbor `0.25.0` task-package validation status, `pallets/click` baseline provenance, and package generation.
- `POST /api/v1/batches/{batch_id}/export` — Generate self-contained JSONL/CSV/PNG export bundles.

---

## 9. Installation & Running Locally (Windows)

### Prerequisites
- Python 3.11+
- Node.js 22+ and npm

### Backend Setup
```powershell
cd D:\Visual-Task-Factory
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```
- **Swagger / OpenAPI Docs:** `http://127.0.0.1:8000/docs`

### Frontend Setup
```powershell
cd D:\Visual-Task-Factory\frontend
npm ci
npm run dev
```
- **React Dashboard:** `http://127.0.0.1:5173`

### Environment Variables
Set keys in your OS environment or `.env` (never commit `.env` or real keys):
- `GEMINI_API_KEY` — Required for `gemini` provider (`gemini-3.5-flash-lite`).
- `OPENROUTER_API_KEY` / `GROQ_API_KEY` / `VLM_API_KEY` — Optional for second OpenAI-compatible free-tier vision models.

---

## 10. Testing, CI & Reproducibility

```powershell
# Backend (68 tests)
.\.venv\Scripts\python.exe -m pytest

# Frontend (3 tests + production build)
cd frontend
npm ci
npm test
npm run build
```

- **GitHub Actions CI (`.github/workflows/ci.yml`):** Automatically runs `pytest`, `npm ci`, `npm test`, and `npm run build` on Node.js 22 and Python 3.11 on every push/PR to `main`.
- **Reproduce 100-Image Dataset & Export Bundles:**
  ```powershell
  $env:PYTHONPATH="."
  .\.venv\Scripts\python.exe scripts\build_benchmark_100.py
  ```

---

## 11. Screenshots & Demo Video

- **Demo Script & Narration:** [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) | [docs/VIDEO_NARRATION.md](docs/VIDEO_NARRATION.md)
- **Screenshot Checklist:** [docs/SCREENSHOT_CHECKLIST.md](docs/SCREENSHOT_CHECKLIST.md)
- **Demo Video (`IndustrialVisionBench_Hackathon_Demo.mp4`):** *Narrated screenshot-based walkthrough (hosted video link placeholder — not stored in Git).*

---

## 12. Team Members — BytesBlaze

**Innodata Frontier AI Hackathon 2026 — Track 2: Visual Task Factory**
- **Rudhrashini M S** — Team Leader
- **Namisha D**
- **Dhanwanth DJ**
- **Sri Divya Dharshini V S**

See [HARBOR_INTEGRATION.md](docs/HARBOR_INTEGRATION.md) for Harbor `0.25.0` task architecture and `pallets/click` (`08b803c`) baseline provenance.

---

## 13. Known Limitations, Future Scope & License

- **Known Limitations:** `gemini-3.5-flash-lite` 40-image run is a 5-per-category stratified sample (`60.0%` accuracy, struggling on `tick_mark_interpretation` `0/5` and `distractor_needle` `1/5`); OCR covers gauge unit labels only; second cloud model awaits `OPENROUTER_API_KEY`.
- **Future Scope:** Full OCR on tick numerals and digital LCD segments, multi-model free-tier comparison on `batch_vtf_100`, and additional industrial/scientific domains via `BaseSceneGenerator`.
- **License:** [MIT License](LICENSE)
