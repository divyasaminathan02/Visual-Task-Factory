"""Unambiguous answer parsing and normalization for VLM responses."""

import re
from typing import Optional

from src.core.schemas import (
    AnswerType,
    ParseResult,
    ParseStatus,
    QuestionCategory,
    QuestionTask,
)

_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])[-+]?\d+(?:\.\d+)?(?![A-Za-z0-9_])")

_ZONE_SYNONYMS = {
    "safe": "safe",
    "green": "safe",
    "normal": "safe",
    "caution": "caution",
    "amber": "caution",
    "yellow": "caution",
    "warning": "caution",
    "danger": "danger",
    "red": "danger",
    "critical": "danger",
}

_LED_STATES = {"green", "amber", "red", "off"}


def _parse_numeric(raw_text: str, integer_only: bool = False) -> ParseResult:
    cleaned = raw_text.strip()
    if not cleaned:
        return ParseResult(status=ParseStatus.UNPARSEABLE, reason="Empty response")

    matches = _NUMBER_RE.findall(cleaned)
    if not matches:
        return ParseResult(status=ParseStatus.UNPARSEABLE, reason="No numeric token found")

    unique_vals: list[float] = []
    for m in matches:
        val = float(m)
        if not any(abs(val - u) < 1e-9 for u in unique_vals):
            unique_vals.append(val)

    if len(unique_vals) > 1:
        return ParseResult(
            status=ParseStatus.AMBIGUOUS,
            reason=f"Multiple distinct numeric candidates: {unique_vals}",
        )

    val = unique_vals[0]
    if integer_only:
        if abs(val - round(val)) > 1e-6:
            return ParseResult(
                status=ParseStatus.UNPARSEABLE,
                reason=f"Expected integer but got float {val}",
            )
        return ParseResult(status=ParseStatus.OK, parsed_value=str(int(round(val))))
    return ParseResult(status=ParseStatus.OK, parsed_value=f"{val:g}")


def _parse_boolean(raw_text: str) -> ParseResult:
    tokens = set(re.findall(r"[a-z]+", raw_text.lower()))
    has_true = bool(tokens & {"true", "yes", "active", "on"})
    has_false = bool(tokens & {"false", "no", "inactive", "off"})
    if has_true and has_false:
        return ParseResult(status=ParseStatus.AMBIGUOUS, reason="Conflicting boolean tokens")
    if has_true:
        return ParseResult(status=ParseStatus.OK, parsed_value="true")
    if has_false:
        return ParseResult(status=ParseStatus.OK, parsed_value="false")
    return ParseResult(status=ParseStatus.UNPARSEABLE, reason="No boolean token found")


def _parse_categorical(raw_text: str, question: QuestionTask) -> ParseResult:
    tokens = re.findall(r"[a-z]+", raw_text.lower())
    if not tokens:
        return ParseResult(status=ParseStatus.UNPARSEABLE, reason="Empty categorical response")

    if question.category == QuestionCategory.THRESHOLD_SAFETY_ZONE or question.ground_truth in {
        "safe",
        "caution",
        "danger",
    }:
        matched = {_ZONE_SYNONYMS[t] for t in tokens if t in _ZONE_SYNONYMS}
        if len(matched) > 1:
            return ParseResult(
                status=ParseStatus.AMBIGUOUS, reason=f"Multiple zone labels found: {sorted(matched)}"
            )
        if len(matched) == 1:
            return ParseResult(status=ParseStatus.OK, parsed_value=next(iter(matched)))
        return ParseResult(status=ParseStatus.UNPARSEABLE, reason="No valid safety zone found")

    # LED state or other categorical
    matched_led = {t for t in tokens if t in _LED_STATES}
    if len(matched_led) > 1:
        return ParseResult(
            status=ParseStatus.AMBIGUOUS, reason=f"Multiple LED states found: {sorted(matched_led)}"
        )
    if len(matched_led) == 1:
        return ParseResult(status=ParseStatus.OK, parsed_value=next(iter(matched_led)))
    return ParseResult(status=ParseStatus.UNPARSEABLE, reason="No valid categorical label found")


def _parse_list_str(raw_text: str) -> ParseResult:
    cleaned = raw_text.strip().strip("[]").strip()
    if not cleaned:
        return ParseResult(status=ParseStatus.UNPARSEABLE, reason="Empty list response")
    if cleaned.upper() in {"NONE", "NO ACTIVE WARNINGS", "N/A"}:
        return ParseResult(status=ParseStatus.OK, parsed_value="NONE")

    parts = [p.strip().strip("'\"").strip() for p in re.split(r"[,\n;]+", cleaned)]
    parts = [p for p in parts if p]
    if not parts:
        return ParseResult(status=ParseStatus.UNPARSEABLE, reason="No list items extracted")
    # Canonical sorted comma-separated string
    dedup = sorted(dict.fromkeys(parts))
    return ParseResult(status=ParseStatus.OK, parsed_value=", ".join(dedup))


def _parse_string(raw_text: str) -> ParseResult:
    cleaned = raw_text.strip().strip("'\"").rstrip(".").strip()
    if not cleaned:
        return ParseResult(status=ParseStatus.UNPARSEABLE, reason="Empty string response")
    return ParseResult(status=ParseStatus.OK, parsed_value=cleaned)


def parse_model_response(question: QuestionTask, raw_text: Optional[str]) -> ParseResult:
    """Parse raw model text according to the question's `AnswerType`."""
    if raw_text is None:
        return ParseResult(status=ParseStatus.UNPARSEABLE, reason="Null response")

    atype = question.answer_type
    if atype == AnswerType.FLOAT:
        return _parse_numeric(raw_text, integer_only=False)
    if atype == AnswerType.INT:
        return _parse_numeric(raw_text, integer_only=True)
    if atype == AnswerType.BOOLEAN:
        return _parse_boolean(raw_text)
    if atype == AnswerType.CATEGORICAL:
        return _parse_categorical(raw_text, question)
    if atype == AnswerType.LIST_STR:
        return _parse_list_str(raw_text)
    return _parse_string(raw_text)
