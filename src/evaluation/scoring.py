"""AnswerType and ScoringFormat-driven scoring engine."""

from typing import Optional

from src.core.schemas import (
    AnswerType,
    ParseResult,
    ParseStatus,
    QuestionTask,
    ScoringFormat,
)
from src.evaluation.parser import parse_model_response


def score_prediction(
    question: QuestionTask,
    raw_response: Optional[str],
) -> tuple[ParseResult, bool, Optional[float]]:
    """Parse and score a raw model response against `question.ground_truth`.

    Dispatches strictly on `question.answer_type` and `question.scoring_format`.
    Returns: (ParseResult, is_correct, numeric_error)
    """
    parsed = parse_model_response(question, raw_response)
    if parsed.status != ParseStatus.OK or parsed.parsed_value is None:
        return parsed, False, None

    pred = parsed.parsed_value
    gt = question.ground_truth

    if question.scoring_format == ScoringFormat.NUMERIC_TOLERANCE or question.answer_type in {
        AnswerType.FLOAT,
        AnswerType.INT,
    }:
        try:
            pred_num = float(pred)
            gt_num = float(gt)
        except ValueError:
            return parsed, False, None
        num_err = round(abs(pred_num - gt_num), 6)
        tol = question.tolerance if question.tolerance is not None else 0.0
        if question.scoring_format == ScoringFormat.EXACT_MATCH:
            return parsed, (num_err == 0.0), num_err
        return parsed, (num_err <= tol + 1e-9), num_err

    if question.scoring_format == ScoringFormat.SET_MATCH or question.answer_type == AnswerType.LIST_STR:
        if gt.strip().upper() == "NONE":
            is_ok = pred.strip().upper() == "NONE"
            return parsed, is_ok, None
        pred_set = {p.strip().lower() for p in pred.split(",") if p.strip()}
        gt_set = {g.strip().lower() for g in gt.split(",") if g.strip()}
        return parsed, (pred_set == gt_set), None

    if question.scoring_format == ScoringFormat.EXACT_MATCH:
        return parsed, (pred.strip() == gt.strip()), None

    # CASE_INSENSITIVE_EXACT (default for string/boolean/categorical)
    return parsed, (pred.strip().lower() == gt.strip().lower()), None
