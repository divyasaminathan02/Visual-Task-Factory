"""Phase 3 tests: OpenCV pixel validation, corrupted-image rejection, and consistency gate."""

import cv2
import numpy as np
import pytest

from src.core.schemas import (
    BoundingBox,
    DifficultyLevel,
    PanelConfig,
    TrapType,
    ValidationConfig,
)
from src.factory.panel_generator import IndustrialPanelGenerator
from src.factory.question_engine import QuestionGenerator
from src.storage.artifacts import ArtifactStore
from src.storage.database import DatabaseManager
from src.validation.consistency import TaskConsistencyGate
from src.validation.cv_verifier import VisualValidator


@pytest.mark.parametrize("difficulty", list(DifficultyLevel))
@pytest.mark.parametrize("seed", [101, 202, 303])
def test_valid_panels_pass_across_all_difficulties(tmp_path, difficulty, seed):
    gen = IndustrialPanelGenerator()
    validator = VisualValidator()
    store = ArtifactStore(tmp_path / "batches")

    cfg = PanelConfig(seed=seed, difficulty=difficulty)
    img, scene = gen.generate(cfg, task_id=f"v_{difficulty.value}_{seed}")
    img_path, _ = store.save_panel("val_batch", scene, img)

    report = validator.verify(img_path, scene)
    assert report.passed, f"Unexpected rejection for {difficulty.value} seed={seed}: {report.rejection_reasons}"
    assert report.max_needle_angle_error_deg <= 5.0
    assert report.collision_score == 0.0


def test_adversarial_reversed_distractor_and_perspective_pass(tmp_path):
    gen = IndustrialPanelGenerator()
    validator = VisualValidator()
    store = ArtifactStore(tmp_path / "batches")

    cfg = PanelConfig(
        seed=2026,
        difficulty=DifficultyLevel.ADVERSARIAL,
        traps=[TrapType.REVERSED_SCALE, TrapType.DISTRACTOR_NEEDLE, TrapType.PERSPECTIVE_GLARE],
    )
    img, scene = gen.generate(cfg, task_id="adv_cv_01")
    img_path, _ = store.save_panel("val_adv", scene, img)

    report = validator.verify(img_path, scene)
    assert report.passed, f"Adversarial validation failed: {report.rejection_reasons}"
    g0 = report.gauge_measurements[0]
    assert g0.detected_angle_deg is not None
    assert g0.distractor_detected_angle_deg is not None
    assert g0.angle_error_deg <= 5.0
    assert g0.distractor_angle_error_deg <= 6.5


def test_erased_needle_rejected(tmp_path):
    gen = IndustrialPanelGenerator()
    validator = VisualValidator()
    store = ArtifactStore(tmp_path / "batches")

    img, scene = gen.generate(PanelConfig(seed=11, difficulty=DifficultyLevel.EASY), "erased_needle")
    img_path, _ = store.save_panel("corrupt", scene, img)

    # Erase gauge_1 interior with solid white circle
    arr = cv2.imread(str(img_path))
    cx, cy = scene.gauges[0].center
    r = int(scene.gauges[0].radius * 0.72)
    cv2.circle(arr, (cx, cy), r, (244, 246, 248), -1)
    cv2.imwrite(str(img_path), arr)

    report = validator.verify(img_path, scene)
    assert not report.passed
    assert any("gauge_1" in reason for reason in report.rejection_reasons)


def test_rotated_needle_rejected(tmp_path):
    gen = IndustrialPanelGenerator()
    validator = VisualValidator()
    store = ArtifactStore(tmp_path / "batches")

    img, scene = gen.generate(PanelConfig(seed=12, difficulty=DifficultyLevel.EASY), "rotated_needle")
    img_path, _ = store.save_panel("corrupt", scene, img)

    # Erase original needle and paint a fake red needle 60 degrees away
    arr = cv2.imread(str(img_path))
    g = scene.gauges[0]
    cx, cy = g.center
    r = int(g.radius * 0.72)
    cv2.circle(arr, (cx, cy), r, (244, 246, 248), -1)
    fake_ang = np.radians(g.needle_angle_deg + 60.0)
    tip = (int(cx + r * 0.95 * np.cos(fake_ang)), int(cy + r * 0.95 * np.sin(fake_ang)))
    cv2.line(arr, (cx, cy), tip, (38, 38, 215), 5)  # BGR red
    cv2.imwrite(str(img_path), arr)

    report = validator.verify(img_path, scene)
    assert not report.passed
    assert report.gauge_measurements[0].angle_error_deg > 30.0


def test_wrong_led_color_rejected(tmp_path):
    gen = IndustrialPanelGenerator()
    validator = VisualValidator()
    store = ArtifactStore(tmp_path / "batches")

    img, scene = gen.generate(PanelConfig(seed=14, difficulty=DifficultyLevel.EASY), "wrong_led")
    img_path, _ = store.save_panel("corrupt", scene, img)

    arr = cv2.imread(str(img_path))
    led = scene.leds[0]
    # Paint opposite color (if red -> green, else -> red in BGR)
    fake_bgr = (92, 215, 48) if led.state.value == "red" else (48, 48, 230)
    cv2.circle(arr, led.center, led.radius, fake_bgr, -1)
    cv2.imwrite(str(img_path), arr)

    report = validator.verify(img_path, scene)
    assert not report.passed
    assert any(led.id in reason for reason in report.rejection_reasons)


def test_unreadable_warning_indicator_rejected(tmp_path):
    gen = IndustrialPanelGenerator()
    validator = VisualValidator()
    store = ArtifactStore(tmp_path / "batches")

    img, scene = gen.generate(PanelConfig(seed=15, difficulty=DifficultyLevel.EASY), "bad_warn")
    img_path, _ = store.save_panel("corrupt", scene, img)

    # Flip warning_1 visually without updating metadata
    arr = cv2.imread(str(img_path))
    w0 = scene.warnings[0]
    b = w0.bbox
    if w0.active:
        cv2.rectangle(arr, (b.x1 + 2, b.y1 + 2), (b.x2 - 2, b.y2 - 2), (50, 50, 50), -1)
    else:
        cv2.rectangle(arr, (b.x1 + 2, b.y1 + 2), (b.x2 - 2, b.y2 - 2), (42, 42, 220), -1)
    cv2.imwrite(str(img_path), arr)

    report = validator.verify(img_path, scene)
    assert not report.passed
    assert any(w0.id in reason for reason in report.rejection_reasons)


def test_low_contrast_image_rejected(tmp_path):
    gen = IndustrialPanelGenerator()
    validator = VisualValidator()
    store = ArtifactStore(tmp_path / "batches")

    img, scene = gen.generate(PanelConfig(seed=16, difficulty=DifficultyLevel.EASY), "low_contrast")
    img_path, _ = store.save_panel("corrupt", scene, img)

    # Flatten image to near-uniform gray
    arr = np.full((scene.image_height, scene.image_width, 3), 128, dtype=np.uint8)
    cv2.imwrite(str(img_path), arr)

    report = validator.verify(img_path, scene)
    assert not report.passed
    assert report.contrast_score < 0.1


def test_invalid_bounding_boxes_rejected(tmp_path):
    gen = IndustrialPanelGenerator()
    validator = VisualValidator()
    store = ArtifactStore(tmp_path / "batches")

    img, scene = gen.generate(PanelConfig(seed=17, difficulty=DifficultyLevel.EASY), "bad_bbox")
    img_path, _ = store.save_panel("corrupt", scene, img)

    # Force overlapping bounding boxes in metadata
    scene.gauges[1].bbox = BoundingBox(**scene.gauges[0].bbox.model_dump())
    report = validator.verify(img_path, scene)
    assert not report.passed
    assert report.collision_score == 1.0


def test_configurable_thresholds_and_consistency_gate_persistence(tmp_path):
    gen = IndustrialPanelGenerator()
    q_gen = QuestionGenerator()
    db = DatabaseManager(tmp_path / "p3.db")
    store = ArtifactStore(tmp_path / "batches")

    cfg = PanelConfig(seed=42, difficulty=DifficultyLevel.MEDIUM)
    img, scene = gen.generate(cfg, task_id="gate_01")
    img_path, meta_path = store.save_panel("batch_p3", scene, img)
    questions = q_gen.generate_questions(scene)

    db.insert_batch(
        "batch_p3", "Phase 3 Gate", gen.domain_name, cfg.seed, cfg.model_dump(mode="json"), len(questions), 0
    )

    gate = TaskConsistencyGate(config=ValidationConfig())
    report, accepted, rejected = gate.validate_and_filter(
        img_path, scene, questions, batch_id="batch_p3", db=db, store=store, metadata_path=meta_path
    )

    assert report.passed
    assert len(accepted) == len(questions)
    assert len(rejected) == 0

    db_report = db.get_validation_report("gate_01")
    assert db_report is not None
    assert db_report["passed"] == 1

    v_file = tmp_path / "batches" / "batch_p3" / "validation" / "gate_01_validation.json"
    loaded = store.load_validation_report(v_file)
    assert loaded.task_id == "gate_01"
    assert loaded.passed is True
