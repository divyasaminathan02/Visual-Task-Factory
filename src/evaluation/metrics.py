"""Aggregated evaluation metrics, minimal-pair distinction, and confusion matrices."""

from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
from typing import Optional

from src.core.schemas import (
    AnswerType,
    ConfusionMatrix,
    EvalPredictionRecord,
    FailureCase,
    MetricsReport,
    MinimalPairMetrics,
    ModelComparisonReport,
    ModelProviderConfig,
    ParseStatus,
    ProviderType,
    QuestionCategory,
    QuestionTask,
    StratifiedMetric,
)

UNKNOWN_LABEL = "__UNKNOWN__"


def compute_dataset_hash(tasks: list[QuestionTask]) -> str:
    """Deterministic SHA-256 over sorted (task_id, prompt, ground_truth)."""
    canonical = sorted(
        [(t.task_id, t.prompt, t.ground_truth) for t in tasks],
        key=lambda x: x[0],
    )
    return hashlib.sha256(json.dumps(canonical).encode("utf-8")).hexdigest()


def _build_stratified(
    items: list[tuple[QuestionTask, EvalPredictionRecord]]
) -> StratifiedMetric:
    total = len(items)
    correct = sum(1 for _, p in items if p.is_correct)
    scored_total = sum(
        1 for _, p in items if p.error_message is None and p.parse_status == ParseStatus.OK
    )
    acc = round(correct / total, 4) if total > 0 else 0.0
    s_acc = round(correct / scored_total, 4) if scored_total > 0 else None
    return StratifiedMetric(
        correct=correct,
        total=total,
        scored_total=scored_total,
        accuracy=acc,
        scored_accuracy=s_acc,
    )


def _build_confusion_matrix(
    labels: list[str],
    pairs: list[tuple[str, Optional[str], Optional[ParseStatus], Optional[str]]],
) -> Optional[ConfusionMatrix]:
    if not pairs:
        return None
    col_labels = list(labels) + [UNKNOWN_LABEL]
    matrix: dict[str, dict[str, int]] = {
        exp: {pred: 0 for pred in col_labels} for exp in labels
    }
    valid_set = set(labels)
    for exp, pred, status, err in pairs:
        exp_norm = exp.strip().lower()
        if exp_norm not in valid_set:
            continue
        if err is not None or status != ParseStatus.OK or pred is None:
            matrix[exp_norm][UNKNOWN_LABEL] += 1
        else:
            p_norm = pred.strip().lower()
            target = p_norm if p_norm in valid_set else UNKNOWN_LABEL
            matrix[exp_norm][target] += 1
    return ConfusionMatrix(labels=col_labels, matrix=matrix)


def compute_eval_metrics(
    run_id: str,
    batch_id: str,
    provider_config: ModelProviderConfig,
    tasks: list[QuestionTask],
    predictions: list[EvalPredictionRecord],
    prompt_template_version: str = "v1",
) -> MetricsReport:
    """Compute comprehensive benchmark metrics from tasks and predictions."""
    task_map = {t.task_id: t for t in tasks}
    paired: list[tuple[QuestionTask, EvalPredictionRecord]] = [
        (task_map[p.task_id], p) for p in predictions if p.task_id in task_map
    ]

    evaluated = len(paired)
    error_count = sum(1 for _, p in paired if p.error_message is not None)
    unparseable_count = sum(
        1
        for _, p in paired
        if p.error_message is None and p.parse_status != ParseStatus.OK
    )
    scored_total = evaluated - error_count - unparseable_count
    correct_count = sum(1 for _, p in paired if p.is_correct)

    overall_acc = round(correct_count / evaluated, 4) if evaluated > 0 else 0.0
    scored_acc = round(correct_count / scored_total, 4) if scored_total > 0 else None

    num_errors = [
        p.numeric_error
        for _, p in paired
        if p.numeric_error is not None and p.error_message is None and p.parse_status == ParseStatus.OK
    ]
    mae = round(sum(num_errors) / len(num_errors), 4) if num_errors else None
    rmse = (
        round(math.sqrt(sum(e * e for e in num_errors) / len(num_errors)), 4)
        if num_errors
        else None
    )

    latencies = [p.latency_ms for _, p in paired if p.latency_ms > 0]
    mean_lat = round(sum(latencies) / len(latencies), 3) if latencies else 0.0
    total_tokens = sum(
        (p.token_usage.total_tokens or 0) for _, p in paired if p.token_usage is not None
    )

    # Stratifications
    by_cat: dict[str, list[tuple[QuestionTask, EvalPredictionRecord]]] = defaultdict(list)
    by_diff: dict[str, list[tuple[QuestionTask, EvalPredictionRecord]]] = defaultdict(list)
    by_trap: dict[str, list[tuple[QuestionTask, EvalPredictionRecord]]] = defaultdict(list)
    for t, p in paired:
        by_cat[t.category.value].append((t, p))
        by_diff[t.difficulty.value].append((t, p))
        by_trap[t.trap_type.value].append((t, p))

    # Minimal-pair distinction & consistency
    mp_groups: dict[str, dict[str, tuple[QuestionTask, EvalPredictionRecord]]] = defaultdict(dict)
    for t, p in paired:
        if t.minimal_pair_group_id and t.minimal_pair_variant:
            mp_groups[t.minimal_pair_group_id][t.minimal_pair_variant] = (t, p)

    mp_metrics: Optional[MinimalPairMetrics] = None
    if mp_groups:
        completed = 0
        both_correct = 0
        distinguished = 0
        for variants in mp_groups.values():
            if "base" in variants and "perturbed" in variants:
                completed += 1
                t_b, p_b = variants["base"]
                t_p, p_p = variants["perturbed"]
                if p_b.is_correct and p_p.is_correct:
                    both_correct += 1
                    # Must also produce distinct predictions when GT differs
                    if (
                        t_b.ground_truth != t_p.ground_truth
                        and p_b.parsed_answer != p_p.parsed_answer
                    ):
                        distinguished += 1
        mp_metrics = MinimalPairMetrics(
            total_pairs=len(mp_groups),
            completed_pairs=completed,
            both_correct_count=both_correct,
            distinguished_count=distinguished,
            consistency_rate=round(both_correct / completed, 4) if completed > 0 else 0.0,
            distinguished_rate=round(distinguished / completed, 4) if completed > 0 else 0.0,
        )

    # Confusion matrices
    cms: dict[str, ConfusionMatrix] = {}
    zone_pairs = [
        (t.ground_truth, p.parsed_answer, p.parse_status, p.error_message)
        for t, p in paired
        if t.category == QuestionCategory.THRESHOLD_SAFETY_ZONE
        and t.answer_type == AnswerType.CATEGORICAL
    ]
    zone_cm = _build_confusion_matrix(["safe", "caution", "danger"], zone_pairs)
    if zone_cm is not None:
        cms["safety_zone"] = zone_cm

    led_pairs = [
        (t.ground_truth, p.parsed_answer, p.parse_status, p.error_message)
        for t, p in paired
        if t.category == QuestionCategory.SPATIAL_RELATIONSHIP
        and t.answer_type == AnswerType.CATEGORICAL
    ]
    led_cm = _build_confusion_matrix(["green", "amber", "red", "off"], led_pairs)
    if led_cm is not None:
        cms["led_state"] = led_cm

    # Failure analysis
    failures = [
        FailureCase(
            task_id=t.task_id,
            category=t.category,
            difficulty=t.difficulty,
            expected=t.ground_truth,
            parsed_answer=p.parsed_answer,
            parse_status=p.parse_status,
            raw_response=p.raw_response,
            error_message=p.error_message,
        )
        for t, p in paired
        if not p.is_correct
    ]

    return MetricsReport(
        run_id=run_id,
        batch_id=batch_id,
        model_name=provider_config.model_name,
        provider=provider_config.provider,
        is_mock=(provider_config.provider == ProviderType.MOCK),
        dataset_hash=compute_dataset_hash(tasks),
        prompt_template_version=prompt_template_version,
        provider_config=provider_config,
        evaluated_at=datetime.now(timezone.utc).isoformat(),
        total_tasks=len(tasks),
        evaluated_tasks=evaluated,
        error_count=error_count,
        error_rate=round(error_count / evaluated, 4) if evaluated > 0 else 0.0,
        unparseable_count=unparseable_count,
        unparseable_rate=round(unparseable_count / evaluated, 4) if evaluated > 0 else 0.0,
        overall_accuracy=overall_acc,
        scored_accuracy=scored_acc,
        numeric_mae=mae,
        numeric_rmse=rmse,
        mean_latency_ms=mean_lat,
        total_tokens=total_tokens,
        accuracy_by_category={k: _build_stratified(v) for k, v in sorted(by_cat.items())},
        accuracy_by_difficulty={k: _build_stratified(v) for k, v in sorted(by_diff.items())},
        accuracy_by_trap={k: _build_stratified(v) for k, v in sorted(by_trap.items())},
        minimal_pair_metrics=mp_metrics,
        confusion_matrices=cms,
        failure_cases=failures,
    )


def build_comparison_report(batch_id: str, reports: list[MetricsReport]) -> ModelComparisonReport:
    dataset_hash = reports[0].dataset_hash if reports else ""
    return ModelComparisonReport(batch_id=batch_id, dataset_hash=dataset_hash, reports=reports)
