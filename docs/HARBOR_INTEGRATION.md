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
| Harbor `0.25.0` `TaskConfig` Schema | **8 / 8 PASS** | Validated directly against `harbor.models.task.config.TaskConfig` in `.venv_harbor` |
| Package File Structure | **8 / 8 PASS** | All 9 required files present per package |
| Ground-Truth Isolation Audit | **8 / 8 PASS** | Zero leakage in `instruction.md` or `environment/Dockerfile` |
| Oracle Positive Verification | **8 / 8 PASS** | Exact & numeric-tolerance answers pass `tests/test_outputs.py` |
| Negative Rejection Verification | **8 / 8 PASS** | Incorrect answers fail `tests/test_outputs.py` |
| Deterministic Reproducibility | **PASS** | Regenerating yields identical `harbor_task_id`s and `image_sha256` hashes |
| Docker Build & Container Execution | **BLOCKED** | Docker Desktop daemon not running/accessible (`~/.docker/config.json: Access is denied` / pipe unavailable); no container builds fabricated |
