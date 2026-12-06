"""Health and system status endpoints."""

import json
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query

from src import __version__
from src.api.dependencies import get_app_config, get_db, get_store
from src.api.schemas import HealthResponse, SystemStatusResponse
from src.core.config import AppConfig
from src.core.schemas import ProviderType
from src.harbor_factory.generator import HARBOR_VERSION, HarborTaskPackageGenerator, load_upstream_provenance
from src.harbor_factory.validator import validate_harbor_suite
from src.storage.artifacts import ArtifactStore
from src.storage.database import DatabaseManager
from src.validation.mutation_testing import MutationSuiteReport, run_visual_mutation_suite

router = APIRouter(prefix="/api/v1", tags=["Health & System"])

_CACHED_MUTATION_REPORT: MutationSuiteReport | None = None
_HARBOR_TASKS_DIR = Path("harbor_tasks")


@router.get("/health", response_model=HealthResponse)
def health_check(db: DatabaseManager = Depends(get_db)) -> HealthResponse:
    db_ok = True
    try:
        db.get_system_counts()
    except Exception:
        db_ok = False
    return HealthResponse(status="ok" if db_ok else "degraded", version=__version__, db_ok=db_ok)


@router.get("/system/status", response_model=SystemStatusResponse)
def system_status(db: DatabaseManager = Depends(get_db)) -> SystemStatusResponse:
    counts = db.get_system_counts()
    return SystemStatusResponse(
        status="ok",
        counts=counts,
        supported_providers=[p.value for p in ProviderType],
    )


@router.get("/validation/mutation-metrics", response_model=MutationSuiteReport)
def get_validation_mutation_metrics(
    cfg: AppConfig = Depends(get_app_config),
) -> MutationSuiteReport:
    global _CACHED_MUTATION_REPORT
    if _CACHED_MUTATION_REPORT is None:
        _CACHED_MUTATION_REPORT = run_visual_mutation_suite(cfg.data_dir / "mutation_cache")
    return _CACHED_MUTATION_REPORT


@router.get("/harbor/status")
def get_harbor_status() -> dict:
    provenance = load_upstream_provenance()
    manifest_path = _HARBOR_TASKS_DIR / "manifest.json"
    if not manifest_path.exists():
        return {
            "harbor_version": HARBOR_VERSION,
            "upstream_repository": provenance.get("selected_repository", "pallets/click"),
            "upstream_url": provenance.get("url", "https://github.com/pallets/click.git"),
            "upstream_baseline_sha": provenance.get("baseline_commit_sha", ""),
            "total_packages": 0,
            "passed_packages": 0,
            "oracle_pass_count": 0,
            "negative_reject_count": 0,
            "docker_daemon_available": False,
            "docker_status_note": "No Harbor packages generated yet",
            "category_distribution": {},
            "difficulty_distribution": {},
            "results": [],
        }

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    validation = validate_harbor_suite(_HARBOR_TASKS_DIR)
    return {
        "harbor_version": validation.harbor_version,
        "harbor_cli_available": validation.harbor_cli_available,
        "upstream_repository": manifest.get("upstream_repository", provenance.get("selected_repository")),
        "upstream_url": manifest.get("upstream_url", provenance.get("url")),
        "upstream_baseline_sha": manifest.get("upstream_baseline_sha", provenance.get("baseline_commit_sha")),
        "source_batch_id": manifest.get("source_batch_id"),
        "total_packages": validation.total_packages,
        "passed_packages": validation.passed_packages,
        "oracle_pass_count": validation.oracle_pass_count,
        "negative_reject_count": validation.negative_reject_count,
        "docker_daemon_available": validation.docker_daemon_available,
        "docker_status_note": validation.docker_status_note,
        "category_distribution": manifest.get("category_distribution", {}),
        "difficulty_distribution": manifest.get("difficulty_distribution", {}),
        "results": [r.model_dump() for r in validation.results],
    }


@router.post("/harbor/generate")
def generate_harbor_packages(
    batch_id: str = Query(default="batch_vtf_100", min_length=1, max_length=64),
    per_category: int = Query(default=1, ge=1, le=5),
    db: DatabaseManager = Depends(get_db),
    store: ArtifactStore = Depends(get_store),
) -> dict:
    if not db.get_batch(batch_id):
        raise HTTPException(status_code=404, detail=f"Batch {batch_id} not found")
    gen = HarborTaskPackageGenerator(db=db, store=store)
    manifest = gen.generate_packages(_HARBOR_TASKS_DIR, batch_id=batch_id, per_category=per_category)
    return manifest
