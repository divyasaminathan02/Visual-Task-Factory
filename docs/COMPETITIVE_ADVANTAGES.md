# IndustrialVisionBench — Competitive Advantages (`docs/COMPETITIVE_ADVANTAGES.md`)

1. **Pixel-Level Ground-Truth Verification (Not Metadata Blind-Trust):**
   Unlike synthetic benchmarks that assume their renderer drew what metadata requested, `VisualValidator` independently measures rendered PNG pixels (needle angles, safety-zone arc colors, major ticks, LED HSV, occlusion, label plates, and perspective quads) and rejects any inconsistent task.

2. **Empirical Validator Calibration via Visual Mutation Testing:**
   Instead of assuming our CV gate works, we built a 10-type visual-data mutation-testing suite (`Precision = 1.00`, `Recall = 0.90`, `FRR = 0.00`) that proves which corruptions are caught and transparently surfaces the single text-OCR gap (`unit_label_substitution`).

3. **Real Adversarial Failure Exposure:**
   Our 5-image real Gemini pilot (`gemini-3.5-flash-lite`) scored `100%` (`4/4`) on standard gauges/LEDs/warnings, yet failed (`35` vs `26.47`) on an adversarial gauge combining a reversed scale and a blue distractor needle—demonstrating measurable diagnostic value.

4. **Minimal-Pair Causal Testing:**
   Generates paired scenes identical in layout, seed, and lighting where only one gauge's needle shifts value or safety zone, measuring whether a VLM genuinely reads the changed visual feature (`distinguished_rate`).

5. **Strict Leakage & Credential Security:**
   Ground truth is stripped at both the inference boundary (`BaseVLMClient.predict(image_path, prompt)`) and all public API/UI inspection endpoints; API keys never leave backend environment variables.
