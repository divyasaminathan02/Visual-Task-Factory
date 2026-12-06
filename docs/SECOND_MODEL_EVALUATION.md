# Second Vision-Language Model Evaluation & Free-Tier Investigation

## 1. Investigation Outcome

We investigated genuinely free, cloud-hosted vision-language models compatible with our `OpenAICompatibleVLMClient` (`src/evaluation/adapters.py`) without paid upgrades, credit purchases, or local model downloads:

| Provider | Verified Free Vision Model(s) | Image Input Support | Free-Tier Limits | API Key Status in Environment |
| :--- | :--- | :--- | :--- | :--- |
| **OpenRouter** | `nvidia/nemotron-3.5-super-vl:free` (or `openrouter/free` router) | Yes (OpenAI-compatible `image_url` base64/URL) | ~20 RPM, daily free cap (subject to rotation) | `OPENROUTER_API_KEY`: **Not configured** |
| **Groq** | — | — | — | `GROQ_API_KEY`: **Not configured** |

Because `OPENROUTER_API_KEY` and `GROQ_API_KEY` are not present in the local or Windows User environment variables, **no second-model API calls were executed** and **no comparison metrics were fabricated**.

## 2. How to Run the Side-by-Side 40-Image Comparison

Once a free OpenRouter API key is added to the Windows User Environment (or `.env`, never committed to Git), the existing `EvaluationRunner` can evaluate the exact same 40 stratified tasks (`seed=2026`, `dataset_hash=8e2c9591f5e25041572dab11497650c8ca797db61a9c99f35e3c27791c805b21`) against OpenRouter:

```powershell
$env:OPENROUTER_API_KEY = [System.Environment]::GetEnvironmentVariable("OPENROUTER_API_KEY", "User")
```

Configure `ModelProviderConfig`:
- `provider`: `openai_compatible`
- `base_url`: `https://openrouter.ai/api/v1/chat/completions`
- `api_key_env`: `OPENROUTER_API_KEY`
- `model_name`: `nvidia/nemotron-3.5-super-vl:free` (or `openrouter/free`)
- `run_id`: `run_openrouter_nemotron_40`
- `batch_id`: `batch_vtf_100`

The dashboard `MetricsPage` (`GET /api/v1/evaluations/compare`) automatically renders side-by-side comparison charts once two completed runs exist on `batch_vtf_100`.
