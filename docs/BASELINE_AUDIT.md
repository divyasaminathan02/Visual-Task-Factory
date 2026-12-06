# IndustrialVisionBench — Baseline Audit (`docs/BASELINE_AUDIT.md`)

**Audit Date:** 2026-12-06  
**Source of Truth:** `data/vtf.db` (SQLite) and `data/batches/` artifacts.

---

## 1. Existing Batches Verified

### A. `batch_vtf_100` (Standard 100-Image Benchmark Suite)
- **Images on Disk (`images/*.png`):** `100`
- **Validation Reports (`validation/*.json`):** `100` (`100 / 100` passed)
- **SQLite `tasks` (`total_requested` / `total_valid`):** `641` / `641`
- **Difficulty Distribution:**
  - `easy`: `171`
  - `medium`: `182`
  - `hard`: `144`
  - `adversarial`: `144`
- **Category Distribution (all 8 categories covered):**
  - `numeric_gauge_reading`: `96`
  - `threshold_safety_zone`: `94`
  - `tick_mark_interpretation`: `90`
  - `unit_identification`: `90`
  - `warning_indicator_detection`: `90`
  - `spatial_relationship`: `90`
  - `multiple_gauge_comparison`: `81`
  - `adversarial_trap_interpretation`: `10`
- **Existing Evaluation Runs:** `0` (`[]`)

### B. `batch_gemini_5` (Real Gemini 5-Image Pilot)
- **Images on Disk:** `5` (`5 / 5` CV-passed)
- **SQLite `tasks` (`total_requested` / `total_valid`):** `5` / `5`
- **Difficulty Distribution:** `easy`: `1`, `medium`: `2`, `hard`: `1`, `adversarial`: `1`
- **Category Distribution:** `numeric_gauge_reading`: `1`, `threshold_safety_zone`: `1`, `unit_identification`: `1`, `warning_indicator_detection`: `1`, `adversarial_trap_interpretation`: `1`
- **Existing Evaluation Runs:**
  - `run_gemini_35_flash_lite_5` (`gemini`, `gemini-3.5-flash-lite`, `status="completed"`, `5/5` evaluated, `80.0%` accuracy, `4.22 s` mean latency, `5,506` tokens).

---

## 2. Architecture & Component Status at Baseline
- **Generation (`src/factory/`):** Deterministic `PCG64` RNG, 4 difficulties, 6 trap types (including dual-unit concentric rings), numeric + zone minimal pairs.
- **Validation (`src/validation/`):** OpenCV needle angle, safety-zone arc HSV, major-tick count, LED HSV, LCD contrast/fg ratio, warning readability, global contrast/sharpness, perspective quad integrity.
- **Evaluation (`src/evaluation/`):** `MockVLMClient`, `OllamaVLMClient`, `OpenAICompatibleVLMClient`, `ProviderType.GEMINI`, unambiguous parser, `AnswerType`/`ScoringFormat` scorer, resumable `EvaluationRunner`.
- **API & UI (`src/api/`, `frontend/`):** FastAPI with WAL/RLock/409 lock + React/Tailwind/Plotly + `src/storage/exporter.py`.
