# IndustrialVisionBench
### A Reproducible Visual Task Factory for Industrial AI

<p align="center">

**Generate. Verify. Evaluate. Benchmark.**

An end-to-end platform for deterministic industrial visual-task generation, independent computer-vision validation, Harbor-compatible task packaging, and multimodal AI evaluation.

</p>

<p align="center">

![Innodata Hackathon](https://img.shields.io/badge/Innodata_Frontier_AI_Hackathon-2026-f59e0b?style=for-the-badge)
![Track 2](https://img.shields.io/badge/Track-02%20Visual%20Task%20Factory-2563eb?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776ab?style=for-the-badge&logo=python&logoColor=white)
![Harbor](https://img.shields.io/badge/Harbor-0.25.0-0f766e?style=for-the-badge)
![Docker](https://img.shields.io/badge/Docker-29.8.2-2496ed?style=for-the-badge&logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-16a34a?style=for-the-badge)

</p>

<p align="center">

**Team BytesBlaze**  
Innodata Frontier AI Hackathon 2026 · Track 2 — Visual Task Factory

</p>

---

## 1. Project at a Glance

IndustrialVisionBench is a reproducible Visual Task Factory designed to generate, validate, package, and evaluate industrial instrument-panel reasoning tasks.

Rather than depending exclusively on static, manually annotated image datasets, the platform programmatically creates synthetic industrial instrument and telemetry panels. It derives structured visual questions from known scene parameters, independently verifies rendered images using OpenCV and unit-label OCR, and evaluates Vision-Language Models (VLMs) without exposing reference answers to the models.

The validated tasks can then be transformed into standardized **Harbor 0.25.0 task packages**, built and executed in Docker, with positive and negative verifier checks.

The result is an end-to-end benchmark workflow that makes visual AI evaluation more controlled, reproducible, inspectable, and measurable.

### Core capabilities

- Deterministic synthetic industrial-panel generation.
- Eight categories of visual reasoning tasks.
- Four difficulty levels, including adversarial scenarios.
- Independent OpenCV and unit-label OCR validation.
- Ground-truth isolation during model evaluation.
- Visual perturbation and validator reliability testing.
- Harbor-compatible task generation and Docker execution.
- Full-stack dashboard for dataset inspection and model analytics.

### Verified implementation snapshot

| Component | Verified result |
|---|---:|
| Synthetic image dataset | 100 images |
| OpenCV image validation | 100/100 passed |
| Generated benchmark questions | 641 |
| Visual reasoning categories | 8 |
| Difficulty levels | 4 |
| Harbor task packages | 8 |
| Harbor lint findings | 0 |
| Docker task builds | 8/8 passed |
| Oracle verification | 8/8 Reward 1.0 |
| No-Operation verification | 8/8 Reward 0.0 |
| Backend tests | 68 passed |
| Frontend tests | 3 passed |
| Gemini evaluation | 24/40 correct (60%) |

---

## 2. The Problem We Address

Visual AI systems are increasingly used to interpret complex visual information. However, evaluating their reliability requires more than simply providing images and checking whether a model produces an answer.

Three important challenges motivate this project.

### 2.1 Benchmark contamination

Static public benchmarks may overlap with information encountered during model pretraining. This can make evaluation results less representative of genuine visual reasoning ability.

### 2.2 Ambiguous ground truth

Manually annotated datasets can contain inconsistent labels, unclear visual references, boundary-straddling measurements, and questions that do not have a sufficiently unambiguous answer.

### 2.3 Hidden industrial reasoning failures

Industrial instrument panels contain subtle visual details. A model may:

- Misread a reversed gauge scale.
- Follow a distractor reference needle instead of the primary needle.
- Misinterpret minor tick subdivisions.
- Confuse measurement units.
- Miss an active warning indicator.
- Incorrectly classify a measurement against a safety threshold.

Such mistakes can be important in manufacturing, energy, and other industrial monitoring environments.

### Our approach

IndustrialVisionBench addresses these challenges through seeded synthetic generation, independently validated visual ground truth, controlled adversarial scenarios, and reproducible task execution.

---

## 3. How IndustrialVisionBench Works

The platform follows a six-stage workflow.

```mermaid
flowchart TD
    A["Configure Scene Parameters"] --> B["Generate Industrial Panels"]
    B --> C["Generate Questions and Ground Truth"]
    C --> D["Independent OpenCV + OCR Validation"]
    D --> E{"Validation Passed?"}
    E -->|No| F["Reject or Review Task"]
    E -->|Yes| G["Create Harbor Task Package"]
    G --> H["Build and Execute in Docker"]
    H --> I["Run Oracle and Negative Verification"]
    I --> J["Evaluate Vision-Language Models"]
    J --> K["Analyze Metrics and Failure Patterns"]
    K --> L["Export Reproducible Benchmark Artifacts"]
```

| Stage | What happens | Output |
|---|---|---|
| Configure | Define scene parameters, seeds, categories and difficulty | Reproducible configuration |
| Generate | Render synthetic industrial instrument panels | PNG images and scene graphs |
| Build tasks | Derive questions and mathematically grounded reference answers | Structured visual tasks |
| Verify | Run independent OpenCV and OCR checks | Validation evidence |
| Package and execute | Convert validated tasks into Harbor packages and execute in Docker | Standardized task artifacts and verifier results |
| Evaluate | Run VLMs and analyze their predictions | Accuracy, numeric error, latency and failure metrics |

Every admitted task retains its source image, specification, reference answer, provenance, and verification information.

---

## 4. Eight Visual Reasoning Categories

IndustrialVisionBench supports eight distinct task categories.

| No. | Category | Task description |
|---:|---|---|
| 1 | `numeric_gauge_reading` | Read the primary red needle on an analog dial or a numeric value on a digital LCD display. |
| 2 | `tick_mark_interpretation` | Determine the value of a minor-tick interval or count subdivisions between major ticks. |
| 3 | `unit_identification` | Identify the measurement unit of a named gauge, such as PSI, bar, kPa, °C or °F. |
| 4 | `warning_indicator_detection` | Detect active and inactive warning indicators such as OVERPRESSURE, HIGH TEMP, LOW FLOW and VALVE FAULT. |
| 5 | `spatial_relationship` | Resolve spatial ordering, adjacency and relative positions of gauges and indicators. |
| 6 | `multiple_gauge_comparison` | Compare same-unit gauges or count gauges within a danger zone. |
| 7 | `threshold_safety_zone` | Classify readings into safe, caution or danger regions. |
| 8 | `adversarial_trap_interpretation` | Interpret reversed scales and distractor reference needles without confusing them with the primary reading. |

### Difficulty configuration

Tasks are generated across four difficulty levels:

- **Easy:** Direct visual interpretation.
- **Medium:** Requires combining multiple visual details.
- **Hard:** More complex scales, layouts or reasoning requirements.
- **Adversarial:** Deliberately introduces misleading visual conditions and distractors.

---

## 5. Deterministic Synthetic Dataset Generation

The generation engine uses Python, Pillow, NumPy and seeded PCG64 random-number generation to create reproducible industrial panels.

### Standard benchmark: `batch_vtf_100`

| Dataset property | Result |
|---|---:|
| Distinct generated images | 100 |
| Standard generation seeds | 2000–2089 |
| Additional minimal pairs | 5 |
| Minimal-pair seeds | 3000–3004 |
| OpenCV validation | 100/100 passed |
| Validated questions | 641 |

### Question distribution by difficulty

| Difficulty | Number of questions |
|---|---:|
| Easy | 171 |
| Medium | 182 |
| Hard | 144 |
| Adversarial | 144 |
| **Total** | **641** |

### Controlled visual variations

The generation pipeline supports scenarios including:

- Reversed gauge scales.
- Distractor reference needles.
- Dual-unit concentric scales.
- Closely spaced tick marks.
- Similar-looking gauges.
- Perspective distortion and glare.
- Gaussian noise and contrast variations.

### Controlled minimal pairs

Minimal pairs allow the benchmark to isolate a specific visual change while holding other scene characteristics constant.

For example, two panels can preserve their layout and lighting while changing a gauge reading or safety-zone position. This helps examine whether a model responds to the intended visual difference rather than unrelated scene variations.

---

## 6. Independent Computer-Vision Validation

A generated question should not be admitted into a benchmark merely because the generation pipeline produced an expected answer.

IndustrialVisionBench uses an independent OpenCV validation layer to inspect the rendered image and compare measurable visual properties with the scene specification.

### Validation checks

- Primary and distractor needle-angle consistency.
- Safety-zone arc colour verification.
- Major tick-mark detection.
- Dial occlusion ratio.
- Gauge label-plate presence.
- LED indicator colour and state.
- LCD contrast and foreground ratio.
- Warning-indicator readability.
- Image contrast and sharpness.
- Perspective quadrilateral integrity.

### Important validation thresholds

| Validation property | Configured threshold |
|---|---:|
| Primary needle-angle error | ≤ 5.0° |
| Distractor needle-angle error | ≤ 6.5° |
| Dial occlusion ratio | ≥ 0.45 |
| Michelson contrast | ≥ 0.35 |
| Laplacian sharpness | ≥ 25.0 |
| Perspective quad area ratio | ≥ 0.70 |

### Ground-truth and ambiguity safeguards

The question engine independently recomputes gauge readings using `angle_to_value(...)` and scale geometry.

Additional safeguards reject:

- Safety-zone questions too close to threshold boundaries (within 1.5%).
- Near-tie gauge comparisons with insufficient separation.
- Ambiguous visual references and non-unique labels.

These mechanisms reduce the risk of admitting visually ambiguous or incorrectly labelled tasks.

---

## 7. Unit-Label OCR Verification

IndustrialVisionBench includes a dedicated unit-label verifier in:

`src/validation/ocr_verifier.py`

It uses multi-font, multi-scale OpenCV normalized cross-correlation with HSV needle-pixel suppression.

Supported unit labels:

`PSI` · `bar` · `kPa` · `°C` · `°F`

The verifier returns one of three outcomes:

- `PASS`
- `FAIL`
- `NEEDS_REVIEW`

### Verified OCR results

Evaluation on `batch_vtf_100` covered 315 analog gauges across 100 unwarped images.

| Result | Count | Percentage |
|---|---:|---:|
| PASS | 303 | 96.19% |
| NEEDS_REVIEW | 11 | 3.49% |
| FAIL | 1 | 0.32% |
| Mean confidence | — | 0.8425 |

**Current limitation:** OCR validation currently covers analog gauge unit labels. Full OCR verification of tick numerals and digital LCD segments remains future work.

---

## 8. Visual Perturbation and Validator Reliability

A benchmark validator must itself be tested. Otherwise, it is difficult to know whether it reliably rejects corrupted visual tasks.

IndustrialVisionBench implements a controlled visual perturbation framework in:

`src/validation/mutation_testing.py`

Unlike conventional source-code mutation testing, this framework introduces seeded visual and metadata defects into paired image and `PanelSceneGraph` artifacts.

### Six defect families

| Defect family | Examples |
|---|---|
| Instrument geometry | Needle displacement, scale reversal, ground-truth metadata mismatch |
| Semantic labels | Unit-label substitution, missing labels |
| Indicator state | Warning-indicator colour changes |
| Visual quality | Low contrast, occlusion |
| Perspective layout | Perspective distortion |
| Adversarial ambiguity | Distractor needles |

Each family is examined across mild, moderate and severe perturbation levels.

### Multi-severity verification results

| Metric | Result |
|---|---:|
| Clean samples | 4 |
| Perturbed samples | 30 |
| Detected perturbations | 29/30 |
| Precision | 1.0000 |
| Recall | 0.9667 |
| F1 score | 0.9831 |
| False Rejection Rate | 0.0000 |
| False Acceptance Rate | 0.0333 |
| NEEDS_REVIEW rate | 2.94% |

### Severe perturbation suite

| Metric | Result |
|---|---:|
| Severe perturbations detected | 10/10 |
| Precision | 1.0000 |
| Recall | 1.0000 |
| F1 score | 1.0000 |
| False Rejection Rate | 0.0000 |
| False Acceptance Rate | 0.0000 |

**Scope note:** These are results from controlled, curated perturbation suites. They demonstrate detection performance for the tested failure modes, not universal robustness against arbitrary real-world camera conditions.

---

## 9. Harbor 0.25.0 Visual Task Factory

A central part of the Track 2 implementation is the integration of Harbor into the visual-task generation workflow.

IndustrialVisionBench converts independently CV-validated tasks into standardized Harbor-compatible task packages.

### Upstream repository and provenance

The implementation uses the designated upstream repository:

**Repository:** [pallets/click](https://github.com/pallets/click)

**Verified baseline commit:**

`08b803cf32ceb2ae6a772c62d5da42757a897d44`

The baseline provenance is recorded in:

`upstream/PROVENANCE.json`

### Harbor integration details

| Component | Implementation |
|---|---|
| Harbor version | 0.25.0 |
| Schema version | 1.4 |
| Task generation | `src/harbor_factory/generator.py` |
| Package validation | `src/harbor_factory/validator.py` |
| Execution | Docker |
| Environment mode | Separate |
| Answer artifact | `/app/answer.txt` |

### Generated task package structure

Each standardized package contains the necessary task instructions, execution environment, solution and verifier components.

```text
harbor_tasks/
└── generated_task/
    ├── task.toml
    ├── instruction.md
    ├── README.md
    ├── environment/
    │   ├── Dockerfile
    │   └── panel.png
    ├── solution/
    │   └── solve.sh
    ├── tests/
    │   ├── Dockerfile
    │   ├── test.sh
    │   └── test_outputs.py
    └── manifest / provenance
```

### Harbor generation and validation

The factory exposes two API endpoints:

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/harbor/status` | Inspect Harbor integration and package status |
| `POST /api/v1/harbor/generate` | Generate standardized Harbor task packages |

### Verified Harbor execution

Eight packages were generated, one for each visual reasoning category.

| Verification | Result |
|---|---:|
| Generated Harbor packages | 8 |
| Harbor lint findings | 0 |
| Package/schema validation | 8/8 passed |
| Ground-truth isolation | 8/8 passed |
| Oracle positive verification | 8/8 passed |
| Negative-answer rejection | 8/8 passed |
| Docker builds | 8/8 passed |
| Oracle exceptions | 0 |
| No-Operation exceptions | 0 |

### Oracle and No-Operation results

| Agent | Expected behaviour | Verified result |
|---|---|---|
| Oracle | Uses the correct reference solution | 8/8 tasks, Reward 1.0 |
| No-Operation | Does not provide the correct solution | 8/8 tasks, Reward 0.0 |

These checks demonstrate both positive solution acceptance and negative answer rejection across the generated task packages.

---

## 10. Vision-Language Model Evaluation

IndustrialVisionBench supports multimodal evaluation through a modular VLM adapter and scoring workflow.

The evaluation process sends the model only the source image and question. Reference answers, tolerance values and internal validation evidence are excluded from model-facing inputs.

### Ground-truth isolation

The model interface follows:

`BaseVLMClient.predict(image_path, prompt)`

The public task API and UI also sanitize internal reference fields.

This separation helps prevent evaluation leakage and ensures that model predictions are compared against reference answers only after inference.

### Verified Gemini evaluation

**Model:** `gemini-3.5-flash-lite`  
**Run ID:** `run_gemini_35_flash_lite_40`  
**Dataset:** `batch_vtf_100`  
**Sampling seed:** `2026`

The evaluation used a deterministic stratified sample of 40 unique tasks across 40 unique CV-validated images, with five tasks from each of the eight categories.

### Overall results

| Metric | Verified result |
|---|---:|
| Tasks evaluated | 40 |
| Correct predictions | 24 |
| Overall accuracy | 60.0% |
| Request errors | 0 |
| Unparseable responses | 0 |
| Numeric MAE | 3.8906 |
| Numeric RMSE | 6.6683 |
| Mean latency | 3,197.32 ms |
| Median latency | 3,049.07 ms |
| Total tokens | 44,017 |

### Accuracy by visual task category

| Category | Correct | Accuracy |
|---|---:|---:|
| Unit identification | 5/5 | 100% |
| Multiple gauge comparison | 4/5 | 80% |
| Threshold safety zone | 4/5 | 80% |
| Warning indicator detection | 4/5 | 80% |
| Numeric gauge reading | 3/5 | 60% |
| Spatial relationship | 3/5 | 60% |
| Adversarial trap interpretation | 1/5 | 20% |
| Tick mark interpretation | 0/5 | 0% |

### Accuracy by difficulty

| Difficulty | Correct | Accuracy |
|---|---:|---:|
| Easy | 7/12 | 58.3% |
| Medium | 7/8 | 87.5% |
| Hard | 5/10 | 50.0% |
| Adversarial | 5/10 | 50.0% |

### What the results reveal

The evaluation highlights meaningful differences in model performance across visual reasoning categories.

- Unit identification achieved the strongest result in this sample.
- Multiple-gauge comparison, threshold classification and warning detection each achieved 80%.
- Tick-mark interpretation remained a significant weakness.
- Adversarial interpretation also showed substantial difficulty, particularly with distractor needles.

These results help identify where additional visual reasoning improvements and more targeted benchmark scenarios are needed.

### Earlier five-image pilot

A separate pilot evaluation is preserved in the project database:

| Metric | Result |
|---|---:|
| Evaluated tasks | 5 |
| Accuracy | 80% (4/5) |
| Mean latency | 4.22 seconds |
| Total tokens | 5,506 |

The pilot is separate from the 40-image stratified evaluation and should not be treated as the same experiment.

### Multi-model evaluation status

The platform supports OpenAI-compatible VLM integrations. OpenRouter integration is available, but a second-model evaluation was not executed because `OPENROUTER_API_KEY` was not configured during the reported evaluation.

---

## 11. Full-Stack Dashboard

IndustrialVisionBench includes a web-based evaluation workspace built with React, Tailwind CSS and Plotly, backed by a FastAPI service.

The dashboard organizes the benchmark workflow into dedicated areas.

| Dashboard section | Functionality |
|---|---|
| Overview | Batch status, generated tasks, validation and evaluation summaries |
| Dataset Explorer | Inspect generated images, task categories and validation status |
| Task Inspection | View source images, questions, metadata and sanitized validation evidence |
| Evaluations | Launch and inspect model evaluation runs |
| Metrics | Examine accuracy, numeric errors, latency and token usage |
| Model Comparison | Compare evaluation results across available model runs |
| Harbor | Inspect task-package generation and Harbor validation status |

The dashboard provides a single interface for understanding both benchmark quality and model performance.

---

## 12. System Architecture

The architecture separates scene generation, independent verification, task packaging, model inference and result storage.

```mermaid
flowchart TB
    USER["User / Researcher"]

    UI["React 18 Dashboard<br/>Tailwind CSS + Plotly"]
    API["FastAPI Backend<br/>REST API"]

    FACTORY["Synthetic Task Factory<br/>Pillow + NumPy + Question Engine"]
    VALIDATOR["Independent CV + OCR<br/>OpenCV + UnitLabelOCRVerifier"]
    HARBOR["Harbor Factory<br/>Harbor 0.25.0"]
    DOCKER["Docker Execution<br/>Harbor Runner + Verifiers"]
    VLM["VLM Evaluation<br/>Gemini / Compatible Adapters"]
    DB["SQLite WAL<br/>Tasks + Runs + Metrics + Artifacts"]

    USER --> UI
    UI <--> API
    API --> FACTORY
    FACTORY --> VALIDATOR
    VALIDATOR --> HARBOR
    HARBOR --> DOCKER
    VALIDATOR --> VLM
    FACTORY --> DB
    VALIDATOR --> DB
    DOCKER --> DB
    VLM --> DB
    DB --> API
```

### Technology stack

| Layer | Technologies |
|---|---|
| Programming language | Python 3.11+ |
| Synthetic generation | Pillow, NumPy |
| Computer vision | OpenCV |
| OCR verification | OpenCV normalized cross-correlation |
| Backend | FastAPI, Pydantic |
| Data storage | SQLite with WAL |
| Task packaging | Harbor 0.25.0 |
| Container execution | Docker |
| Frontend | React 18, Vite |
| UI styling | Tailwind CSS |
| Data visualization | Plotly |
| Model evaluation | Gemini API, modular VLM adapters |
| Backend testing | Pytest |
| Frontend testing | Vitest |
| CI | GitHub Actions |

---

## 13. Backend API

The FastAPI backend exposes endpoints for the main benchmark operations.

Base API prefix:

`/api/v1`

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Backend health and database connectivity |
| POST | `/batches/generate` | Generate a synthetic benchmark batch |
| GET | `/batches` | List available batches |
| GET | `/tasks` | Retrieve validated tasks |
| GET | `/tasks/{task_id}` | Inspect a specific task |
| POST | `/evaluations` | Launch a model evaluation |
| GET | `/evaluations/{run_id}/metrics` | Retrieve evaluation metrics |
| GET | `/evaluations/compare` | Compare evaluation runs |
| GET | `/validation/mutation-metrics` | Retrieve validator reliability metrics |
| GET | `/harbor/status` | Inspect Harbor integration status |
| POST | `/harbor/generate` | Generate Harbor task packages |
| POST | `/batches/{batch_id}/export` | Export benchmark artifacts |

Interactive API documentation is available through Swagger UI when the backend is running:

`http://127.0.0.1:8000/docs`

---

## 14. Installation and Local Execution

### Prerequisites

- Python 3.11 or later
- Node.js 22 or later
- npm
- Git
- Docker Desktop with Linux-container support for Harbor task execution

### Step 1 — Clone the repository

```powershell
git clone https://github.com/divyasaminathan02/Visual-Task-Factory.git
cd Visual-Task-Factory
```

### Step 2 — Create and activate the Python environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Step 3 — Install backend dependencies

```powershell
pip install -r requirements.txt
```

### Step 4 — Configure environment variables

Set the required provider key in your environment. Do not commit API keys or real credentials.

```powershell
$env:GEMINI_API_KEY="YOUR_API_KEY"
```

Optional OpenAI-compatible provider variables include:

- `OPENROUTER_API_KEY`
- `GROQ_API_KEY`
- `VLM_API_KEY`

### Step 5 — Start the backend

```powershell
python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

Backend:

`http://127.0.0.1:8000`

API documentation:

`http://127.0.0.1:8000/docs`

### Step 6 — Install frontend dependencies

Open another terminal:

```powershell
cd D:\Visual-Task-Factory\frontend
npm ci
```

### Step 7 — Start the frontend

```powershell
npm run dev
```

Dashboard:

`http://127.0.0.1:5173`

### Running the project

Start the backend and frontend in separate terminals. For Harbor execution, ensure Docker Desktop is running and the required Harbor environment is configured.

---

## 15. Testing, CI and Reproducibility

The project includes backend tests, frontend tests, a production build workflow and GitHub Actions CI.

### Verified test results

| Test area | Result |
|---|---:|
| Backend pytest suite | 68 passed |
| Frontend Vitest suite | 3 passed |
| Frontend production build | Successful |
| GitHub Actions CI | Successful |

The GitHub Actions workflow runs backend tests, installs frontend dependencies, executes frontend tests and builds the production frontend.

### Reproducibility

The project records:

- Dataset generation seeds.
- Scene specifications and task metadata.
- Upstream repository and baseline commit provenance.
- Harbor package manifests.
- Model evaluation run IDs.
- Validation and verifier results.

To reproduce the 100-image benchmark generation:

```powershell
$env:PYTHONPATH="."
.\.venv\Scripts\python.exe scripts\build_benchmark_100.py
```

---
## 16. Demo Video

### IndustrialVisionBench — Complete Workflow Demonstration

A 3-minute 20-second silent walkthrough of IndustrialVisionBench, demonstrating the implemented Visual Task Factory workflow.

**The demonstration covers:**

1. Benchmark overview and project introduction.
2. Synthetic industrial dataset generation.
3. Task-level inspection and visual reasoning categories.
4. Independent OpenCV validation.
5. Vision-Language Model evaluation.
6. Evaluation metrics and performance analysis.
7. Failure analysis and model comparison.
8. Harbor 0.25.0 task factory and API.
9. Docker-based task execution and verification.
10. Final project and team overview.

**Watch the Demo:**

[▶ Watch IndustrialVisionBench — BytesBlaze | Innodata Frontier AI Hackathon 2026](https://drive.google.com/file/d/1L-Lx3h3BEx6TK8006jMmgRfI52af-IeQ/view?usp=sharing)

*The video is hosted on Google Drive. Access is set to Anyone with the link — Viewer.*

---

## 17. Deliverables and Verified Engineering Evidence

IndustrialVisionBench is supported by implementation, automated tests and reproducible execution evidence.

| Deliverable | Status |
|---|---|
| Synthetic industrial-panel generation | Implemented |
| Eight-category task generation | Implemented |
| Independent OpenCV validation | Implemented |
| Unit-label OCR verification | Implemented |
| Ground-truth isolation | Implemented |
| Visual perturbation testing | Implemented |
| Harbor 0.25.0 task factory | Implemented |
| Eight standardized Harbor packages | Generated and validated |
| Docker execution | 8/8 builds passed |
| Oracle positive verification | 8/8 Reward 1.0 |
| No-Operation negative verification | 8/8 Reward 0.0 |
| FastAPI backend | Implemented |
| React evaluation dashboard | Implemented |
| Gemini model evaluation | 40-image run completed |
| Backend and frontend tests | Passed |
| GitHub Actions CI | Successful |

### Repository provenance

**Upstream repository:** `pallets/click`

**Verified baseline SHA:**

`08b803cf32ceb2ae6a772c62d5da42757a897d44`

**Final implementation commit:**

`4314faa`

---

## 18. Known Limitations and Future Scope

The project distinguishes verified capabilities from areas that require further work.

### Current limitations

- The reported Gemini evaluation contains 40 stratified tasks, with five samples per category. It is not a full evaluation of every task in the 641-question benchmark.
- Tick-mark interpretation remains a difficult category in the reported Gemini sample.
- Unit-label OCR currently covers analog gauge labels, not complete tick-numeral or digital LCD OCR.
- A second cloud VLM evaluation remains pending because the OpenRouter API key was not configured during the reported run.
- The perturbation results cover curated defect types and do not establish universal robustness against arbitrary real-world imaging conditions.

### Future development

- Extend OCR to tick numerals and digital LCD segments.
- Evaluate additional VLMs using the same stratified benchmark.
- Expand industrial instrument and telemetry scenarios.
- Introduce more controlled adversarial visual conditions.
- Expand reliability testing across larger perturbation datasets.
- Extend benchmark analytics and comparative evaluation capabilities.

---

## 19. Team BytesBlaze

**Innodata Frontier AI Hackathon 2026**  
**Track 2 — Visual Task Factory**

| Team member | Role |
|---|---|
| Rudhrashini M S | Team Leader |
| Namisha D | Team Member |
| Dhanwanth DJ | Team Member |
| Sri Divya Dharshini V S | Team Member |

---

## 20. Repository Structure

```text
Visual-Task-Factory/
│
├── .github/
│   └── workflows/
│       └── ci.yml
│
├── docs/
│   ├── HARBOR_INTEGRATION.md
│   ├── DEMO_SCRIPT.md
│   ├── VIDEO_NARRATION.md
│   ├── SCREENSHOT_CHECKLIST.md
│   ├── GEMINI_40_IMAGE_EVALUATION.md
│   ├── SECOND_MODEL_EVALUATION.md
│   ├── OCR_VALIDATION_REPORT.md
│   └── VISUAL_PERTURBATION_AND_VALIDATOR_RELIABILITY.md
│
├── frontend/
│   ├── src/
│   ├── package.json
│   └── vite.config.js
│
├── harbor_tasks/
│   └── generated Harbor task packages
│
├── scripts/
│   └── build_benchmark_100.py
│
├── src/
│   ├── api/
│   ├── factory/
│   ├── harbor_factory/
│   ├── validation/
│   └── evaluation/
│
├── tests/
│
├── upstream/
│   └── PROVENANCE.json
│
├── README.md
├── pyproject.toml
├── requirements.txt
└── LICENSE
```

---

## 21. License

This project is distributed under the **MIT License**.

See [LICENSE](LICENSE) for details.

---

<p align="center">

### IndustrialVisionBench

**From visual data to measurable AI reliability.**

**Generate. Verify. Benchmark.**

Built by **BytesBlaze**  
Innodata Frontier AI Hackathon 2026 · Track 2

</p>
