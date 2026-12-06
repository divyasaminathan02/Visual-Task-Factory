"""Domain-specific visual-data mutation testing framework for VisualValidator."""

from collections import defaultdict
from pathlib import Path
import cv2
import numpy as np
from pydantic import BaseModel, Field

from src.core.schemas import DifficultyLevel, PanelConfig, PanelSceneGraph, TrapType
from src.factory.panel_generator import IndustrialPanelGenerator
from src.storage.artifacts import ArtifactStore
from src.validation.cv_verifier import VisualValidator


class MutationRecord(BaseModel):
    sample_id: str
    mutation_type: str
    expected_passed: bool
    actual_passed: bool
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
    by_mutation_type: dict[str, MutationTypeSummary] = Field(default_factory=dict)
    records: list[MutationRecord] = Field(default_factory=list)


MUTATION_TYPES = [
    "needle_displacement",
    "scale_reversal",
    "unit_label_substitution",
    "warning_indicator_color_change",
    "missing_label",
    "low_contrast",
    "perspective_distortion",
    "distractor_needle",
    "occlusion",
    "metadata_gt_mismatch",
]


def apply_visual_mutation(
    mutation_type: str,
    image_path: Path,
    scene: PanelSceneGraph,
    out_image_path: Path,
) -> PanelSceneGraph:
    """Apply a controlled visual or metadata mutation and return the mutated scene copy."""
    arr = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    mut_scene = scene.model_copy(deep=True)
    g0 = mut_scene.gauges[0]
    cx, cy = g0.center
    r = g0.radius

    if mutation_type == "needle_displacement":
        cv2.circle(arr, (cx, cy), int(r * 0.72), (244, 246, 248), -1)
        fake_ang = np.radians(g0.needle_angle_deg + 50.0)
        tip = (int(cx + r * 0.70 * np.cos(fake_ang)), int(cy + r * 0.70 * np.sin(fake_ang)))
        cv2.line(arr, (cx, cy), tip, (38, 38, 215), 5)

    elif mutation_type == "scale_reversal":
        # Flip reversed flag in metadata without re-rendering image
        g0.is_reversed = not g0.is_reversed
        g0.needle_angle_deg = (
            (g0.start_angle_deg + g0.sweep_angle_deg)
            - (g0.needle_angle_deg - g0.start_angle_deg)
        )

    elif mutation_type == "unit_label_substitution":
        g0.unit = "kPa" if g0.unit != "kPa" else "bar"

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
        arr = np.full_like(arr, 128)

    elif mutation_type == "perspective_distortion":
        h, w = arr.shape[:2]
        src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
        dst = np.float32([[w * 0.25, h * 0.25], [w * 0.75, h * 0.2], [w * 0.7, h * 0.75], [w * 0.2, h * 0.8]])
        mat = cv2.getPerspectiveTransform(src, dst)
        arr = cv2.warpPerspective(arr, mat, (w, h), borderValue=(22, 26, 32))
        mut_scene.distortion.perspective_matrix = [[float(v) for v in row] for row in mat]

    elif mutation_type == "distractor_needle":
        # Erase declared distractor or inject an un-declared distractor / erase primary
        if g0.distractor_angle_deg is not None:
            cv2.circle(arr, (cx, cy), int(r * 0.65), (244, 246, 248), -1)
        else:
            g0.distractor_angle_deg = (g0.needle_angle_deg + 75.0) % 360.0

    elif mutation_type == "occlusion":
        cv2.rectangle(arr, (cx - int(r * 0.65), cy - int(r * 0.65)), (cx + int(r * 0.65), cy + int(r * 0.65)), (15, 15, 15), -1)

    elif mutation_type == "metadata_gt_mismatch":
        g0.needle_angle_deg = (g0.needle_angle_deg + 40.0) % 360.0
        g0.true_value = round(g0.true_value + 50.0, 2)

    else:
        raise ValueError(f"Unknown mutation_type: {mutation_type}")

    out_image_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_image_path), arr)
    return mut_scene


def run_visual_mutation_suite(
    work_dir: Path,
    validator: VisualValidator | None = None,
) -> MutationSuiteReport:
    """Run clean panels + all 10 visual mutation types and compute precision/recall/FAR/FRR."""
    val = validator or VisualValidator()
    pgen = IndustrialPanelGenerator()
    store = ArtifactStore(work_dir / "batches")

    records: list[MutationRecord] = []

    # 1. Clean baseline panels across all 4 difficulty levels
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
                expected_passed=True,
                actual_passed=rep.passed,
                detected=rep.passed,
                rejection_reasons=rep.rejection_reasons,
            )
        )

    # 2. Apply all 10 visual mutations on the clean easy & adversarial panels
    by_type: dict[str, list[bool]] = defaultdict(list)
    base_sid, base_ip, base_sc = clean_paths[0]
    for mtype in MUTATION_TYPES:
        out_ip = work_dir / "mutated" / f"{base_sid}_{mtype}.png"
        mut_sc = apply_visual_mutation(mtype, base_ip, base_sc, out_ip)
        rep = val.verify(out_ip, mut_sc)
        detected = not rep.passed
        by_type[mtype].append(detected)
        records.append(
            MutationRecord(
                sample_id=f"{base_sid}_{mtype}",
                mutation_type=mtype,
                expected_passed=False,
                actual_passed=rep.passed,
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

    # Positive class = "invalid/mutated": TP=detected_mut, FP=false_rej, FN=missed_mut
    precision = round(detected_mut / (detected_mut + false_rej), 4) if (detected_mut + false_rej) else 0.0
    recall = det_rate

    summaries = {
        mtype: MutationTypeSummary(
            total=len(flags),
            detected=sum(1 for f in flags if f),
            missed=sum(1 for f in flags if not f),
            detection_rate=round(sum(1 for f in flags if f) / len(flags), 4),
        )
        for mtype, flags in by_type.items()
    }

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
        by_mutation_type=summaries,
        records=records,
    )
