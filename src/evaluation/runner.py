"""Resumable, deduplicated evaluation runner with retry logic and zero GT leakage."""

from pathlib import Path
import time
from typing import Callable, Optional

from src.core.schemas import (
    EvalPredictionRecord,
    MetricsReport,
    ModelProviderConfig,
    QuestionTask,
)
from src.evaluation.adapters import (
    BaseVLMClient,
    InvalidProviderResponseError,
    PermanentProviderError,
    RetryableProviderError,
    create_vlm_client,
)
from src.evaluation.metrics import compute_dataset_hash, compute_eval_metrics
from src.evaluation.scoring import score_prediction
from src.storage.artifacts import ArtifactStore
from src.storage.database import DatabaseManager


class EvaluationRunner:
    """Executes VLM evaluation on validated QuestionTasks with resumable persistence."""

    def __init__(
        self,
        db: Optional[DatabaseManager] = None,
        store: Optional[ArtifactStore] = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.db = db
        self.store = store
        self.sleep_fn = sleep_fn

    def _invoke_with_retries(
        self, client: BaseVLMClient, image_path: Path, prompt: str, max_retries: int
    ):
        attempt = 0
        while True:
            try:
                return client.predict(image_path, prompt)
            except PermanentProviderError:
                # Never retry authentication or configuration failures
                raise
            except (RetryableProviderError, InvalidProviderResponseError):
                if attempt >= max_retries:
                    raise
                backoff = min(2.0 ** attempt * 0.25, 4.0)
                self.sleep_fn(backoff)
                attempt += 1

    def run(
        self,
        run_id: str,
        batch_id: str,
        tasks: list[QuestionTask],
        image_paths: dict[str, Path],
        provider_config: ModelProviderConfig,
        client: Optional[BaseVLMClient] = None,
        prompt_template_version: str = "v1",
        valid_task_ids: Optional[set[str]] = None,
    ) -> tuple[list[EvalPredictionRecord], MetricsReport]:
        """Evaluate all valid tasks, resuming from existing SQLite predictions if present."""
        active_tasks = [
            t for t in tasks if (valid_task_ids is None or t.task_id in valid_task_ids)
        ]
        vlm = client or create_vlm_client(provider_config)
        dataset_hash = compute_dataset_hash(active_tasks)

        existing_preds: dict[str, EvalPredictionRecord] = {}
        if self.db is not None:
            self.db.insert_eval_run(
                run_id=run_id,
                batch_id=batch_id,
                model_name=provider_config.model_name,
                adapter_type=provider_config.provider.value,
                prompt_template_version=prompt_template_version,
                config_json=provider_config.model_dump(mode="json"),
                dataset_hash=dataset_hash,
                status="running",
            )
            for row in self.db.list_eval_predictions(run_id):
                existing_preds[row.task_id] = row

        predictions: list[EvalPredictionRecord] = []
        for task in active_tasks:
            if task.task_id in existing_preds:
                predictions.append(existing_preds[task.task_id])
                continue

            img_path = image_paths[task.scene_task_id]
            pred_id = f"{run_id}__{task.task_id}"

            try:
                # Strict isolation: pass ONLY image_path and task.prompt
                resp = self._invoke_with_retries(
                    vlm, img_path, task.prompt, provider_config.max_retries
                )
                parse_res, is_ok, num_err = score_prediction(task, resp.raw_text)
                record = EvalPredictionRecord(
                    id=pred_id,
                    run_id=run_id,
                    task_id=task.task_id,
                    model_name=resp.model_name,
                    provider=resp.provider,
                    raw_response=resp.raw_text,
                    parsed_answer=parse_res.parsed_value,
                    parse_status=parse_res.status,
                    is_correct=is_ok,
                    numeric_error=num_err,
                    latency_ms=resp.latency_ms,
                    token_usage=resp.token_usage,
                )
            except Exception as exc:
                record = EvalPredictionRecord(
                    id=pred_id,
                    run_id=run_id,
                    task_id=task.task_id,
                    model_name=provider_config.model_name,
                    provider=provider_config.provider,
                    is_correct=False,
                    error_type=type(exc).__name__,
                    error_message=str(exc),
                )

            if self.db is not None:
                self.db.insert_eval_prediction(record)
            predictions.append(record)

        report = compute_eval_metrics(
            run_id=run_id,
            batch_id=batch_id,
            provider_config=provider_config,
            tasks=active_tasks,
            predictions=predictions,
            prompt_template_version=prompt_template_version,
        )

        if self.db is not None:
            self.db.complete_eval_run(run_id, status="completed")
        if self.store is not None:
            self.store.save_evaluation_report(batch_id, report)

        return predictions, report
