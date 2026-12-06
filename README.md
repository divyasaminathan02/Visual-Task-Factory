# IndustrialVisionBench

**Deterministic Synthetic Visual Benchmark Generation, OpenCV Verification & Multimodal AI Evaluation Platform**

> **Innodata Frontier AI Hackathon 2026 — Track 2: Visual Task Factory**

---

## 1. Project Overview

**IndustrialVisionBench** is an end-to-end **Visual Task Factory** built for evaluating Vision-Language Models (VLMs) on **Industrial Instrument & Telemetry Panels**. Instead of relying on static, internet-scraped datasets, it programmatically synthesizes multi-element control panels, generates grounded visual reasoning questions, independently verifies rendered PNG pixels using OpenCV, evaluates multimodal models with strict zero-leakage isolation, and exports reproducible benchmark bundles.

---

## 2. Problem Statement & Why IndustrialVisionBench Is Needed

1. **Benchmark Contamination:** Static public VLM benchmarks are frequently memorized during pretraining.
2. **Ambiguous Ground Truth:** Crowdsourced annotations often contain label noise, boundary-straddling cases, or unanswerable prompts.
3. **Hidden Failure Modes in Industrial AI:** In manufacturing, energy, and aviation control rooms, misreading a reversed gauge scale, confusing a secondary reference needle for the primary needle, or misclassifying a safety zone can cause catastrophic operational errors.

IndustrialVisionBench addresses these gaps by generating **seeded, pixel-verified, adversarial-aware** tasks on demand.

---

## 3. Key Features

- **Deterministic Synthetic Panel Engine:** Bit-for-bit reproducible PNG + scene-graph generation (`PCG64` seeded RNG) across 4 difficulty tiers (`easy`, `medium`, `hard`, `adversarial`).
- **8 Visual Reasoning Categories:** Numeric reading, tick interpretation, unit identification, warning detection, spatial binding, multi-gauge comparison, safety-zone classification, and adversarial trap interpretation.
- **Independent OpenCV Pixel Verification:** Verifies primary & distractor needle angles, safety-zone arc HSV colors, major-tick counts, LED HSV states, LCD contrast/foreground ratio, warning readability, global contrast/sharpness, and perspective quad integrity before admitting tasks.
- **Controlled Minimal Pairs:** Paired images isolating a single gauge's numeric reading or safety-zone shift while keeping layout, lighting, and distortions identical.
- **Strict Ground-Truth Isolation:** `BaseVLMClient.predict(image_path, prompt)` receives only the PNG and question string; public API/UI endpoints strip `ground_truth`, `tolerance`, and `evidence`.
- **Pluggable VLM Adapters:** Google Gemini (`gemini-3.5-flash-lite`), Ollama (local VLMs), OpenAI-compatible endpoints (e.g., OpenRouter), and deterministic offline `mock` provider.
- **FastAPI + React/Tailwind/Plotly Dashboard:** Interactive dataset explorer, image zoom modal with sanitized CV evidence, evaluation launcher, stratified metrics, confusion matrices, and one-click export bundles.

---

## 4. System Architecture & End-to-End Workflow

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                React + Tailwind CSS + Plotly Dashboard                  │
│  Overview  │  Dataset Explorer  │  Evaluations  │  Metrics  │  Compare  │
└───────────────────────────────────┬─────────────────────────────────────┘
                                    │ REST / JSON + Static PNGs
┌───────────────────────────────────▼─────────────────────────────────────┐
│                        FastAPI Backend (/api/v1)                        │
│  Batches & Jobs │ Validated Tasks & CV │ Eval Runs (409 Lock) │ Export  │
└──────┬────────────────────┬───────────────────────┬─────────────────────┘
       │                    │                       │
┌──────▼──────┐     ┌───────▼───────┐       ┌───────▼────────┐
│ Task Factory│     │  CV & Logic   │       │ Eval & Scoring │
│(Pillow+NumPy│────▶│ Validator Gate│──────▶│(Adapters+Stats)│
│  +OpenCV)   │     │(OpenCV+NumPy) │       │(Gemini/Ollama) │
└──────┬──────┘     └───────┬───────┘       └───────┬────────┘
       │                    │                       │
       └────────────────────┴───────────────────────┘
                            │
              ┌─────────────▼─────────────┐
              │   SQLite (WAL) + Local    │
              │   Artifact & Export Store │
              └───────────────────────────┘
```

**End-to-End Workflow:**
1. **Synthesize:** `IndustrialPanelGenerator` renders a control panel PNG and `PanelSceneGraph` JSON from a seed and difficulty config.
2. **Question & GT:** `QuestionGenerator` derives typed `QuestionTask`s with independent `angle_to_value` math and ambiguity guards.
3. **CV Gate:** `TaskConsistencyGate` + `VisualValidator` inspect the rendered PNG pixels; only validated tasks (`is_valid=1`) enter the benchmark.
4. **Evaluate:** `EvaluationRunner` sends only `(image_path, prompt)` to the configured VLM provider and stores raw responses, parsed answers, latency, and token usage.
5. **Analyze & Export:** Metrics, confusion matrices, and failure cases render in the dashboard and export into self-contained bundles.

---

## 5. Eight Question Categories

1. `numeric_gauge_reading` — Read the primary red needle on an analog dial or numeric value on a digital LCD display.
2. `tick_mark_interpretation` — Determine the value of one minor tick interval or count subdivisions between major ticks.
3. `unit_identification` — Identify the primary measurement unit (`PSI`, `bar`, `kPa`, `°C`, `°F`) of a named gauge.
4. `warning_indicator_detection` — Detect active/inactive annunciator warning tiles (`OVERPRESSURE`, `HIGH TEMP`, `LOW FLOW`, `VALVE FAULT`).
5. `spatial_relationship` — Resolve spatial ordering and adjacency (e.g., LED immediately to the right of a named LED, or ordinal gauge position).
6. `multiple_gauge_comparison` — Compare same-unit gauges (with tie-breaking gap guard) or count gauges in the `danger` zone.
7. `threshold_safety_zone` — Classify a gauge reading into `safe` (green), `caution` (amber), or `danger` (red).
8. `adversarial_trap_interpretation` — Read gauges with reversed scales and/or blue distractor reference needles.

---

## 6. Synthetic Dataset Generation, Ground Truth & CV Verification

- **Verified 100-Image Standard Suite (`batch_vtf_100`):**
  - `100` distinct images generated deterministically (seeds `2000–2089` + `5` minimal pairs `3000–3004`), **`100 / 100` passed OpenCV validation**.
  - **`641` validated questions** across all 4 difficulties (`easy`: `171`, `medium`: `182`, `hard`: `144`, `adversarial`: `144`) and all 8 categories.
- **Adversarial Test Cases:**
  - `reversed_scale` (counter-clockwise increasing scale)
  - `distractor_needle` (secondary blue reference needle alongside primary red needle)
  - `dual_unit_scale` (outer primary scale + concentric inner converted numeric tick ring)
  - `closely_spaced_ticks` (10 minor subdivisions per major tick)
  - `similar_gauges` (identical-range/unit multi-gauge panels differentiated by `#1`–`#4`)
  - `perspective_glare` (radial glare, Gaussian sensor noise, brightness/contrast shift, and perspective homography)
- **Independent Ground Truth & Ambiguity Guards:**
  - `angle_to_value(...)` independently recomputes gauge values from needle angle and scale geometry.
  - Boundary guard rejects `threshold_safety_zone` tasks within `1.5%` of zone borders; gap guard rejects near-tie comparisons (`< 2 * tolerance`); unique-label guard prevents ambiguous references.
- **OpenCV Pixel Gates & Independent OCR (`src/validation/cv_verifier.py`, `ocr_verifier.py`):**
  - Primary needle angle (`<= 5.0°`) & distractor needle angle (`<= 6.5°`) via radial HSV histograms, safety-zone arc HSV verification (`0.785r`), major-tick radial peak counting (`0.73r`), dial occlusion ratio (`>= 0.45`), gauge label-plate presence, LED median HSV classification, LCD local contrast & phosphor pixel ratio, warning tile HSV readability, global Michelson contrast (`>= 0.35`), Laplacian sharpness (`>= 25.0`), and perspective quad integrity (`>= 0.70` area ratio).
  - **Independent Unit-Label OCR (`UnitLabelOCRVerifier`):** Multi-font, multi-scale normalized cross-correlation with HSV needle-suppression returning explicit `PASS` / `FAIL` / `NEEDS_REVIEW` statuses for `PSI`, `bar`, `kPa`, `°C`, and `°F`. Across all **315 gauges** in `batch_vtf_100`: **`303 PASS` (96.19%)**, **`11 NEEDS_REVIEW` (3.49%)**, **`1 FAIL` (0.32%)**, mean confidence `0.8425`.

### Industrial Visual Perturbation & Validator Reliability Framework (`src/validation/mutation_testing.py`)

Unlike conventional **source-code mutation testing** (which injects syntactic operators into program code to test unit-test coverage), our **Visual Perturbation & Validator Reliability Framework** injects controlled, seeded visual and metadata defects into paired `(image, PanelSceneGraph)` artifacts across **6 defect families** (`instrument_geometry`, `semantic_labels`, `indicator_state`, `visual_quality`, `perspective_layout`, `adversarial_ambiguity`) and **3 severities** (`mild`, `moderate`, `severe`), measuring whether `VisualValidator` rejects corrupted samples without falsely rejecting clean ones:

```mermaid
flowchart LR
    A["Original Generated Panel<br/>(Clean Image + Scene Graph)"] --> B["Controlled Visual/Metadata Perturbation<br/>(6 Families x 3 Severities, Seeded)"]
    B --> C["Expected Outcome<br/>(Clean=PASS, Perturbed=FAIL)"]
    C --> D["Independent CV + OCR Verifier<br/>(VisualValidator)"]
    D --> E["PASS / FAIL / NEEDS_REVIEW"]
    E --> F["Reliability Metrics<br/>(Precision, Recall, F1, FAR, FRR)"]
    F --> G["Exportable JSON / API Report"]
```

- **Severe Suite (4 clean + 10 perturbations):** **`10 / 10` detected** (`Precision = 1.0000`, `Recall = 1.0000`, `F1 = 1.0000`, `FRR = 0.0000`, `FAR = 0.0000`, `NEEDS_REVIEW = 7.14%`).
- **Multi-Severity Sweep (4 clean + 30 perturbations across `mild` / `moderate` / `severe`):** **`29 / 30` detected** (`Precision = 1.0000`, `Recall = 0.9667`, `F1 = 0.9831`, `FRR = 0.0000`, `FAR = 0.0333`, `NEEDS_REVIEW = 2.94%`). Only mild `perspective_distortion` (`inset=0.08`) passed because `> 70%` of the warped quad remained intact. See [VISUAL_PERTURBATION_AND_VALIDATOR_RELIABILITY.md](docs/VISUAL_PERTURBATION_AND_VALIDATOR_RELIABILITY.md).

---

## 7. VLM Integration, Scoring & Pilot Evaluation Results

### Provider Architecture (`src/evaluation/adapters.py`)
- `gemini`: Google Gemini OpenAI-compatible vision endpoint (`https://generativelanguage.googleapis.com/v1beta/openai/chat/completions`, key read strictly from `GEMINI_API_KEY`).
- `ollama`: Local open-weight VLMs via `/api/chat`.
- `openai_compatible`: Any OpenAI-compatible vision API (e.g., OpenRouter) using `os.environ[api_key_env]`.
- `mock`: Offline deterministic simulator for CI/testing.

### Scoring & Metrics (`src/evaluation/parser.py`, `scoring.py`, `metrics.py`)
- Unambiguous parsing marks multi-number or conflicting responses as `AMBIGUOUS` rather than guessing.
- Scoring dispatches on `AnswerType` and `ScoringFormat` (`numeric_tolerance`, `exact_match`, `case_insensitive_exact`, `set_match`).
- Reports `overall_accuracy`, `scored_accuracy`, `error_rate`, `unparseable_rate`, `numeric_mae`, `numeric_rmse`, stratified accuracies with sample sizes, minimal-pair `distinguished_rate`, and confusion matrices with an explicit `__UNKNOWN__` column.

### Real Model Evaluations (`gemini-3.5-flash-lite`)

#### A. 40-Image Stratified Benchmark (`batch_vtf_100`, `run_gemini_35_flash_lite_40`, `is_mock=false`)
Deterministic stratified sample (`seed=2026`, **40 unique tasks across 40 unique CV-validated images**, 5 per each of the 8 categories, covering all 4 difficulties):

- **Overall & Scored Accuracy:** **`60.0%`** (`24 / 40`), `0` API errors, `0` unparseable responses
- **Mean / Median Latency:** `3.20 s` (`3,197.32 ms`) / `3.05 s` (`3,049.07 ms`) | **Total Tokens:** `44,017` | **Numeric MAE / RMSE:** `3.8906` / `6.6683`
- **Category Accuracy (`n=5` each):** `unit_identification` **100%** (`5/5`), `multiple_gauge_comparison` **80%** (`4/5`), `threshold_safety_zone` **80%** (`4/5`), `warning_indicator_detection` **80%** (`4/5`), `numeric_gauge_reading` **60%** (`3/5`), `spatial_relationship` **60%** (`3/5`), `adversarial_trap_interpretation` **20%** (`1/5`), `tick_mark_interpretation` **0%** (`0/5`).
- **Difficulty Accuracy:** `easy` `58.3%` (`7/12`), `medium` `87.5%` (`7/8`), `hard` `50.0%` (`5/10`), `adversarial` `50.0%` (`5/10`).
- **Trap Accuracy:** `none` `64.7%` (`22/34`), `dual_unit_scale` `100.0%` (`1/1`), `distractor_needle` `20.0%` (`1/5`).
- Full breakdown: [GEMINI_40_IMAGE_EVALUATION.md](docs/GEMINI_40_IMAGE_EVALUATION.md).

#### B. 5-Image Pilot (`batch_gemini_5`, `run_gemini_35_flash_lite_5`, `is_mock=false`)
- **Overall Accuracy:** **`80.0%`** (`4 / 5`), `0` API errors, `0` unparseable responses | **Mean Latency:** `4.22 s` | **Total Tokens:** `5,506`

### Failure Analysis & Known Limitations
1. **Fine Minor-Tick & Adversarial Vulnerability:** Across the 40-image stratified run, `gemini-3.5-flash-lite` scored `0/5` on `tick_mark_interpretation` (misestimating fractional steps like `2.5`, `7.5`, `12.5`) and `1/5` (`20.0%`) on `distractor_needle` traps.
2. **OCR Scope:** Independent OCR verifies analog gauge unit labels (`PSI`, `bar`, `kPa`, `°C`, `°F`), while full OCR on tick numerals and digital LCD segments remains future work.
3. **Second Real Cloud Model Pending:** OpenRouter (`nvidia/nemotron-3.5-super-vl:free` / `openrouter/free`) is supported via `OpenAICompatibleVLMClient` and awaits `OPENROUTER_API_KEY` configuration (see [SECOND_MODEL_EVALUATION.md](docs/SECOND_MODEL_EVALUATION.md)).

---

## 8. Technology Stack & Repository Structure

- **Backend:** Python 3.11+, FastAPI, Pydantic v2, Pillow, NumPy, OpenCV (`opencv-python-headless`), HTTPX, SQLite (WAL), Pytest.
- **Frontend:** React 18, Vite, Tailwind CSS, Plotly (`plotly.js-dist-min`), Lucide Icons, Vitest.

```text
Visual-Task-Factory/
├── .env.example                    # Placeholder environment variables (no secrets)
├── .gitignore
├── LICENSE
├── README.md
├── pyproject.toml
├── requirements.txt
├── .github/workflows/ci.yml        # GitHub Actions CI (Pytest + Vitest + Vite build)
├── docs/
│   ├── ARCHITECTURE.md             # 5-layer system architecture
│   ├── BASELINE_AUDIT.md           # Verified DB & artifact baseline
│   ├── COMPETITIVE_ADVANTAGES.md   # Key differentiators for Track 2
│   ├── DATASET_QUALITY_REPORT.md   # 315-gauge GT & prompt diversity audit
│   ├── DEMO_SCRIPT.md              # 3-5 minute presentation & demo script
│   ├── FINAL_STATUS.md             # Track 2 compliance & status matrix
│   ├── HACKATHON_SUBMISSION.md     # Track 2 submission summary
│   ├── MODEL_EVALUATION_REPORT.md  # Pilot Gemini results & 40-image stratified plan
│   ├── SCREENSHOT_CHECKLIST.md     # Manual screenshot checklist
│   ├── VIDEO_NARRATION.md          # Timed 3-5 minute video narration script
│   └── VISUAL_MUTATION_REPORT.md   # 10-mutation OpenCV benchmark report
├── scripts/
│   └── build_benchmark_100.py      # Reproducible 100-image benchmark & export generator
├── src/
│   ├── api/                        # FastAPI app, routes, DI, concurrency lock & sanitized schemas
│   ├── core/                       # AppConfig, DeterministicRNG & Pydantic schemas
│   ├── evaluation/                 # VLM adapters, parser, scorer, metrics & EvaluationRunner
│   ├── factory/                    # Panel generator, drawing primitives, templates & QuestionGenerator
│   ├── storage/                    # SQLite DatabaseManager, ArtifactStore & export bundle generator
│   └── validation/                 # OpenCV VisualValidator & TaskConsistencyGate
├── tests/                          # Pytest suites (56 tests across Phases 1–5)
└── frontend/
    ├── package.json
    ├── vite.config.js              # /api proxy + Plotly manualChunks splitting
    ├── tailwind.config.js
    └── src/
        ├── api/client.js
        ├── components/             # Sidebar, StatCard, StatusBadge, StateBanner, PlotlyChart, TaskModal
        ├── pages/                  # OverviewPage, DatasetPage, EvaluationsPage, MetricsPage, ComparePage
        └── tests/                  # Vitest suite (3 tests)
```

---

## 9. Installation & Running Locally

### Prerequisites
- Python 3.11+
- Node.js 20+ and npm

### Backend Setup
```powershell
cd D:\Visual-Task-Factory
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```
- **Swagger / OpenAPI Documentation:** `http://127.0.0.1:8000/docs`

### Frontend Setup
```powershell
cd D:\Visual-Task-Factory\frontend
npm install
npm run dev
```
- **React Dashboard:** `http://127.0.0.1:5173`

### Environment Variables
Copy `.env.example` or set variables in your OS environment (never commit `.env` or real keys):
- `GEMINI_API_KEY`: Required for `gemini` provider (`gemini-3.5-flash-lite`).
- `OPENROUTER_API_KEY` / `GROQ_API_KEY` / `VLM_API_KEY`: Optional for second OpenAI-compatible vision providers.

---

## 10. Reproducibility, Dataset Export & Running Tests

### Reproduce the 100-Image Dataset & Export Bundles
```powershell
$env:PYTHONPATH="."
.\.venv\Scripts\python.exe scripts\build_benchmark_100.py
```
Or export any batch via API:
```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/v1/batches/batch_vtf_100/export
```
Exported bundles (`data/exports/<batch_id>_export/`) include `manifest.json`, `metadata.jsonl`, `ground_truth.jsonl`, `validation_reports.jsonl`, `predictions.jsonl`, `metrics.json`, `summary.csv`, and `images/*.png` with zero credentials.

### Run All Tests & Production Build
```powershell
# Backend (58 tests)
.\.venv\Scripts\python.exe -m pytest

# Frontend (3 tests + production build)
cd frontend
npm test
npm run build
```

GitHub Actions CI (`.github/workflows/ci.yml`) automatically runs Pytest, Vitest, and `npm run build` on every push and pull request to `main`.

---

## 11. Screenshots & Demo

- **Demo Script & Narration:** [docs/DEMO_SCRIPT.md](file:///d:/Visual-Task-Factory/docs/DEMO_SCRIPT.md) | [docs/VIDEO_NARRATION.md](file:///d:/Visual-Task-Factory/docs/VIDEO_NARRATION.md)
- **Screenshot Checklist:** [docs/SCREENSHOT_CHECKLIST.md](file:///d:/Visual-Task-Factory/docs/SCREENSHOT_CHECKLIST.md)
- *Screenshots & Demo Video:* Pending manual capture from `http://127.0.0.1:5173` (no fabricated screenshots or placeholder URLs included).

---

## 12. Security, Future Improvements & License

- **Security & Privacy:** API keys are read strictly from backend environment variables, redacted from transport errors, and never stored in SQLite, JSON exports, or frontend code. Public task/validation endpoints never expose `ground_truth`, `tolerance`, or `evidence`.
- **Future Improvements:** Full OCR verification of rendered text/digits, multi-model cloud comparison on `batch_vtf_100`, and additional synthetic domains (e.g., adversarial engineering charts) via `BaseSceneGenerator`.
- **License:** [MIT License](file:///d:/Visual-Task-Factory/LICENSE)
