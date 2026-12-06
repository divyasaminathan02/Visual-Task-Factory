# IndustrialVisionBench — Innodata Frontier AI Hackathon 2026 (Track 2 Submission)

## 1. Problem Statement
Frontier Vision-Language Models (VLMs) are routinely evaluated on static, web-scraped benchmarks that suffer from data contamination, ambiguous human annotations, and an inability to isolate specific visual capabilities. In industrial automation and telemetry monitoring, subtle visual misreads—such as misinterpreting a reversed gauge scale or confusing a reference needle for an active indicator—carry high operational risk.

## 2. Proposed Solution
**IndustrialVisionBench** is an automated, reproducible **Visual Task Factory** that programmatically synthesizes multi-element industrial control panels, generates 8 categories of grounded visual reasoning questions, independently verifies rendered PNG pixels with OpenCV, evaluates multimodal models with zero ground-truth leakage, and exports self-contained benchmark bundles.

## 3. Technical Innovation
- **Independent Pixel Verification Gate:** Rather than trusting generator metadata, OpenCV inspects the rendered PNG pixels via radial HSV histograms (primary red vs. distractor blue needles), safety-zone arc HSV sampling, major-tick radial counting, LED HSV classification, and perspective quad integrity checks.
- **Adversarial Trap & Minimal-Pair Synthesis:** Combines reversed scales, distractor needles, dual-unit concentric numeric tick rings, closely spaced ticks, and perspective/glare distortions with paired minimal-pair scenes that isolate a single visual variable.
- **Zero-Leakage Evaluation & Unambiguous Parsing:** `BaseVLMClient.predict(image_path, prompt)` enforces strict ground-truth isolation at the interface boundary; multi-number or conflicting VLM outputs are flagged `AMBIGUOUS` rather than silently guessed.

## 4. Technical Implementation
- **Synthesis & GT:** Python 3.11, Pillow, NumPy (`PCG64` seeded RNG), Pydantic v2.
- **CV Validation:** OpenCV (`opencv-python-headless`) + `TaskConsistencyGate`.
- **Evaluation & Persistence:** `EvaluationRunner` (resumable, `UNIQUE(run_id, task_id)`), SQLite (WAL + `RLock`), Google Gemini (`gemini-3.5-flash-lite`), Ollama, OpenAI-compatible, and deterministic mock adapters.
- **API & Dashboard:** FastAPI (`/docs` Swagger UI, background jobs, `409` concurrency lock, path-traversal protection) + React 18, Tailwind CSS, and Plotly.

## 5. Track 2 Relevance
Directly addresses Track 2 (*Visual Task Factory*) judging criteria:
- **Implementation & Repeatability:** Deterministic seeded generation of 100-image / 641-task dataset (`batch_vtf_100`) and reproducible export bundles.
- **Validity & Validation Evidence:** Automated OpenCV pixel-level gates + ambiguity guards + 56 backend & 3 frontend tests.
- **Meaningful Variation:** 4 difficulty tiers, 6 trap types, 8 question categories, and numeric + zone minimal pairs.

## 6. Current Results (5-Image Pilot)
On `batch_gemini_5` (`run_gemini_35_flash_lite_5`, real `gemini-3.5-flash-lite` API, `is_mock=false`):
- **Overall Accuracy:** `80.0%` (`4/5`), `0` API errors, `4.22 s` mean latency, `5,506` total tokens.
- **Failure Mode Exposed:** Passed all 4 standard/medium/hard tasks (`100%`), but failed `adversarial_trap_interpretation` (reversed scale + distractor needle: predicted `35` vs. `26.47`, numeric error `8.53`).

## 7. Known Limitations & Future Scope
- **Limitations:** Full text OCR is not performed on rendered gauge labels/digits; real cloud evaluation is currently a 5-image single-model pilot (second cloud model pending API key).
- **Future Scope:** Multi-model cloud comparison (e.g., OpenRouter `nvidia/nemotron-nano-12b-v2-vl:free`), OCR verification integration, and additional image families (adversarial engineering charts) via `BaseSceneGenerator`.
