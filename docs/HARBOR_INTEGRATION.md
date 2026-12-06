# Harbor v0.25.0 Integration & Upstream Baseline Provenance

**Team:** BytesBlaze  
**Project:** IndustrialVisionBench (Innodata Frontier AI Hackathon 2026 — Track 2: Visual Task Factory)  
**Harbor Version:** `0.25.0` (`schema_version = "1.4"`)  
**Upstream Repository:** [`pallets/click`](https://github.com/pallets/click.git)  
**Verified Baseline SHA:** `08b803cf32ceb2ae6a772c62d5da42757a897d44` (`main`, BSD-3-Clause)

---

## 1. Designated Repository Selection & Provenance

| Candidate | Language | License | Decision | Rationale |
| :--- | :--- | :--- | :--- | :--- |
| **`pallets/click`** | Python | BSD-3-Clause | **Selected** | Native Python 3.11+ alignment with IndustrialVisionBench, OpenCV validator, and Harbor verifier scripts. |
| `colinhacks/zod` | TypeScript | MIT | Not selected | Node/TS ecosystem mismatch with Python CV pipeline. |
| `open-source-parsers/jsoncpp` | C++ | MIT / Public Domain | Not selected | C++/CMake build overhead unrelated to visual reasoning containers. |

The upstream repository was cloned into the isolated directory `upstream/click` (excluded from Git commits via `.gitignore`) with machine-readable provenance recorded in [`upstream/PROVENANCE.json`](../upstream/PROVENANCE.json).

---

## 2. Harbor v0.25.0 Task-Package Architecture

`HarborTaskPackageGenerator` (`src/harbor_factory/generator.py`) converts CV-validated tasks from `batch_vtf_100` into standardized Harbor `0.25.0` packages under `harbor_tasks/`:

```text
harbor_tasks/
├── manifest.json
└── ivb-<category>-<source_task_id>/
    ├── task.toml                  # schema_version = "1.4", [task], [metadata], [verifier], [agent], [environment]
    ├── instruction.md             # Agent prompt + /app/panel.png + /app/answer.txt (zero GT leakage)
    ├── README.md                  # Package summary & provenance
    ├── environment/
    │   ├── Dockerfile             # FROM python:3.12-slim; COPY panel.png /app/panel.png
    │   └── panel.png              # CV-validated industrial instrument panel
    ├── solution/
    │   └── solve.sh               # Oracle script writing expected answer to /app/answer.txt
    └── tests/
        ├── Dockerfile             # Verifier image (pytest==8.4.1, pytest-json-ctrf==0.3.5)
        ├── test.sh                # Runs pytest and writes 1 or 0 to /logs/verifier/reward.txt
        └── test_outputs.py        # Independent tolerance/exact/boolean/set verifier
```

### Ground-Truth Isolation & Security
- `environment/Dockerfile` copies **only** `panel.png` into `/app/panel.png`.
- `solution/solve.sh` and `tests/test_outputs.py` are never referenced in `instruction.md`, `README.md`, or `environment/Dockerfile`.
- Every package records `source_batch_id`, `source_task_id`, `source_scene_id`, `image_sha256`, `harbor_version`, `upstream_repo`, and `upstream_baseline_sha` in `task.toml` `[metadata]` and `harbor_tasks/manifest.json`.

---

## 3. Validation & Execution Results

Validated via `validate_harbor_suite()` (`src/harbor_factory/validator.py`) and `tests/test_harbor_factory.py`:

| Check | Result | Notes |
| :--- | :--- | :--- |
| Representative Packages Generated | **8 / 8** | 1 per each of the 8 visual reasoning categories (`batch_vtf_100`) |
| Harbor `0.25.0` `harbor lint` | **8 / 8 PASS** | `harbor lint` returned `[]` (zero findings) across all 8 packages |
| Package File Structure | **8 / 8 PASS** | All 9 required files present per package |
| Ground-Truth Isolation Audit | **8 / 8 PASS** | Zero leakage in `instruction.md` or `environment/Dockerfile` |
| Docker Build & `harbor run --agent oracle` | **8 / 8 PASS** | All 8 packages built in Docker (`29.8.2`), `0` exceptions, **`Reward = 1.0`** on all 8 (`oracle_all8`, `2m 23s`) |
| Docker Negative Control (`--agent nop`) | **8 / 8 PASS** | All 8 packages built & executed with `0` exceptions, **`Reward = 0.0`** on all 8 (`nop_all8`, `2m 43s`) |
| Deterministic Reproducibility | **PASS** | Regenerating yields identical `harbor_task_id`s and `image_sha256` hashes |

### Per-Task Docker Execution Summary (`harbor==0.25.0`, Docker `29.8.2`)

| Harbor Task Package | Docker Build | Oracle Reward (`oracle_all8`) | Negative Control (`nop_all8`) | Exceptions |
| :--- | :---: | :---: | :---: | :---: |
| `bytesblaze/ivb-numeric-gauge-reading-batch-vtf-100-mp1-b-mp-num-q1` | PASS | **1.0** | **0.0** | None |
| `bytesblaze/ivb-tick-mark-interpretation-batch-vtf-100-s001-q2` | PASS | **1.0** | **0.0** | None |
| `bytesblaze/ivb-unit-identification-batch-vtf-100-s002-q3` | PASS | **1.0** | **0.0** | None |
| `bytesblaze/ivb-warning-indicator-detection-batch-vtf-100-s003-q4` | PASS | **1.0** | **0.0** | None |
| `bytesblaze/ivb-spatial-relationship-batch-vtf-100-s004-q5` | PASS | **1.0** | **0.0** | None |
| `bytesblaze/ivb-multiple-gauge-comparison-batch-vtf-100-s005-q6` | PASS | **1.0** | **0.0** | None |
| `bytesblaze/ivb-threshold-safety-zone-batch-vtf-100-mp2-b-mp-q1` | PASS | **1.0** | **0.0** | None |
| `bytesblaze/ivb-adversarial-trap-interpretation-batch-vtf-100-s052-q8` | PASS | **1.0** | **0.0** | None |
