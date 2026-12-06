# OCR & Unit-Label Verification Report

**Module:** `src/validation/ocr_verifier.py` (`UnitLabelOCRVerifier`)  
**Integration:** `src/validation/cv_verifier.py` (`VisualValidator`) and `src/core/schemas.py` (`OCRStatus`, `GaugeOCRMeasurement`, `ValidationReport`)

## 1. Architecture & Independence

`UnitLabelOCRVerifier` performs independent pixel-level verification of analog gauge unit labels (`PSI`, `bar`, `kPa`, `°C`, `°F`) directly from rendered panel images (`canonical_bgr`) without reading ground-truth question answers or downloading external OCR model weights:

1. **ROI Extraction & Needle Suppression:** Crops the unit-label region on each gauge dial (`0.34r` below center for single-unit dials; `0.25r` below center for dual-unit dials) and masks bright saturated red/blue needle pixels in HSV space so crossing needles do not masquerade as text strokes.
2. **Foreground & Contrast Gate:** Measures local grayscale spread (`p95 - min`) and Otsu-binarized dark foreground ratio (`>= 0.003`). Missing or washed-out labels immediately return `FAIL`.
3. **Word Component Grouping & Multi-Font Normalized Cross-Correlation (NCC):** Groups connected character strokes horizontally, checks bounding dimensions, and runs `cv2.matchTemplate(..., cv2.TM_CCOEFF_NORMED)` against pre-rendered multi-font (`arial`, `arialbd`, `segoeui`, `DejaVuSans`, `LiberationSans`), multi-scale (`10–22 px`) unit templates.
4. **Explicit Three-State Status Handling:**
   - `PASS`: `confidence >= 0.52`, `margin >= 0.07`, and `normalize_unit_label(detected) == normalize_unit_label(expected)`.
   - `NEEDS_REVIEW`: Foreground text is present, but confidence is in `[0.35, 0.52)`, class margin is `< 0.07`, or geometry is ambiguous.
   - `FAIL`: Missing label, unreadable low contrast, `confidence < 0.35`, or confident mismatch (`unit_label_mismatch`).

## 2. Empirical Benchmark on `batch_vtf_100` (100 Images, 315 Gauges)

Evaluated on the unwarped canonical gauge faces of all 100 saved panels in `batch_vtf_100`:

| Metric | Value |
| :--- | :--- |
| Total Gauges Evaluated | **315** (across 100 images) |
| `PASS` | **303** (96.19%) |
| `NEEDS_REVIEW` | **11** (3.49%) |
| `FAIL` (clean false rejection) | **1** (0.32%) |
| Mean NCC Confidence | **0.8425** |

### Per-Unit Breakdown

| Unit | Total | `PASS` | `NEEDS_REVIEW` | `FAIL` |
| :--- | ---: | ---: | ---: | ---: |
| `PSI` | 132 | 127 | 5 | 0 |
| `°C` | 87 | 84 | 2 | 1 |
| `bar` | 29 | 26 | 3 | 0 |
| `°F` | 33 | 32 | 1 | 0 |
| `kPa` | 34 | 34 | 0 | 0 |

## 3. Unit Test Verification

`tests/test_ocr_validation.py` (**5/5 passed**):
- `test_normalize_unit_label`: verifies canonical normalization (`psi`, `[bar]`, `kpa`, `deg C`, `C`, `°F`).
- `test_ocr_passes_clean_generated_panels`: verifies clean multi-gauge panels pass CV + OCR.
- `test_ocr_catches_unit_substitution`: verifies metadata/pixel unit mismatch is caught as `OCRStatus.FAIL` and rejects the panel.
- `test_ocr_catches_missing_unit_label`: verifies erased unit labels fail OCR.
- `test_ocr_surfaces_needs_review_on_ambiguous_region`: verifies smeared/ambiguous regions surface `NEEDS_REVIEW` or `FAIL`.
