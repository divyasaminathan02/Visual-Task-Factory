# IndustrialVisionBench — Real Model Evaluation Report (`docs/MODEL_EVALUATION_REPORT.md`)

---

## 1. Pilot Real-Model Evaluation (`gemini-3.5-flash-lite`)

> **Important Scope Notice:** This is a **5-image pilot evaluation** (`batch_gemini_5`, `run_gemini_35_flash_lite_5`, `is_mock=false`), designed to verify live end-to-end multimodal evaluation and expose concrete failure modes. It is **not** a statistically representative large-scale benchmark.

### Summary Metrics
- **Provider / Model:** `gemini` / `gemini-3.5-flash-lite`
- **Dataset Hash:** `a83f5bba14c8ebdbc3176ba9b6e5f3e30f0ae88dfc683678c6f3d52578ce6ad5`
- **Requests Sent / Succeeded / Failed:** `5` / `5` / `0` (`0.0%` error rate, `0.0%` unparseable rate)
- **Overall / Scored Accuracy:** **`80.0%`** (`4 / 5`)
- **Numeric MAE / RMSE:** `5.31` / `6.21`
- **Mean Latency:** `4224.49 ms` (`4.22 s`)
- **Median Latency:** `4782.91 ms` (`4.78 s`) — latencies: `[2762.22, 2948.80, 4782.91, 4806.35, 5822.20]` ms
- **Total Tokens:** `5,506` (`5,499` prompt + `7` completion)

### Per-Category & Per-Difficulty Results
| Task ID | Category | Difficulty | Ground Truth | Prediction | Correct | Numeric Error | Latency (ms) |
|---|---|---|---|---|---|---|---|
| `batch_gemini_5_s1_q1` | `numeric_gauge_reading` | `easy` | `59.91` | `62` | **True** | `2.09` | `2762.22` |
| `batch_gemini_5_s2_q1` | `threshold_safety_zone` | `medium` | `safe` | `safe` | **True** | `—` | `2948.80` |
| `batch_gemini_5_s3_q1` | `unit_identification` | `hard` | `PSI` | `PSI` | **True** | `—` | `4782.91` |
| `batch_gemini_5_s4_q1` | `warning_indicator_detection` | `medium` | `false` | `false` | **True** | `—` | `5822.20` |
| `batch_gemini_5_s5_q1` | `adversarial_trap_interpretation` | `adversarial` | `26.47` | `35` | **False** | `8.53` | `4806.35` |

### Key Failure Finding
- `gemini-3.5-flash-lite` achieved `100%` (`4/4`) on standard/medium/hard panels, but **failed (`0/1`) on the adversarial panel** combining a **reversed scale** and a **blue distractor needle** (`35` predicted vs. `26.47` ground truth).

---

## 2. Stratified 40-Image Evaluation Design (Ready for Execution Upon Approval)

Using `batch_vtf_100` (`100` CV-validated images, `641` tasks), a balanced **40-task stratified evaluation** is defined as:
- **10 tasks per difficulty** (`easy`, `medium`, `hard`, `adversarial`)
- **5 tasks per category** across all **8 question categories** (`numeric_gauge_reading`, `tick_mark_interpretation`, `unit_identification`, `warning_indicator_detection`, `spatial_relationship`, `multiple_gauge_comparison`, `threshold_safety_zone`, `adversarial_trap_interpretation`).

*Execution is paused pending user approval for >5 live API calls.*

---

## 3. Second Cloud Vision Model Setup (Pending `OPENROUTER_API_KEY` & Approval)

- **Recommended Provider:** OpenRouter (`provider: "openai_compatible"`, `base_url: "https://openrouter.ai/api/v1"`)
- **Recommended Model:** `nvidia/nemotron-nano-12b-v2-vl:free` (Vision-Language, 128k context, `$0.00` free tier, subject to dynamic RPM/RPD limits)
- **Setup Command (PowerShell):**
  ```powershell
  $env:OPENROUTER_API_KEY="your_openrouter_key"
  ```
- No second-model API calls have been made yet; awaiting key configuration and explicit approval.
