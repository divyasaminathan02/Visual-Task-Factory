"""Health and system status endpoints."""

from fastapi import APIRouter, Depends

from src import __version__
from src.api.dependencies import get_db
from src.api.schemas import HealthResponse, SystemStatusResponse
from src.core.schemas import ProviderType
from src.storage.database import DatabaseManager

router = APIRouter(prefix="/api/v1", tags=["Health & System"])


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
