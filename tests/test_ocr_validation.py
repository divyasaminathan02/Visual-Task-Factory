"""Unit tests for independent OpenCV OCR unit-label verification."""

from pathlib import Path
import cv2
import numpy as np

from src.core.schemas import OCRStatus, PanelConfig
from src.factory.panel_generator import IndustrialPanelGenerator
from src.storage.artifacts import ArtifactStore
from src.validation.cv_verifier import VisualValidator
from src.validation.ocr_verifier import UnitLabelOCRVerifier, normalize_unit_label


def test_normalize_unit_label() -> None:
    assert normalize_unit_label("psi") == "PSI"
    assert normalize_unit_label("[bar]") == "bar"
    assert normalize_unit_label("kpa") == "kPa"
    assert normalize_unit_label("deg C") == "°C"
    assert normalize_unit_label("C") == "°C"
    assert normalize_unit_label("°F") == "°F"


def test_ocr_passes_clean_generated_panels(tmp_path: Path) -> None:
    gen = IndustrialPanelGenerator()
    validator = VisualValidator()

    passed_count = 0
    for seed in range(100, 110):
        img, scene = gen.generate(PanelConfig(seed=seed, num_gauges=2), task_id=f"ocr_clean_{seed}")
        img_path = tmp_path / f"ocr_clean_{seed}.png"
        img.save(img_path)
        report = validator.verify(img_path, scene)
        assert report.passed, f"Clean panel {seed} failed: {report.rejection_reasons}"
        assert len(report.ocr_measurements) == len(scene.gauges)
        if report.ocr_status == OCRStatus.PASS:
            passed_count += 1
    assert passed_count >= 8


def test_ocr_catches_unit_substitution(tmp_path: Path) -> None:
    gen = IndustrialPanelGenerator()
    validator = VisualValidator()

    img, scene = gen.generate(PanelConfig(seed=201, num_gauges=1), task_id="ocr_sub")
    img_path = tmp_path / "ocr_sub.png"
    img.save(img_path)

    mut_scene = scene.model_copy(deep=True)
    orig = mut_scene.gauges[0].unit
    mut_scene.gauges[0].unit = "kPa" if orig != "kPa" else "bar"

    report = validator.verify(img_path, mut_scene)
    assert not report.passed
    assert report.ocr_status == OCRStatus.FAIL
    assert report.ocr_measurements[0].status == OCRStatus.FAIL


def test_ocr_catches_missing_unit_label(tmp_path: Path) -> None:
    gen = IndustrialPanelGenerator()
    validator = VisualValidator()

    img, scene = gen.generate(PanelConfig(seed=202, num_gauges=1), task_id="ocr_missing")
    img_path = tmp_path / "ocr_missing.png"
    img.save(img_path)

    arr = cv2.imread(str(img_path), cv2.IMREAD_COLOR)
    g0 = scene.gauges[0]
    cx, cy = g0.center
    r = g0.radius
    y_frac = 0.25 if g0.secondary_unit else 0.34
    yc = cy + int(r * y_frac)
    cv2.rectangle(arr, (cx - int(r * 0.32), yc - int(r * 0.11)), (cx + int(r * 0.32), yc + int(r * 0.11)), (244, 246, 248), -1)
    cv2.imwrite(str(img_path), arr)

    report = validator.verify(img_path, scene)
    assert not report.passed
    assert report.ocr_status == OCRStatus.FAIL


def test_ocr_surfaces_needs_review_on_ambiguous_region(tmp_path: Path) -> None:
    gen = IndustrialPanelGenerator()
    img, scene = gen.generate(PanelConfig(seed=203, num_gauges=1), task_id="ocr_ambig")
    img_path = tmp_path / "ocr_ambig.png"
    img.save(img_path)

    arr = cv2.imread(str(img_path), cv2.IMREAD_COLOR)
    g0 = scene.gauges[0]
    cx, cy = g0.center
    r = g0.radius
    y_frac = 0.25 if g0.secondary_unit else 0.34
    yc = cy + int(r * y_frac)
    # Partially smear the unit label so foreground exists but confidence/margin drops
    roi = arr[yc - 12 : yc + 12, cx - 28 : cx + 28]
    arr[yc - 12 : yc + 12, cx - 28 : cx + 28] = cv2.GaussianBlur(roi, (7, 7), 2.5)
    # Add a synthetic dark smudge bar to create ambiguity
    cv2.line(arr, (cx - 12, yc - 2), (cx + 12, yc + 2), (60, 60, 60), 2)

    verifier = UnitLabelOCRVerifier()
    meas = verifier.verify_gauge_unit(arr, g0)
    assert meas.status in (OCRStatus.NEEDS_REVIEW, OCRStatus.FAIL)
