"""Health and system status endpoints."""

from fastapi import APIRouter, Depends

from src import __version__
from src.api.dependencies import get_app_config, get_db
from src.api.schemas import HealthResponse, SystemStatusResponse
from src.core.config import AppConfig
from src.core.schemas import ProviderType
from src.storage.database import DatabaseManager
from src.validation.mutation_testing import MutationSuiteReport, run_visual_mutation_suite

router = APIRouter(prefix="/api/v1", tags=["Health & System"])

_CACHED_MUTATION_REPORT: MutationSuiteReport | None = None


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
