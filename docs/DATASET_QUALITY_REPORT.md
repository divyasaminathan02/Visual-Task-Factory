# IndustrialVisionBench — Dataset Quality Report (`docs/DATASET_QUALITY_REPORT.md`)

**Audited Batch:** `batch_vtf_100` (`100` scenes, `315` analog gauges, `641` validated questions)

---

## 1. Ground-Truth & Geometric Integrity Checks
- **Independent Angle-to-Value Verification:** Recomputed `angle_to_value(needle_angle_deg, ...)` across all **315 gauges** in `batch_vtf_100`:
  - **Mismatches (`|derived - true_value| > 0.05`):** **`0 / 315`** (`0.0%`)
- **Adversarial & Trap Coverage in `batch_vtf_100`:**
  - `reversed_scale` gauges: `10`
  - `distractor_needle` gauges: `10`
  - `dual_unit_scale` gauges: `29`
- **Deterministic Re-Rendering Check:** Regenerated `batch_vtf_100_s001` from its recorded `(seed, difficulty, traps)` — `PanelSceneGraph` matched **100% identically** (`re_render_scene_match = True`).

---

## 2. Prompt Diversity & Category Balance Findings
- **Unique Prompt Strings:** `109` unique prompt strings across `641` tasks (`532` shared template strings across different panel images).
  - *Interpretation:* Repeating a question template (e.g., `"List all currently active warning indicator labels..."`) across different seeded images is valid in VQA and intentionally enforces visual grounding (the same prompt has different ground-truth answers on different images).
- **Category Imbalance Note:** `adversarial_trap_interpretation` has `10` tasks in `batch_vtf_100` (vs. `81–96` for the other 7 categories) because `reversed_scale` and `distractor_needle` traps were assigned on 10 of the 40 `hard`/`adversarial` scenes.
- **Comparison Tie-Breaking & Boundary Guards:** Active in `QuestionGenerator`; `multiple_gauge_comparison` produced `81` unambiguous tasks across `90` base scenes (`9` skipped when no same-unit pair cleared the gap guard and danger-zone boundary check).

---

## 3. Verified Limitations
1. **No Full OCR on Rendered Text:** Gauge labels, tick numbers, units, and warning text are verified for contrast/readability and deterministic Pillow rendering, not via OCR.
2. **Adversarial Trap Count:** Future expansions should allocate a higher proportion of `reversed_scale` and `distractor_needle` traps if larger adversarial sample sizes are desired.
