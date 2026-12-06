# IndustrialVisionBench — System Architecture (`docs/ARCHITECTURE.md`)

## 1. Five-Layer Modular Design

1. **Core & Schemas (`src/core/`):**
   - `DeterministicRNG` (`rng.py`) wraps `numpy.random.Generator(PCG64(seed))` and seeded `random.Random` for bit-for-bit reproducibility.
   - `schemas.py` defines strict Pydantic v2 contracts across scene graphs, questions, validation reports, VLM configs, predictions, and metrics.

2. **Synthetic Task Factory (`src/factory/`):**
   - `BaseSceneGenerator` (`base.py`) provides an extensible plugin interface for additional visual domains.
   - `IndustrialPanelGenerator` + `primitives.py` render analog pressure/temperature gauges (normal & reversed scales, dual-unit concentric rings, distractor needles), digital LCD displays, status LEDs, warning annunciators, and controlled distortions.
   - `QuestionGenerator` + `question_templates.py` generate 8 categories with independent `angle_to_value` math and ambiguity guards.

3. **Independent OpenCV Validation & Mutation Testing (`src/validation/`):**
   - `VisualValidator` (`cv_verifier.py`) inspects rendered PNG pixels directly: radial HSV needle detection, safety-zone arc HSV sampling, major-tick counting, dial occlusion ratio, label-plate presence, LED HSV classification, LCD contrast/fg ratio, warning readability, and perspective quad integrity.
   - `mutation_testing.py` benchmarks `VisualValidator` against 10 controlled visual mutations (`Precision=1.00`, `Recall=0.90`, `FRR=0.00`, `FAR=0.10`).

4. **Zero-Leakage Evaluation & Storage (`src/evaluation/`, `src/storage/`):**
   - `BaseVLMClient.predict(image_path, prompt)` isolates ground truth from inference.
   - `EvaluationRunner` handles retries, permanent-error short-circuiting, unambiguous parsing, `AnswerType`/`ScoringFormat` scoring, and resumable `UNIQUE(run_id, task_id)` SQLite persistence (WAL + `RLock`).
   - `exporter.py` builds secret-free, self-contained benchmark bundles.

5. **FastAPI + React/Tailwind/Plotly UI (`src/api/`, `frontend/`):**
   - FastAPI serves `/api/v1/*` with `RunCoordinator` (`409` concurrency lock), path-traversal protection, and sanitized public responses.
   - React dashboard lazy-loads Plotly (`React.lazy` + `Suspense`) and renders live backend metrics across 5 pages.
