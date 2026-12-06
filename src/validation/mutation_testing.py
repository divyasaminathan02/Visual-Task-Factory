"""Industrial Visual Perturbation & Validator Reliability Framework.

Evaluates `VisualValidator` (OpenCV + independent OCR) against paired clean
and controlled perturbed panel scenes across six industrial defect families.
"""

from collections import defaultdict
from pathlib import Path
from typing import Literal
import cv2
import numpy as np
from pydantic import BaseModel, Field

from src.core.schemas import DifficultyLevel, OCRStatus, PanelConfig, PanelSceneGraph, TrapType
from src.factory.panel_generator import IndustrialPanelGenerator
from src.storage.artifacts import ArtifactStore
from src.validation.cv_verifier import VisualValidator

SeverityLevel = Literal["mild", "moderate", "severe"]

PERTURBATION_FAMILIES: dict[str, str] = {
    "needle_displacement": "instrument_geometry",
    "scale_reversal": "instrument_geometry",
    "metadata_gt_mismatch": "instrument_geometry",
    "unit_label_substitution": "semantic_labels",
    "missing_label": "semantic_labels",
    "warning_indicator_color_change": "indicator_state",
    "low_contrast": "visual_quality",
    "occlusion": "visual_quality",
    "perspective_distortion": "perspective_layout",
    "distractor_needle": "adversarial_ambiguity",
}

MUTATION_TYPES = list(PERTURBATION_FAMILIES.keys())


class MutationRecord(BaseModel):
    sample_id: str
    mutation_type: str
    family: str = "clean"
    severity: str = "clean"
    seed: int = 42
    expected_passed: bool
    actual_passed: bool
    ocr_status: str = "PASS"
    detected: bool
    rejection_reasons: list[str] = Field(default_factory=list)


class MutationTypeSummary(BaseModel):
    total: int
    detected: int
    missed: int
    detection_rate: float


class MutationSuiteReport(BaseModel):
    clean_total: int
    clean_passed: int
    false_rejections: int
    false_rejection_rate: float
    total_mutations: int
    detected_mutations: int
    missed_mutations: int
    false_acceptances: int
    false_acceptance_rate: float
    detection_rate: float
    precision: float
    recall: float
    f1_score: float = 0.0
    needs_review_count: int = 0
    needs_review_rate: float = 0.0
    by_mutation_type: dict[str, MutationTypeSummary] = Field(default_factory=dict)
    by_family: dict[str, MutationTypeSummary] = Field(default_factory=dict)
    by_severity: dict[str, MutationTypeSummary] = Field(default_factory=dict)
    records: list[MutationRecord] = Field(default_factory=list)


def apply_visual_mutation(
    mutation_type: str,
    image_path: Path,
    scene: PanelSceneGraph,
    out_image_path: Path,
    severity: SeverityLevel = "severe",
    seed: int = 42,
) -> PanelSceneGraph:
    """Apply a controlled visual or metadata perturbation and return the perturbed scene."""
    arr = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    mut_scene = scene.model_copy(deep=True)
    g0 = mut_scene.gauges[0]
    cx, cy = g0.center
    r = g0.radius
    rng = np.random.default_rng(seed)

    if mutation_type == "needle_displacement":
        delta_deg = {"mild": 12.0, "moderate": 28.0, "severe": 50.0}[severity]
        cv2.circle(arr, (cx, cy), int(r * 0.72), (244, 246, 248), -1)
        fake_ang = np.radians(g0.needle_angle_deg + delta_deg)
        tip = (int(cx + r * 0.70 * np.cos(fake_ang)), int(cy + r * 0.70 * np.sin(fake_ang)))
        cv2.line(arr, (cx, cy), tip, (38, 38, 215), 5)

    elif mutation_type == "scale_reversal":
        g0.is_reversed = not g0.is_reversed
        g0.needle_angle_deg = (
            (g0.start_angle_deg + g0.sweep_angle_deg)
            - (g0.needle_angle_deg - g0.start_angle_deg)
        )

    elif mutation_type == "unit_label_substitution":
        alt_units = [u for u in ("PSI", "bar", "kPa", "°C", "°F") if u != g0.unit]
        g0.unit = str(rng.choice(alt_units))

    elif mutation_type == "warning_indicator_color_change":
        w0 = mut_scene.warnings[0]
        b = w0.bbox
        if w0.active:
            cv2.rectangle(arr, (b.x1 + 2, b.y1 + 2), (b.x2 - 2, b.y2 - 2), (50, 50, 50), -1)
        else:
            cv2.rectangle(arr, (b.x1 + 2, b.y1 + 2), (b.x2 - 2, b.y2 - 2), (42, 42, 220), -1)

    elif mutation_type == "missing_label":
        cv2.rectangle(arr, (cx - r + 10, cy + r + 8), (cx + r - 10, cy + r + 34), (20, 24, 30), -1)

    elif mutation_type == "low_contrast":
        alpha = {"mild": 0.45, "moderate": 0.25, "severe": 0.0}[severity]
        arr = np.clip(128.0 + alpha * (arr.astype(np.float32) - 128.0), 0, 255).astype(np.uint8)

    elif mutation_type == "perspective_distortion":
        h, w = arr.shape[:2]
        inset = {"mild": 0.08, "moderate": 0.15, "severe": 0.25}[severity]
        src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
        dst = np.float32([
            [w * inset, h * inset],
            [w * (1.0 - inset), h * (inset * 0.8)],
            [w * (1.0 - inset * 1.1), h * (1.0 - inset)],
            [w * (inset * 0.8), h * (1.0 - inset * 0.8)],
        ])
        mat = cv2.getPerspectiveTransform(src, dst)
        arr = cv2.warpPerspective(arr, mat, (w, h), borderValue=(22, 26, 32))
        mut_scene.distortion.perspective_matrix = [[float(v) for v in row] for row in mat]

    elif mutation_type == "distractor_needle":
        if g0.distractor_angle_deg is not None:
            cv2.circle(arr, (cx, cy), int(r * 0.65), (244, 246, 248), -1)
        else:
            g0.distractor_angle_deg = (g0.needle_angle_deg + 75.0) % 360.0

    elif mutation_type == "occlusion":
        frac = {"mild": 0.35, "moderate": 0.50, "severe": 0.65}[severity]
        cv2.rectangle(
            arr,
            (cx - int(r * frac), cy - int(r * frac)),
            (cx + int(r * frac), cy + int(r * frac)),
            (15, 15, 15),
            -1,
        )

    elif mutation_type == "metadata_gt_mismatch":
        shift = {"mild": 15.0, "moderate": 28.0, "severe": 40.0}[severity]
        g0.needle_angle_deg = (g0.needle_angle_deg + shift) % 360.0
        g0.true_value = round(g0.true_value + shift, 2)

    else:
        raise ValueError(f"Unknown mutation_type: {mutation_type}")

    out_image_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_image_path), arr)
    return mut_scene


def _summarize(flags_by_key: dict[str, list[bool]]) -> dict[str, MutationTypeSummary]:
    return {
        key: MutationTypeSummary(
            total=len(flags),
            detected=sum(1 for f in flags if f),
            missed=sum(1 for f in flags if not f),
            detection_rate=round(sum(1 for f in flags if f) / len(flags), 4),
        )
        for key, flags in flags_by_key.items()
    }


def run_visual_mutation_suite(
    work_dir: Path,
    validator: VisualValidator | None = None,
    severities: tuple[SeverityLevel, ...] = ("severe",),
) -> MutationSuiteReport:
    """Run paired clean panels + controlled visual perturbations and compute reliability metrics."""
    val = validator or VisualValidator()
    pgen = IndustrialPanelGenerator()
    store = ArtifactStore(work_dir / "batches")

    records: list[MutationRecord] = []

    clean_configs = [
        ("clean_easy", PanelConfig(seed=401, difficulty=DifficultyLevel.EASY)),
        ("clean_med", PanelConfig(seed=402, difficulty=DifficultyLevel.MEDIUM)),
        ("clean_hard", PanelConfig(seed=403, difficulty=DifficultyLevel.HARD, traps=[TrapType.DUAL_UNIT_SCALE])),
        ("clean_adv", PanelConfig(seed=404, difficulty=DifficultyLevel.ADVERSARIAL)),
    ]
    clean_paths: list[tuple[str, Path, PanelSceneGraph]] = []
    for sid, cfg in clean_configs:
        img, sc = pgen.generate(cfg, sid)
        ip, _ = store.save_panel("mut_clean", sc, img)
        clean_paths.append((sid, ip, sc))
        rep = val.verify(ip, sc)
        records.append(
            MutationRecord(
                sample_id=sid,
                mutation_type="clean",
                family="clean",
                severity="clean",
                seed=cfg.seed,
                expected_passed=True,
                actual_passed=rep.passed,
                ocr_status=rep.ocr_status.value if isinstance(rep.ocr_status, OCRStatus) else str(rep.ocr_status),
                detected=rep.passed,
                rejection_reasons=rep.rejection_reasons,
            )
        )

    by_type: dict[str, list[bool]] = defaultdict(list)
    by_family: dict[str, list[bool]] = defaultdict(list)
    by_severity: dict[str, list[bool]] = defaultdict(list)

    base_sid, base_ip, base_sc = clean_paths[0]
    for sev in severities:
        for idx, mtype in enumerate(MUTATION_TYPES):
            fam = PERTURBATION_FAMILIES[mtype]
            out_ip = work_dir / "mutated" / f"{base_sid}_{mtype}_{sev}.png"
            mut_sc = apply_visual_mutation(mtype, base_ip, base_sc, out_ip, severity=sev, seed=401 + idx)
            rep = val.verify(out_ip, mut_sc)
            detected = not rep.passed
            by_type[mtype].append(detected)
            by_family[fam].append(detected)
            by_severity[sev].append(detected)
            records.append(
                MutationRecord(
                    sample_id=f"{base_sid}_{mtype}_{sev}",
                    mutation_type=mtype,
                    family=fam,
                    severity=sev,
                    seed=401 + idx,
                    expected_passed=False,
                    actual_passed=rep.passed,
                    ocr_status=rep.ocr_status.value if isinstance(rep.ocr_status, OCRStatus) else str(rep.ocr_status),
                    detected=detected,
                    rejection_reasons=rep.rejection_reasons,
                )
            )

    clean_recs = [r for r in records if r.mutation_type == "clean"]
    mut_recs = [r for r in records if r.mutation_type != "clean"]

    clean_total = len(clean_recs)
    clean_passed = sum(1 for r in clean_recs if r.actual_passed)
    false_rej = clean_total - clean_passed
    frr = round(false_rej / clean_total, 4) if clean_total else 0.0

    total_mut = len(mut_recs)
    detected_mut = sum(1 for r in mut_recs if r.detected)
    missed_mut = total_mut - detected_mut
    far = round(missed_mut / total_mut, 4) if total_mut else 0.0
    det_rate = round(detected_mut / total_mut, 4) if total_mut else 0.0

    precision = round(detected_mut / (detected_mut + false_rej), 4) if (detected_mut + false_rej) else 0.0
    recall = det_rate
    f1 = round(2 * precision * recall / (precision + recall), 4) if (precision + recall) else 0.0

    needs_review_count = sum(1 for r in records if r.ocr_status == OCRStatus.NEEDS_REVIEW.value)
    needs_review_rate = round(needs_review_count / len(records), 4) if records else 0.0

    return MutationSuiteReport(
        clean_total=clean_total,
        clean_passed=clean_passed,
        false_rejections=false_rej,
        false_rejection_rate=frr,
        total_mutations=total_mut,
        detected_mutations=detected_mut,
        missed_mutations=missed_mut,
        false_acceptances=missed_mut,
        false_acceptance_rate=far,
        detection_rate=det_rate,
        precision=precision,
        recall=recall,
        f1_score=f1,
        needs_review_count=needs_review_count,
        needs_review_rate=needs_review_rate,
        by_mutation_type=_summarize(by_type),
        by_family=_summarize(by_family),
        by_severity=_summarize(by_severity),
        records=records,
    )
