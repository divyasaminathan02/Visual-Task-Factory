# Hackathon Submission Summary — Track 2: Visual Task Factory

**Project:** IndustrialVisionBench  
**Track:** Track 2 — Visual Task Factory (Innodata Frontier AI Hackathon 2026)  
**Repository:** https://github.com/divyasaminathan02/Visual-Task-Factory

## Team Members
- **Rudhrashini M S** — Team Leader
- **Namisha D**
- **Dhanwanth DJ**
- **Sri Divya Dharshini V S**

## Verified Technical Highlights
1. **100-Image Standard Suite (`batch_vtf_100`):** 100/100 OpenCV-validated panels, 641 grounded tasks across 8 categories and 4 difficulty levels (`easy`, `medium`, `hard`, `adversarial`), including 5 minimal pairs.
2. **Independent OpenCV + OCR Gate:** Verifies needle angles, safety-zone arcs, tick marks, LED/warning HSV states, LCD readability, perspective quad integrity, and gauge unit-label OCR (`PASS` / `FAIL` / `NEEDS_REVIEW`; `303/315` PASS on `batch_vtf_100`).
3. **Industrial Visual Perturbation & Validator Reliability Framework:** 6 defect families x 3 severities (`10/10` severe `F1=1.0000`; `29/30` multi-severity `F1=0.9831`, `FRR=0.0000`).
4. **Real Multimodal Evaluation (`gemini-3.5-flash-lite`):**
   - `run_gemini_35_flash_lite_40` (40-image stratified): **60.0%** (`24/40`), `MAE=3.8906`, `RMSE=6.6683`, mean latency `3.20 s`, `44,017` tokens, exposing real weaknesses on `tick_mark_interpretation` (`0/5`) and `distractor_needle` (`1/5`).
   - `run_gemini_35_flash_lite_5` (5-image pilot, preserved): **80.0%** (`4/5`).
5. **CI & Reproducibility:** 64 backend Pytest tests + 3 frontend Vitest tests + Vite production build passing locally and on GitHub Actions (Node 22, Python 3.11).

## Demo Video & Presentation Notes
- **Demo Video (`IndustrialVisionBench_Hackathon_Demo.mp4`):** Narrated screenshot-based walkthrough (hosted externally; script in [DEMO_SCRIPT.md](DEMO_SCRIPT.md) and [VIDEO_NARRATION.md](VIDEO_NARRATION.md)).
- **PowerPoint Template:** Original Innodata `.pptx` template is not present inside `D:\Visual-Task-Factory` and must be updated/submitted manually outside Git if hosted locally.
