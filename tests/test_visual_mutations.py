"""Automated tests for Stage 3-4 visual validation upgrades & visual mutation-testing suite."""

from src.core.schemas import DifficultyLevel, PanelConfig
from src.factory.panel_generator import IndustrialPanelGenerator
from src.storage.artifacts import ArtifactStore
from src.validation.cv_verifier import VisualValidator
from src.validation.mutation_testing import apply_visual_mutation, run_visual_mutation_suite


def test_occlusion_and_missing_label_rejected(tmp_path):
    pgen = IndustrialPanelGenerator()
    val = VisualValidator()
    store = ArtifactStore(tmp_path / "batches")

    img, sc = pgen.generate(PanelConfig(seed=91, difficulty=DifficultyLevel.EASY), "occ_base")
    ip, _ = store.save_panel("occ_b", sc, img)

    occ_ip = tmp_path / "occ.png"
    occ_sc = apply_visual_mutation("occlusion", ip, sc, occ_ip)
    rep_occ = val.verify(occ_ip, occ_sc)
    assert not rep_occ.passed
    assert any("occluded_dial" in r or "angle_err" in r for r in rep_occ.rejection_reasons)

    lbl_ip = tmp_path / "missing_lbl.png"
    lbl_sc = apply_visual_mutation("missing_label", ip, sc, lbl_ip)
    rep_lbl = val.verify(lbl_ip, lbl_sc)
    assert not rep_lbl.passed
    assert any("missing_label" in r for r in rep_lbl.rejection_reasons)


def test_visual_mutation_suite_metrics(tmp_path):
    report = run_visual_mutation_suite(tmp_path)
    assert report.clean_total == 4
    assert report.clean_passed == 4
    assert report.false_rejection_rate == 0.0
    assert report.total_mutations == 10
    # 9/10 CV-detectable mutations caught; unit_label_substitution is honestly expected to be missed without OCR
    assert report.detected_mutations >= 9
    assert report.precision == 1.0
    assert report.recall >= 0.9
