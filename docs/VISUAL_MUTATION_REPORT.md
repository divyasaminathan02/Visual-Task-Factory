# Visual Perturbation & Mutation Reliability Report (Updated)

> See [VISUAL_PERTURBATION_AND_VALIDATOR_RELIABILITY.md](VISUAL_PERTURBATION_AND_VALIDATOR_RELIABILITY.md) for the full 6-family Industrial Visual Perturbation & Validator Reliability Framework specification.

## Summary of Upgrade

Previously, `VisualValidator` detected **9 / 10** visual mutations (`Recall = 0.90`, `FAR = 0.10`), with `unit_label_substitution` missed because OCR unit-label verification was not yet implemented.

After integrating `UnitLabelOCRVerifier` (`src/validation/ocr_verifier.py`):
- **Severe Suite (4 clean + 10 perturbed):** **10 / 10** detected (`Precision = 1.0000`, `Recall = 1.0000`, `F1 = 1.0000`, `FRR = 0.0000`, `FAR = 0.0000`).
- **Multi-Severity Sweep (4 clean + 30 perturbed across mild/moderate/severe):** **29 / 30** detected (`Precision = 1.0000`, `Recall = 0.9667`, `F1 = 0.9831`, `FRR = 0.0000`, `FAR = 0.0333`).
