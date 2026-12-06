# Gemini 40-Image Stratified Evaluation Report

**Run ID:** `run_gemini_35_flash_lite_40`  
**Batch ID:** `batch_vtf_100`  
**Provider / Model:** Google Gemini (`gemini-3.5-flash-lite`)  
**Evaluation Mode:** Real Cloud API (`is_mock=false`, zero ground-truth leakage)  
**Sampling:** Deterministic stratified sample (`seed=2026`) of **40 unique tasks across 40 unique CV-validated images** (5 tasks per each of the 8 categories, covering `easy`, `medium`, `hard`, and `adversarial`).

## 1. Headline Metrics

| Metric | Value |
| :--- | :--- |
| Total / Evaluated Tasks | **40 / 40** |
| API Errors / Unparseable Rate | **0 / 0.0%** |
| Overall Accuracy | **60.0%** (24 / 40) |
| Scored Accuracy | **60.0%** (24 / 40) |
| Numeric MAE | **3.8906** |
| Numeric RMSE | **6.6683** |
| Mean Latency | **3,197.32 ms** (3.20 s) |
| Median Latency | **3,049.07 ms** (3.05 s) |
| Total Token Usage | **44,017** tokens |

## 2. Accuracy by Question Category (n = 5 each)

| Category | Correct / Total | Accuracy |
| :--- | ---: | ---: |
| `unit_identification` | 5 / 5 | **100.0%** |
| `multiple_gauge_comparison` | 4 / 5 | **80.0%** |
| `threshold_safety_zone` | 4 / 5 | **80.0%** |
| `warning_indicator_detection` | 4 / 5 | **80.0%** |
| `numeric_gauge_reading` | 3 / 5 | **60.0%** |
| `spatial_relationship` | 3 / 5 | **60.0%** |
| `adversarial_trap_interpretation` | 1 / 5 | **20.0%** |
| `tick_mark_interpretation` | 0 / 5 | **0.0%** |

## 3. Accuracy by Difficulty & Trap Type

| Difficulty | Correct / Total | Accuracy |
| :--- | ---: | ---: |
| `easy` | 7 / 12 | **58.33%** |
| `medium` | 7 / 8 | **87.50%** |
| `hard` | 5 / 10 | **50.00%** |
| `adversarial` | 5 / 10 | **50.00%** |

| Trap Type | Correct / Total | Accuracy |
| :--- | ---: | ---: |
| `none` | 22 / 34 | **64.71%** |
| `dual_unit_scale` | 1 / 1 | **100.00%** |
| `distractor_needle` | 1 / 5 | **20.00%** |

## 4. Key Error Patterns Observed

1. **Fine Minor-Tick Subdivision (`tick_mark_interpretation`, 0/5):** The model consistently misestimated fractional/non-integer minor-tick steps (e.g., predicting `5` instead of `2.5`, `7.5`, or `12.5`, and `2` instead of `5` or `2.5`).
2. **Distractor Needle Confusion (`adversarial_trap_interpretation`, 1/5):** On panels with a blue secondary distractor needle, the model frequently read the distractor or rounded to a nearby major tick (e.g., `120` vs `111.72`, `520` vs `496.42`, `38` vs `42.76`).
3. **Strong High-Level Semantic Perception:** `unit_identification` (100%), `multiple_gauge_comparison` (80%), `threshold_safety_zone` (80%), and `warning_indicator_detection` (80%) all performed strongly with zero unparseable responses.

> **Preservation Note:** The earlier 5-image Gemini run (`run_gemini_35_flash_lite_5` on `batch_gemini_5`, `80.0%` `4/5`) remains preserved in SQLite alongside `run_gemini_35_flash_lite_40`.
