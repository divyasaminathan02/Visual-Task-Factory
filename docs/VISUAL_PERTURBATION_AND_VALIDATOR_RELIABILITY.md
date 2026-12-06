# Industrial Visual Perturbation & Validator Reliability Framework

**Module:** `src/validation/mutation_testing.py` (`apply_visual_mutation`, `run_visual_mutation_suite`, `PERTURBATION_FAMILIES`)  
**Tests:** `tests/test_visual_mutations.py`

## 1. Conceptual Distinction from Source-Code Mutation Testing

Conventional software mutation testing injects syntactic operators into source code to evaluate unit-test suite coverage. By contrast, **Industrial Visual Perturbation & Validator Reliability Testing** injects controlled, deterministic visual and metadata defects into paired `(image, PanelSceneGraph)` artifacts to measure whether the independent OpenCV + OCR validator (`VisualValidator`) reliably **rejects corrupted samples** without **falsely rejecting clean samples**.

```mermaid
flowchart LR
    A["Original Generated Panel<br/>(Clean Image + Scene Graph)"] --> B["Controlled Visual/Metadata Perturbation<br/>(6 Families x 3 Severities, Seeded)"]
    B --> C["Expected Outcome<br/>(Clean=PASS, Perturbed=FAIL)"]
    C --> D["Independent CV + OCR Verifier<br/>(VisualValidator)"]
    D --> E["PASS / FAIL / NEEDS_REVIEW"]
    E --> F["Reliability Metrics<br/>(Precision, Recall, F1, FAR, FRR)"]
    F --> G["Exportable JSON / API Report"]
```

## 2. Six-Family Perturbation Taxonomy

| Family | Perturbation Types | What It Tests |
| :--- | :--- | :--- |
| `instrument_geometry` | `needle_displacement`, `scale_reversal`, `metadata_gt_mismatch` | Needle-angle extraction, sweep direction, and scene-to-pixel consistency |
| `semantic_labels` | `unit_label_substitution`, `missing_label` | Independent OCR unit verification (`PSI`, `bar`, `kPa`, `°C`, `°F`) and label plate presence |
| `indicator_state` | `warning_indicator_color_change` | HSV annunciator saturation/value verification |
| `visual_quality` | `low_contrast`, `occlusion` | Michelson contrast, Laplacian sharpness, and dial-annulus visibility |
| `perspective_layout` | `perspective_distortion` | Raw warped panel quad area integrity (`>= 0.70`) |
| `adversarial_ambiguity` | `distractor_needle` | Secondary blue distractor-needle verification |

## 3. Verified Reliability Results

### A. Standard Severe Suite (4 Clean + 10 Severe Perturbations)

| Metric | Value |
| :--- | :--- |
| Clean Baselines Passed | **4 / 4** (`FRR = 0.0000`) |
| Perturbations Detected | **10 / 10** (`100.0%`) |
| False Acceptance Rate (FAR) | **0.0000** |
| Precision / Recall / F1 | **1.0000 / 1.0000 / 1.0000** |
| `NEEDS_REVIEW` Rate | **7.14%** (1 / 14 runs) |

### B. Multi-Severity Sweep (4 Clean + 30 Perturbations across Mild / Moderate / Severe)

| Metric | Value |
| :--- | :--- |
| Clean Baselines Passed | **4 / 4** (`FRR = 0.0000`) |
| Perturbations Detected | **29 / 30** (`96.67%`) |
| False Acceptance Rate (FAR) | **0.0333** |
| Precision / Recall / F1 | **1.0000 / 0.9667 / 0.9831** |
| `NEEDS_REVIEW` Rate | **2.94%** (1 / 34 runs) |

| Severity | Detected / Total | Detection Rate |
| :--- | ---: | ---: |
| `mild` | 9 / 10 | 90.0% |
| `moderate` | 10 / 10 | 100.0% |
| `severe` | 10 / 10 | 100.0% |

| Family | Detected / Total | Detection Rate |
| :--- | ---: | ---: |
| `instrument_geometry` | 9 / 9 | 100.0% |
| `semantic_labels` | 6 / 6 | 100.0% |
| `indicator_state` | 3 / 3 | 100.0% |
| `visual_quality` | 6 / 6 | 100.0% |
| `perspective_layout` | 2 / 3 | 66.7% |
| `adversarial_ambiguity` | 3 / 3 | 100.0% |

> **Honest Limitation:** Mild `perspective_distortion` (`inset=0.08`) leaves `> 70%` of the warped panel area inside the frame and unwarps cleanly to canonical coordinates, so `VisualValidator` accepts it. Moderate and severe perspective warps (`inset >= 0.15`) are rejected.
