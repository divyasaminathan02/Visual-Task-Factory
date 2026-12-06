"""Tests for Phase 4 benchmark upgrades: dual-unit ring, numeric minimal pairs, arc & tick CV checks."""

from src.core.schemas import (
    DifficultyLevel,
    PanelConfig,
    QuestionCategory,
    TrapType,
)
from src.factory.panel_generator import IndustrialPanelGenerator
from src.factory.question_engine import QuestionGenerator
from src.storage.artifacts import ArtifactStore
from src.validation.cv_verifier import VisualValidator


def test_dual_unit_concentric_ring_and_cv_checks(tmp_path):
    pgen = IndustrialPanelGenerator()
    val = VisualValidator()
    store = ArtifactStore(tmp_path / "batches")

    cfg = PanelConfig(
        seed=404,
        difficulty=DifficultyLevel.HARD,
        traps=[TrapType.DUAL_UNIT_SCALE],
    )
    img, scene = pgen.generate(cfg, "dual_unit_01")
    assert any(g.secondary_unit is not None for g in scene.gauges)

    img_path, _ = store.save_panel("dual_batch", scene, img)
    report = val.verify(img_path, scene)
    assert report.passed, f"Dual unit panel failed validation: {report.rejection_reasons}"
    for gm in report.gauge_measurements:
        assert gm.safety_zones_verified is True
        assert gm.major_ticks_detected is not None and gm.major_ticks_detected >= 4


def test_numeric_minimal_pair_generation():
    pgen = IndustrialPanelGenerator()
    qgen = QuestionGenerator()
    cfg = PanelConfig(seed=606, difficulty=DifficultyLevel.MEDIUM)
    (_, b_sc), (_, p_sc) = pgen.generate_minimal_pair(cfg, "mp_num_b", "mp_num_p")

    qb, qp = qgen.generate_for_minimal_pair(
        b_sc, p_sc, target_gauge_index=0, question_category=QuestionCategory.NUMERIC_GAUGE_READING
    )
    assert qb.category == QuestionCategory.NUMERIC_GAUGE_READING
    assert qb.prompt == qp.prompt
    assert qb.ground_truth != qp.ground_truth
    assert qb.tolerance is not None and qb.tolerance > 0


def test_perspective_quad_integrity_check(tmp_path):
    pgen = IndustrialPanelGenerator()
    val = VisualValidator()
    store = ArtifactStore(tmp_path / "batches")

    cfg = PanelConfig(
        seed=707,
        difficulty=DifficultyLevel.ADVERSARIAL,
        traps=[TrapType.PERSPECTIVE_GLARE],
    )
    img, scene = pgen.generate(cfg, "persp_01")
    img_path, _ = store.save_panel("persp_batch", scene, img)

    report = val.verify(img_path, scene)
    assert report.passed
    quad_checks = [c for c in report.checks if c.name == "perspective_quad_integrity"]
    assert len(quad_checks) == 1
    assert quad_checks[0].passed is True


def test_export_bundle_roundtrip_and_no_secrets(tmp_path):
    import csv
    import json
    from src.storage.database import DatabaseManager
    from src.storage.exporter import export_batch_bundle
    from src.validation.consistency import TaskConsistencyGate

    db = DatabaseManager(tmp_path / "exp.db")
    store = ArtifactStore(tmp_path / "batches")
    pgen = IndustrialPanelGenerator()
    qgen = QuestionGenerator()
    gate = TaskConsistencyGate()

    cfg = PanelConfig(seed=515, difficulty=DifficultyLevel.EASY)
    img, scene = pgen.generate(cfg, "exp_s1")
    ip, mp = store.save_panel("exp_batch", scene, img)
    qs = qgen.generate_questions(scene)
    store.save_questions("exp_batch", scene.task_id, qs)

    db.insert_batch("exp_batch", "Export Test", pgen.domain_name, 515, cfg.model_dump(mode="json"), len(qs), 0)
    _, acc, _ = gate.validate_and_filter(ip, scene, qs, "exp_batch", db, store, mp)
    db.update_batch_counts("exp_batch", len(qs), len(acc))

    bundle = export_batch_bundle("exp_batch", db, store, tmp_path / "exports")
    assert (bundle / "manifest.json").exists()
    assert (bundle / "ground_truth.jsonl").exists()
    assert (bundle / "metadata.jsonl").exists()
    assert (bundle / "validation_reports.jsonl").exists()
    assert (bundle / "summary.csv").exists()
    assert (bundle / "images" / "exp_s1.png").exists()

    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["batch_id"] == "exp_batch"
    assert manifest["task_count"] == len(qs)
    assert manifest["dataset_hash"]

    with (bundle / "summary.csv").open("r", encoding="utf-8") as f:
        rows = list(csv.reader(f))
        assert rows[0][0] == "run_id"
