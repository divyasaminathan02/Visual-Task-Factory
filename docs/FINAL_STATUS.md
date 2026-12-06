# IndustrialVisionBench — Final Status & Compliance Matrix

**Project:** IndustrialVisionBench (`D:\Visual-Task-Factory`)  
**Repository:** `https://github.com/divyasaminathan02/Visual-Task-Factory`  
**Hackathon:** Innodata Frontier AI Hackathon 2026 (Track 2 — Visual Task Factory)

| Requirement / Component | Status | Verified Evidence |
| :--- | :--- | :--- |
| Synthetic Panel & Ground Truth Engine | **PASS** | `batch_vtf_100`: **100/100** CV-validated images, **641** tasks across 8 categories & 4 difficulties |
| Independent OpenCV + Unit-Label OCR | **PASS** | `303/315` gauges `PASS` (96.19%), `11` `NEEDS_REVIEW` (3.49%), `1` `FAIL` (0.32%) on `batch_vtf_100` |
| Visual Perturbation Reliability Suite | **PASS** | **10/10** severe (`F1=1.0000`, `FRR=0.0000`); **29/30** multi-severity (`F1=0.9831`, `FAR=0.0333`) |
| 40-Image Stratified Gemini Evaluation | **PASS** | `run_gemini_35_flash_lite_40`: **40/40** evaluated (`60.0%` acc, `MAE=3.8906`, `44,017` tokens); `run_gemini_35_flash_lite_5` (`80.0%`) preserved |
| Second Real Cloud VLM Comparison | **BLOCKED** | OpenRouter (`nvidia/nemotron-3.5-super-vl:free` / `openrouter/free`) verified free-tier compatible, but `OPENROUTER_API_KEY` not configured; zero fake metrics |
| FastAPI + React/Tailwind/Plotly UI | **PASS** | Mock vs real runs clearly labeled; zero GT leakage; perturbation & OCR metrics surfaced in `OverviewPage` |
| Upstream Baseline (`pallets/click`) | **PASS** | Cloned into `upstream/click` (`08b803cf32ceb2ae6a772c62d5da42757a897d44`, `main`, BSD-3-Clause); provenance in `upstream/PROVENANCE.json` |
| Harbor v0.25.0 Task Packages | **PASS** | **8/8** packages (`harbor_tasks/`) pass `harbor lint` (`[]`), `TaskConfig` schema, GT isolation, and local oracle/negative pytest |
| Docker Build & Harbor Execution | **PASS** | Docker `29.8.2` + `harbor==0.25.0`: **`harbor run --agent oracle`** **8/8 `Reward=1.0`** (`0` exceptions, `2m 23s`); **`--agent nop`** **8/8 `Reward=0.0`** (`0` exceptions, `2m 43s`) |
| Organizer Google Doc Reference | **BLOCKED** | Official Google Doc returned `HTTP 404: Not Found`; continued with explicit requirements |
| Backend & Frontend Test Suites | **PASS** | **68** Pytest passed; **3** Vitest passed; Vite production build succeeded |
| GitHub Actions CI (Node 22 + Python 3.11) | **PASS** | `package-lock.json` synced; remote runs `47641202117` and `47643026951` completed `success` |
| PowerPoint & Demo Video Assets | **PARTIAL** | Neither original Innodata `.pptx` template nor `IndustrialVisionBench_Hackathon_Demo.mp4` is stored inside `D:\Visual-Task-Factory` |
