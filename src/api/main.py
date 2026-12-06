"""FastAPI application factory for IndustrialVisionBench."""

from contextlib import asynccontextmanager
from typing import Optional
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src import __version__
from src.api.dependencies import RunCoordinator
from src.api.routes_batches import router as batches_router
from src.api.routes_evaluations import router as evaluations_router
from src.api.routes_health import router as health_router
from src.api.routes_tasks import router as tasks_router
from src.api.schemas import ErrorResponse
from src.core.config import AppConfig, DEFAULT_CONFIG
from src.storage.artifacts import ArtifactStore
from src.storage.database import DatabaseManager


def create_app(config: Optional[AppConfig] = None) -> FastAPI:
    cfg = config or DEFAULT_CONFIG
    db = DatabaseManager(cfg.db_path)
    store = ArtifactStore(cfg.batches_dir)
    coordinator = RunCoordinator()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db.mark_interrupted_on_startup()
        yield

    app = FastAPI(
        title="IndustrialVisionBench API",
        version=__version__,
        description=(
            "Synthetic visual benchmark generation, OpenCV pixel validation, "
            "and multimodal AI evaluation API for Industrial Instrument & Telemetry Panels."
        ),
        lifespan=lifespan,
    )

    app.state.config = cfg
    app.state.db = db
    app.state.store = store
    app.state.coordinator = coordinator

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://localhost:3000", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(HTTPException)
    async def http_exc_handler(request: Request, exc: HTTPException) -> JSONResponse:
        payload = ErrorResponse(
            error_code=f"HTTP_{exc.status_code}",
            detail=str(exc.detail),
            status_code=exc.status_code,
        )
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump())

    @app.exception_handler(RequestValidationError)
    async def validation_exc_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        payload = ErrorResponse(
            error_code="VALIDATION_ERROR",
            detail=str(exc.errors()),
            status_code=422,
        )
        return JSONResponse(status_code=422, content=payload.model_dump())

    app.include_router(health_router)
    app.include_router(batches_router)
    app.include_router(tasks_router)
    app.include_router(evaluations_router)

    return app


app = create_app()
