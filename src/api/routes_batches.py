"""Dataset batch generation, listing, and background job status endpoints."""

from uuid import uuid4
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status

from src.api.dependencies import get_app_config, get_db, get_store
from src.api.schemas import (
    BatchGenerateRequest,
    BatchSummary,
    JobStatusResponse,
    PaginatedBatchesResponse,
)
from src.core.config import AppConfig
from src.core.rng import DeterministicRNG
from src.core.schemas import DifficultyLevel, PanelConfig
from src.factory.panel_generator import IndustrialPanelGenerator
from src.factory.question_engine import QuestionGenerator
from src.storage.artifacts import ArtifactStore
from src.storage.database import DatabaseManager
from src.storage.exporter import export_batch_bundle
from src.validation.consistency import TaskConsistencyGate

router = APIRouter(prefix="/api/v1", tags=["Batches & Jobs"])


def _pick_difficulties(req: BatchGenerateRequest) -> list[DifficultyLevel]:
    rng = DeterministicRNG(req.seed).spawn("difficulty_mix")
    levels = list(req.difficulty_mix.keys())
    weights = [req.difficulty_mix[lvl] for lvl in levels]
    total_w = sum(weights)
    probs = [w / total_w for w in weights]
    chosen = rng.np_rng.choice(len(levels), size=req.num_panels, p=probs)
    return [levels[int(idx)] for idx in chosen]


def _execute_batch_generation(
    batch_id: str,
    job_id: str,
    req: BatchGenerateRequest,
    db: DatabaseManager,
    store: ArtifactStore,
) -> None:
    pgen = IndustrialPanelGenerator()
    qgen = QuestionGenerator()
    gate = TaskConsistencyGate()

    total_requested = 0
    total_valid = 0
    try:
        difficulties = _pick_difficulties(req)
        total_steps = req.num_panels + (1 if req.include_minimal_pairs else 0)
        db.upsert_job(job_id, "batch_generation", "running", 0, total_steps, result_id=batch_id)

        for i, diff in enumerate(difficulties):
            panel_seed = req.seed + i
            scene_id = f"{batch_id}_s{i + 1:03d}"
            cfg = PanelConfig(seed=panel_seed, difficulty=diff, traps=req.traps)
            img, scene = pgen.generate(cfg, scene_id)
            scene.batch_id = batch_id
            img_path, meta_path = store.save_panel(batch_id, scene, img)
            questions = qgen.generate_questions(scene)
            for q in questions:
                q.batch_id = batch_id
            store.save_questions(batch_id, scene.task_id, questions)

            _, accepted, _ = gate.validate_and_filter(
                img_path, scene, questions, batch_id=batch_id, db=db, store=store, metadata_path=meta_path
            )
            total_requested += len(questions)
            total_valid += len(accepted)
            db.upsert_job(job_id, "batch_generation", "running", i + 1, total_steps, result_id=batch_id)

        if req.include_minimal_pairs:
            mp_cfg = PanelConfig(seed=req.seed + 10_000, difficulty=DifficultyLevel.MEDIUM)
            (b_img, b_scene), (p_img, p_scene) = pgen.generate_minimal_pair(
                mp_cfg, f"{batch_id}_mp_base", f"{batch_id}_mp_pert"
            )
            b_scene.batch_id = batch_id
            p_scene.batch_id = batch_id
            b_ip, b_mp = store.save_panel(batch_id, b_scene, b_img)
            p_ip, p_mp = store.save_panel(batch_id, p_scene, p_img)
            qb, qp = qgen.generate_for_minimal_pair(b_scene, p_scene)
            qb.batch_id = batch_id
            qp.batch_id = batch_id
            store.save_questions(batch_id, b_scene.task_id, [qb])
            store.save_questions(batch_id, p_scene.task_id, [qp])
            _, acc_b, _ = gate.validate_and_filter(
                b_ip, b_scene, [qb], batch_id=batch_id, db=db, store=store, metadata_path=b_mp
            )
            _, acc_p, _ = gate.validate_and_filter(
                p_ip, p_scene, [qp], batch_id=batch_id, db=db, store=store, metadata_path=p_mp
            )
            total_requested += 2
            total_valid += len(acc_b) + len(acc_p)

        db.update_batch_counts(batch_id, total_requested, total_valid)
        db.upsert_job(
            job_id,
            "batch_generation",
            "completed",
            total_steps,
            total_steps,
            result_id=batch_id,
            completed=True,
        )
    except Exception as exc:
        db.upsert_job(
            job_id,
            "batch_generation",
            "failed",
            0,
            req.num_panels,
            result_id=batch_id,
            error_message=str(exc),
            completed=True,
        )
        raise


@router.post(
    "/batches/generate",
    response_model=BatchSummary | JobStatusResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_batch(
    req: BatchGenerateRequest,
    background_tasks: BackgroundTasks,
    response: Response,
    db: DatabaseManager = Depends(get_db),
    store: ArtifactStore = Depends(get_store),
):
    batch_id = req.batch_id or f"batch_{req.seed}_{uuid4().hex[:6]}"
    if db.get_batch(batch_id) is not None:
        raise HTTPException(status_code=409, detail=f"Batch '{batch_id}' already exists")

    job_id = f"job_{uuid4().hex[:10]}"
    db.insert_batch(
        batch_id=batch_id,
        name=req.name,
        domain=IndustrialPanelGenerator.domain_name,
        seed=req.seed,
        config=req.model_dump(mode="json"),
        total_requested=0,
        total_valid=0,
    )
    total_steps = req.num_panels + (1 if req.include_minimal_pairs else 0)
    db.upsert_job(job_id, "batch_generation", "running", 0, total_steps, result_id=batch_id)

    if req.run_in_background:
        background_tasks.add_task(_execute_batch_generation, batch_id, job_id, req, db, store)
        response.status_code = status.HTTP_202_ACCEPTED
        return JobStatusResponse(**db.get_job(job_id))

    _execute_batch_generation(batch_id, job_id, req, db, store)
    return BatchSummary(**db.get_batch(batch_id))


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
def get_job_status(job_id: str, db: DatabaseManager = Depends(get_db)) -> JobStatusResponse:
    job = db.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")
    return JobStatusResponse(**job)


@router.get("/batches", response_model=PaginatedBatchesResponse)
def list_batches(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: DatabaseManager = Depends(get_db),
) -> PaginatedBatchesResponse:
    rows, total = db.list_batches_paginated(limit=limit, offset=offset)
    return PaginatedBatchesResponse(
        items=[BatchSummary(**r) for r in rows], total=total, limit=limit, offset=offset
    )


@router.get("/batches/{batch_id}", response_model=BatchSummary)
def get_batch(batch_id: str, db: DatabaseManager = Depends(get_db)) -> BatchSummary:
    row = db.get_batch(batch_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Batch '{batch_id}' not found")
    return BatchSummary(**row)


@router.post("/batches/{batch_id}/export")
def export_batch(
    batch_id: str,
    db: DatabaseManager = Depends(get_db),
    store: ArtifactStore = Depends(get_store),
    cfg: AppConfig = Depends(get_app_config),
) -> dict:
    if db.get_batch(batch_id) is None:
        raise HTTPException(status_code=404, detail=f"Batch '{batch_id}' not found")
    import json
    bundle_dir = export_batch_bundle(batch_id, db, store, cfg.data_dir / "exports")
    manifest = json.loads((bundle_dir / "manifest.json").read_text(encoding="utf-8"))
    return {"bundle_path": str(bundle_dir), "manifest": manifest}
