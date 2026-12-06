"""Evaluation run execution, resumability, predictions, and metrics endpoints."""

from pathlib import Path
from typing import Optional
from uuid import uuid4
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status

from src.api.dependencies import RunCoordinator, get_coordinator, get_db, get_store
from src.api.schemas import (
    CreateEvalRunRequest,
    EvalRunSummary,
    PaginatedEvalRunsResponse,
    PaginatedPredictionsResponse,
)
from src.core.schemas import MetricsReport, ModelComparisonReport, QuestionTask
from src.evaluation.metrics import build_comparison_report, compute_dataset_hash, compute_eval_metrics
from src.evaluation.runner import EvaluationRunner
from src.storage.artifacts import ArtifactStore
from src.storage.database import DatabaseManager

router = APIRouter(prefix="/api/v1", tags=["Evaluations & Metrics"])


def _load_validated_tasks_for_batch(
    batch_id: str, db: DatabaseManager, store: ArtifactStore
) -> tuple[list[QuestionTask], dict[str, Path]]:
    rows, _ = db.list_tasks_paginated(batch_id=batch_id, valid_only=True, limit=10_000, offset=0)
    if not rows:
        return [], {}

    tasks: list[QuestionTask] = []
    image_paths: dict[str, Path] = {}
    loaded_q_files: set[Path] = set()
    valid_ids = {r["id"] for r in rows}

    for r in rows:
        img_p = Path(r["image_path"])
        scene_id = img_p.stem
        image_paths[scene_id] = img_p
        q_path = store.batches_dir / batch_id / "questions" / f"{scene_id}_questions.json"
        if q_path not in loaded_q_files and q_path.exists():
            loaded_q_files.add(q_path)
            for q in store.load_questions(q_path):
                if q.task_id in valid_ids:
                    tasks.append(q)
    return tasks, image_paths


def _execute_eval_background(
    run_id: str,
    req: CreateEvalRunRequest,
    tasks: list[QuestionTask],
    image_paths: dict[str, Path],
    db: DatabaseManager,
    store: ArtifactStore,
    coordinator: RunCoordinator,
) -> None:
    try:
        runner = EvaluationRunner(db=db, store=store)
        runner.run(
            run_id=run_id,
            batch_id=req.batch_id,
            tasks=tasks,
            image_paths=image_paths,
            provider_config=req.provider_config,
            prompt_template_version=req.prompt_template_version,
            valid_task_ids={t.task_id for t in tasks},
        )
    except Exception:
        db.complete_eval_run(run_id, status="failed")
    finally:
        coordinator.release(run_id)


def _run_row_to_summary(row: dict, db: DatabaseManager) -> EvalRunSummary:
    _, total_valid = db.list_tasks_paginated(batch_id=row["batch_id"], valid_only=True, limit=1, offset=0)
    return EvalRunSummary(
        id=row["id"],
        batch_id=row["batch_id"],
        model_name=row["model_name"],
        adapter_type=row["adapter_type"],
        prompt_template_version=row["prompt_template_version"],
        dataset_hash=row.get("dataset_hash", ""),
        status=row["status"],
        completed_tasks=row.get("completed_tasks", 0),
        total_valid_tasks=total_valid,
        started_at=row["started_at"],
        completed_at=row.get("completed_at"),
    )


@router.post(
    "/evaluations/runs",
    response_model=EvalRunSummary,
    status_code=status.HTTP_201_CREATED,
)
def create_or_resume_eval_run(
    req: CreateEvalRunRequest,
    background_tasks: BackgroundTasks,
    response: Response,
    db: DatabaseManager = Depends(get_db),
    store: ArtifactStore = Depends(get_store),
    coordinator: RunCoordinator = Depends(get_coordinator),
) -> EvalRunSummary:
    if db.get_batch(req.batch_id) is None:
        raise HTTPException(status_code=404, detail=f"Batch '{req.batch_id}' not found")

    tasks, image_paths = _load_validated_tasks_for_batch(req.batch_id, db, store)
    if not tasks:
        raise HTTPException(
            status_code=400,
            detail=f"Batch '{req.batch_id}' has no Phase 3-validated tasks available for evaluation",
        )

    run_id = req.run_id or f"run_{req.provider_config.provider.value}_{uuid4().hex[:8]}"
    if not coordinator.try_acquire(run_id):
        raise HTTPException(
            status_code=409,
            detail=f"Evaluation run '{run_id}' is already actively executing",
        )

    if req.run_in_background:
        db.insert_eval_run(
            run_id=run_id,
            batch_id=req.batch_id,
            model_name=req.provider_config.model_name,
            adapter_type=req.provider_config.provider.value,
            prompt_template_version=req.prompt_template_version,
            config_json=req.provider_config.model_dump(mode="json"),
            dataset_hash=compute_dataset_hash(tasks),
            status="running",
        )
        background_tasks.add_task(
            _execute_eval_background, run_id, req, tasks, image_paths, db, store, coordinator
        )
        response.status_code = status.HTTP_202_ACCEPTED
        return _run_row_to_summary(db.get_eval_run(run_id), db)

    try:
        runner = EvaluationRunner(db=db, store=store)
        runner.run(
            run_id=run_id,
            batch_id=req.batch_id,
            tasks=tasks,
            image_paths=image_paths,
            provider_config=req.provider_config,
            prompt_template_version=req.prompt_template_version,
            valid_task_ids={t.task_id for t in tasks},
        )
    finally:
        coordinator.release(run_id)

    return _run_row_to_summary(db.get_eval_run(run_id), db)


@router.get("/evaluations/runs", response_model=PaginatedEvalRunsResponse)
def list_eval_runs(
    batch_id: Optional[str] = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: DatabaseManager = Depends(get_db),
) -> PaginatedEvalRunsResponse:
    rows, total = db.list_eval_runs_paginated(batch_id=batch_id, limit=limit, offset=offset)
    return PaginatedEvalRunsResponse(
        items=[_run_row_to_summary(r, db) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/evaluations/runs/{run_id}", response_model=EvalRunSummary)
def get_eval_run(run_id: str, db: DatabaseManager = Depends(get_db)) -> EvalRunSummary:
    row = db.get_eval_run(run_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Evaluation run '{run_id}' not found")
    return _run_row_to_summary(row, db)


@router.get("/evaluations/runs/{run_id}/predictions", response_model=PaginatedPredictionsResponse)
def get_eval_predictions(
    run_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: DatabaseManager = Depends(get_db),
) -> PaginatedPredictionsResponse:
    if db.get_eval_run(run_id) is None:
        raise HTTPException(status_code=404, detail=f"Evaluation run '{run_id}' not found")
    items, total = db.list_eval_predictions_paginated(run_id=run_id, limit=limit, offset=offset)
    return PaginatedPredictionsResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/evaluations/runs/{run_id}/metrics", response_model=MetricsReport)
def get_eval_metrics(
    run_id: str,
    db: DatabaseManager = Depends(get_db),
    store: ArtifactStore = Depends(get_store),
) -> MetricsReport:
    run_row = db.get_eval_run(run_id)
    if run_row is None:
        raise HTTPException(status_code=404, detail=f"Evaluation run '{run_id}' not found")
    m_path = store.batches_dir / run_row["batch_id"] / "evaluations" / f"{run_id}_metrics.json"
    if m_path.exists():
        return store.load_evaluation_report(m_path)

    # Compute on the fly if run is still in progress
    import json
    from src.core.schemas import ModelProviderConfig

    tasks, _ = _load_validated_tasks_for_batch(run_row["batch_id"], db, store)
    preds = db.list_eval_predictions(run_id)
    cfg = ModelProviderConfig.model_validate(json.loads(run_row["config_json"]))
    return compute_eval_metrics(
        run_id=run_id,
        batch_id=run_row["batch_id"],
        provider_config=cfg,
        tasks=tasks,
        predictions=preds,
        prompt_template_version=run_row["prompt_template_version"],
    )


@router.get("/batches/{batch_id}/comparison", response_model=ModelComparisonReport)
def get_batch_model_comparison(
    batch_id: str,
    db: DatabaseManager = Depends(get_db),
    store: ArtifactStore = Depends(get_store),
) -> ModelComparisonReport:
    if db.get_batch(batch_id) is None:
        raise HTTPException(status_code=404, detail=f"Batch '{batch_id}' not found")
    runs, _ = db.list_eval_runs_paginated(batch_id=batch_id, limit=200, offset=0)
    reports: list[MetricsReport] = []
    for r in runs:
        m_path = store.batches_dir / batch_id / "evaluations" / f"{r['id']}_metrics.json"
        if m_path.exists():
            reports.append(store.load_evaluation_report(m_path))
    return build_comparison_report(batch_id, reports)
