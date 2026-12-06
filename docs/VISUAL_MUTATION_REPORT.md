# IndustrialVisionBench — Visual Mutation Testing Report (`docs/VISUAL_MUTATION_REPORT.md`)

**Framework:** `src/validation/mutation_testing.py` (`run_visual_mutation_suite`)  
**Automated Tests:** `tests/test_visual_mutations.py`

---

## 1. Summary Metrics (Observed)

| Metric | Value |
| :--- | :--- |
| Clean Baseline Panels (`easy`, `medium`, `hard`, `adversarial`) | `4 / 4` passed |
| False Rejections (`FRR`) | `0` (`0.0%`) |
| Total Controlled Visual Mutations | `10` |
| Detected Mutations | **`9`** (`90.0%`) |
| Missed Mutations / False Acceptances (`FAR`) | **`1`** (`10.0%`) |
| **Precision** | **`1.00`** |
| **Recall / Detection Rate** | **`0.90`** |

---

## 2. Per-Mutation Breakdown

| Mutation Type | Expected | Actual | Detected | Rejection Reason / Finding |
| :--- | :--- | :--- | :--- | :--- |
| `needle_displacement` | Fail | Fail | **Yes** | `angle_err=49.586` |
| `scale_reversal` | Fail | Fail | **Yes** | `angle_err=91.478, safety_zones_unverified` |
| `unit_label_substitution` | Fail | **Pass** | **No (Missed)** | *Known limitation:* No full text OCR to detect `"PSI"` vs `"kPa"` text swap |
| `warning_indicator_color_change` | Fail | Fail | **Yes** | `Warning warning_1 readability mismatch: active=True, S=0.0, V=50.0` |
| `missing_label` | Fail | Fail | **Yes** | `Gauge gauge_1 failed CV check: missing_label` |
| `low_contrast` | Fail | Fail | **Yes** | `Low global contrast`, `Blurry or flat image`, display/LED/warning/gauge gates |
| `perspective_distortion` | Fail | Fail | **Yes** | `Warped panel area ratio 0.2714 too small/clipped` |
| `distractor_needle` | Fail | Fail | **Yes** | `distractor_err=None` |
| `occlusion` | Fail | Fail | **Yes** | `angle_err=None, occluded_dial=0.0793` |
| `metadata_gt_mismatch` | Fail | Fail | **Yes** | `angle_err=40.412` |
