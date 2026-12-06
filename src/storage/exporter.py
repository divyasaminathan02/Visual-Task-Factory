"""Reproducible, secret-free benchmark export bundle generator."""

import csv
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from src import __version__
from src.core.schemas import QuestionTask
from src.evaluation.metrics import compute_dataset_hash
from src.storage.artifacts import ArtifactStore
from src.storage.database import DatabaseManager


def export_batch_bundle(
    batch_id: str,
    db: DatabaseManager,
    store: ArtifactStore,
    export_root: Path,
) -> Path:
    """Export a self-contained, secret-free benchmark bundle for `batch_id`.

    Bundle contents:
      - manifest.json
      - metadata.jsonl
      - ground_truth.jsonl
      - validation_reports.jsonl
      - predictions.jsonl
      - metrics.json
      - summary.csv
      - images/*.png
    """
    batch = db.get_batch(batch_id)
    if batch is None:
        raise ValueError(f"Batch '{batch_id}' not found")

    bundle_dir = Path(export_root) / f"{batch_id}_export"
    images_out = bundle_dir / "images"
    images_out.mkdir(parents=True, exist_ok=True)

    task_rows, _ = db.list_tasks_paginated(batch_id=batch_id, valid_only=False, limit=50_000, offset=0)
    batch_dir = store.batches_dir / batch_id

    # Collect unique scenes & questions
    questions: list[QuestionTask] = []
    seen_q_files: set[Path] = set()
    seen_scenes: set[str] = set()
    val_reports: list[dict] = []
    scene_metas: list[dict] = []

    for row in task_rows:
        img_src = Path(row["image_path"])
        scene_id = img_src.stem
        if scene_id not in seen_scenes:
            seen_scenes.add(scene_id)
            if img_src.exists():
                shutil.copy2(img_src, images_out / img_src.name)
            meta_src = Path(row["metadata_path"])
            if meta_src.exists():
                scene_metas.append(json.loads(meta_src.read_text(encoding="utf-8")))
            v_row = db.get_validation_report(scene_id)
            if v_row:
                val_reports.append(json.loads(v_row["checks_json"]))

        q_file = batch_dir / "questions" / f"{scene_id}_questions.json"
        if q_file.exists() and q_file not in seen_q_files:
            seen_q_files.add(q_file)
            questions.extend(store.load_questions(q_file))

    # Deduplicate questions by task_id
    q_by_id = {q.task_id: q for q in questions}
    ordered_qs = [q_by_id[k] for k in sorted(q_by_id.keys())]

    (bundle_dir / "metadata.jsonl").write_text(
        "\n".join(json.dumps(m, sort_keys=True) for m in scene_metas),
        encoding="utf-8",
    )
    (bundle_dir / "ground_truth.jsonl").write_text(
        "\n".join(json.dumps(q.model_dump(mode="json"), sort_keys=True) for q in ordered_qs),
        encoding="utf-8",
    )
    (bundle_dir / "validation_reports.jsonl").write_text(
        "\n".join(json.dumps(v, sort_keys=True) for v in val_reports),
        encoding="utf-8",
    )

    # Collect evaluation runs, predictions, and metrics (already secret-free)
    runs, _ = db.list_eval_runs_paginated(batch_id=batch_id, limit=500, offset=0)
    all_preds: list[dict] = []
    metrics_list: list[dict] = []
    for r in runs:
        preds = db.list_eval_predictions(r["id"])
        all_preds.extend(p.model_dump(mode="json") for p in preds)
        m_path = batch_dir / "evaluations" / f"{r['id']}_metrics.json"
        if m_path.exists():
            metrics_list.append(json.loads(m_path.read_text(encoding="utf-8")))

    (bundle_dir / "predictions.jsonl").write_text(
        "\n".join(json.dumps(p, sort_keys=True) for p in all_preds),
        encoding="utf-8",
    )
    (bundle_dir / "metrics.json").write_text(
        json.dumps(metrics_list, indent=2, sort_keys=True),
        encoding="utf-8",
    )

    with (bundle_dir / "summary.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "run_id", "model_name", "provider", "is_mock", "total_tasks",
            "evaluated_tasks", "overall_accuracy", "scored_accuracy",
            "numeric_mae", "numeric_rmse", "mean_latency_ms", "total_tokens",
        ])
        for m in metrics_list:
            writer.writerow([
                m["run_id"], m["model_name"], m["provider"], m["is_mock"],
                m["total_tasks"], m["evaluated_tasks"], m["overall_accuracy"],
                m.get("scored_accuracy"), m.get("numeric_mae"), m.get("numeric_rmse"),
                m["mean_latency_ms"], m["total_tokens"],
            ])

    manifest = {
        "benchmark": "IndustrialVisionBench",
        "version": __version__,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "batch_id": batch_id,
        "batch_name": batch["name"],
        "seed": batch["seed"],
        "generation_config": json.loads(batch["config_json"]),
        "dataset_hash": compute_dataset_hash(ordered_qs),
        "scene_count": len(seen_scenes),
        "task_count": len(ordered_qs),
        "validation_report_count": len(val_reports),
        "eval_run_ids": [r["id"] for r in runs],
        "model_identifiers": sorted({r["model_name"] for r in runs}),
        "prompt_template_versions": sorted({r["prompt_template_version"] for r in runs}),
    }
    (bundle_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return bundle_dir
