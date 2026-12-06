"""Independent Harbor verifier for batch_vtf_100_s004_q5 (spatial_relationship)."""

import json
import os
from pathlib import Path
import re

EXPECTED = "CORE COOLANT TEMP"
SCORING_FORMAT = "case_insensitive_exact"
ANSWER_TYPE = "string"
TOLERANCE = 0.0


def _answer_path() -> Path:
    env_p = os.environ.get("IVB_ANSWER_PATH")
    if env_p:
        return Path(env_p)
    for candidate in (
        Path("/app/answer.txt"),
        Path("/logs/artifacts/answer.txt"),
        Path("/logs/artifacts/app/answer.txt"),
    ):
        if candidate.exists():
            return candidate
    return Path("/app/answer.txt")


def _normalize_bool(val: str) -> str:
    low = val.strip().lower()
    if low in ("true", "yes", "1", "on", "active"):
        return "true"
    if low in ("false", "no", "0", "off", "inactive"):
        return "false"
    return low


def _extract_number(raw: str) -> float:
    matches = re.findall(r"[-+]?\d*\.\d+|[-+]?\d+", raw.replace(",", ""))
    assert len(matches) == 1, f"Expected single numeric value, got {raw!r}"
    return float(matches[0])


def test_visual_task_answer() -> None:
    ans_file = _answer_path()
    assert ans_file.exists(), f"Missing answer file: {ans_file}"
    raw = ans_file.read_text(encoding="utf-8").strip()
    assert raw, "Answer file is empty"

    if SCORING_FORMAT == "numeric_tolerance":
        pred_val = _extract_number(raw)
        gt_val = float(EXPECTED)
        assert abs(pred_val - gt_val) <= TOLERANCE, (
            f"Numeric error {abs(pred_val - gt_val):.4f} > tolerance {TOLERANCE} "
            f"(pred={pred_val}, expected={gt_val})"
        )
    elif ANSWER_TYPE == "boolean":
        assert _normalize_bool(raw) == _normalize_bool(EXPECTED), (
            f"Boolean mismatch: pred={raw!r}, expected={EXPECTED!r}"
        )
    elif SCORING_FORMAT == "set_match":
        pred_set = {s.strip().lower() for s in re.split(r"[,\n]+", raw) if s.strip()}
        gt_set = {s.strip().lower() for s in json.loads(EXPECTED)} if EXPECTED.startswith("[") else {
            s.strip().lower() for s in EXPECTED.split(",") if s.strip()
        }
        assert pred_set == gt_set, f"Set mismatch: pred={pred_set}, expected={gt_set}"
    elif SCORING_FORMAT == "case_insensitive_exact":
        assert raw.lower() == EXPECTED.strip().lower(), (
            f"Case-insensitive mismatch: pred={raw!r}, expected={EXPECTED!r}"
        )
    else:
        assert raw == EXPECTED.strip(), f"Exact mismatch: pred={raw!r}, expected={EXPECTED!r}"
