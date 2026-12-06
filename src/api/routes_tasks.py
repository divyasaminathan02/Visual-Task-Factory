"""Validated task retrieval, sanitized validation summary, and safe image serving."""

import json
from pathlib import Path
import re
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse

from src.api.dependencies import get_db, get_store
from src.api.schemas import (
    PaginatedTasksResponse,
    PublicTaskResponse,
    PublicValidationCheckSummary,
    PublicValidationSummary,
)
from src.core.schemas import DifficultyLevel, QuestionCategory, TrapType, ValidationReport
from src.storage.artifacts import ArtifactStore
from src.storage.database import DatabaseManager

router = APIRouter(prefix="/api/v1", tags=["Tasks & Validation"])

_SAFE_BATCH_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_SAFE_PNG_RE = re.compile(r"^[A-Za-z0-9_.-]+\.png$")


def _row_to_public_task(row: dict) -> PublicTaskResponse:
    img_p = Path(row["image_path"])
    scene_id = img_p.stem
    return PublicTaskResponse(
        task_id=row["id"],
        scene_task_id=scene_id,
        batch_id=row["batch_id"],
        seed=row["seed"],
        difficulty=row["difficulty"],
        category=row["question_type"],
        trap_type=row["trap_type"],
        minimal_pair_group_id=row["minimal_pair_group_id"],
        minimal_pair_variant=None,
        prompt=row["prompt"],
        answer_type=row["answer_type"],
        image_url=f"/api/v1/images/{row['batch_id']}/{img_p.name}",
        is_valid=bool(row["is_valid"]),
    )


@router.get("/batches/{batch_id}/tasks", response_model=PaginatedTasksResponse)
def list_batch_tasks(
    batch_id: str,
    difficulty: Optional[DifficultyLevel] = None,
    category: Optional[QuestionCategory] = None,
    trap_type: Optional[TrapType] = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: DatabaseManager = Depends(get_db),
) -> PaginatedTasksResponse:
    if db.get_batch(batch_id) is None:
        raise HTTPException(status_code=404, detail=f"Batch '{batch_id}' not found")
    rows, total = db.list_tasks_paginated(
        batch_id=batch_id,
        valid_only=True,
        difficulty=difficulty.value if difficulty else None,
        category=category.value if category else None,
        trap_type=trap_type.value if trap_type else None,
        limit=limit,
        offset=offset,
    )
    return PaginatedTasksResponse(
        items=[_row_to_public_task(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/tasks/{task_id}", response_model=PublicTaskResponse)
def get_task(task_id: str, db: DatabaseManager = Depends(get_db)) -> PublicTaskResponse:
    row = db.get_task(task_id)
    if row is None or not bool(row["is_valid"]):
        raise HTTPException(status_code=404, detail=f"Validated task '{task_id}' not found")
    return _row_to_public_task(row)


@router.get("/tasks/{task_id}/validation", response_model=PublicValidationSummary)
def get_task_validation(
    task_id: str, db: DatabaseManager = Depends(get_db)
) -> PublicValidationSummary:
    row = db.get_task(task_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found")
    scene_id = Path(row["image_path"]).stem
    v_row = db.get_validation_report(scene_id)
    if v_row is None:
        raise HTTPException(status_code=404, detail=f"Validation report for '{task_id}' not found")

    full = ValidationReport.model_validate(json.loads(v_row["checks_json"]))
    return PublicValidationSummary(
        task_id=task_id,
        passed=full.passed,
        collision_score=full.collision_score,
        contrast_score=full.contrast_score,
        sharpness_score=full.sharpness_score,
        max_needle_angle_error_deg=full.max_needle_angle_error_deg,
        checks=[
            PublicValidationCheckSummary(name=c.name, passed=c.passed, details=c.details)
            for c in full.checks
        ],
        rejection_reasons=full.rejection_reasons,
    )


@router.get("/images/{batch_id}/{filename}")
def get_panel_image(
    batch_id: str,
    filename: str,
    store: ArtifactStore = Depends(get_store),
) -> FileResponse:
    if not _SAFE_BATCH_RE.match(batch_id) or not _SAFE_PNG_RE.match(filename):
        raise HTTPException(status_code=400, detail="Invalid batch_id or image filename")

    allowed_dir = (store.batches_dir / batch_id / "images").resolve()
    target = (allowed_dir / filename).resolve()
    try:
        target.relative_to(allowed_dir)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Path traversal rejected") from exc

    if not target.is_file():
        raise HTTPException(status_code=404, detail="Image artifact not found")
    return FileResponse(path=str(target), media_type="image/png")
