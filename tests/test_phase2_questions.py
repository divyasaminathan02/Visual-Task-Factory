"""Phase 2 tests: question templates, independent GT math, ambiguity guards, minimal pairs, and storage."""

import pytest

from src.core.schemas import (
    DifficultyLevel,
    PanelConfig,
    QuestionCategory,
    TrapType,
)
from src.factory.panel_generator import IndustrialPanelGenerator
from src.factory.primitives import value_to_angle_deg
from src.factory.question_engine import (
    QuestionGenerator,
    angle_to_value,
    compute_gauge_tolerance,
    is_clear_of_zone_boundary,
)
from src.storage.artifacts import ArtifactStore
from src.storage.database import DatabaseManager


def test_all_eight_question_categories_generated():
    panel_gen = IndustrialPanelGenerator()
    q_gen = QuestionGenerator()

    # Adversarial scene with reversed scale + distractor needle + 4 gauges
    cfg = PanelConfig(
        seed=2026,
        difficulty=DifficultyLevel.ADVERSARIAL,
        traps=[TrapType.REVERSED_SCALE, TrapType.DISTRACTOR_NEEDLE],
    )
    _, scene = panel_gen.generate(cfg, task_id="p2_adv_001")
    questions = q_gen.generate_questions(scene)

    cats = {q.category for q in questions}
    assert cats == set(QuestionCategory)

    for q in questions:
        assert q.prompt.strip() != ""
        assert q.ground_truth.strip() != ""
        assert len(q.evidence.source_element_ids) >= 1
        assert q.evidence.calculation_method != ""


def test_independent_angle_to_value_normal_and_reversed():
    for is_rev in (False, True):
        for val in (0.0, 25.5, 75.0, 149.25):
            ang = value_to_angle_deg(val, 0.0, 200.0, is_reversed=is_rev)
            derived = angle_to_value(ang, 0.0, 200.0, is_reversed=is_rev)
            assert derived == pytest.approx(val, abs=1e-4)


def test_corrupted_metadata_raises_gt_mismatch():
    panel_gen = IndustrialPanelGenerator()
    q_gen = QuestionGenerator()
    _, scene = panel_gen.generate(PanelConfig(seed=10, difficulty=DifficultyLevel.EASY), "corrupt_01")

    # Corrupt all gauge needle angles so they disagree with true_value
    scene.displays = []
    for g in scene.gauges:
        g.needle_angle_deg += 35.0
    with pytest.raises(ValueError, match="Ground-truth mismatch"):
        q_gen.generate_questions(scene, categories=[QuestionCategory.NUMERIC_GAUGE_READING])


def test_zone_boundary_ambiguity_guard():
    panel_gen = IndustrialPanelGenerator()
    q_gen = QuestionGenerator()
    _, scene = panel_gen.generate(PanelConfig(seed=11, difficulty=DifficultyLevel.EASY), "boundary_01")

    # Force all gauges onto exact safe/caution boundary (0.60 * span)
    for g in scene.gauges:
        span = g.max_val - g.min_val
        boundary_val = g.min_val + 0.60 * span
        g.true_value = boundary_val
        g.needle_angle_deg = value_to_angle_deg(
            boundary_val, g.min_val, g.max_val, g.start_angle_deg, g.sweep_angle_deg, g.is_reversed
        )
        assert not is_clear_of_zone_boundary(g)

    questions = q_gen.generate_questions(scene, categories=[QuestionCategory.THRESHOLD_SAFETY_ZONE])
    assert questions == []


def test_comparison_tie_breaking_guard():
    panel_gen = IndustrialPanelGenerator()
    q_gen = QuestionGenerator()
    cfg = PanelConfig(seed=33, difficulty=DifficultyLevel.HARD, traps=[TrapType.SIMILAR_GAUGES])
    _, scene = panel_gen.generate(cfg, "tie_01")

    # Make all gauges identical value -> same-unit max comparison must be skipped
    base_val = scene.gauges[0].true_value
    base_ang = scene.gauges[0].needle_angle_deg
    base_zone = scene.gauges[0].active_zone
    for g in scene.gauges:
        g.true_value = base_val
        g.needle_angle_deg = base_ang
        g.active_zone = base_zone

    questions = q_gen.generate_questions(scene, categories=[QuestionCategory.MULTIPLE_GAUGE_COMPARISON])
    assert len(questions) == 1
    # Should fall back to danger_zone_count rather than ambiguous highest-gauge
    assert questions[0].evidence.calculation_method == "danger_zone_count"


def test_duplicate_labels_rejected():
    panel_gen = IndustrialPanelGenerator()
    q_gen = QuestionGenerator()
    _, scene = panel_gen.generate(PanelConfig(seed=44, difficulty=DifficultyLevel.EASY), "dup_01")
    scene.gauges[1].label = scene.gauges[0].label

    questions = q_gen.generate_questions(scene, categories=[QuestionCategory.NUMERIC_GAUGE_READING])
    # Only digital display could still be generated if chosen, or empty; analog gauge must not be used
    for q in questions:
        assert q.evidence.calculation_method != "angle_to_value_linear"


def test_minimal_pair_question_alignment():
    panel_gen = IndustrialPanelGenerator()
    q_gen = QuestionGenerator()
    cfg = PanelConfig(seed=555, difficulty=DifficultyLevel.MEDIUM)
    (_, base_scene), (_, pert_scene) = panel_gen.generate_minimal_pair(
        cfg, base_task_id="mp_b", perturbed_task_id="mp_p", target_gauge_index=0
    )

    q_base, q_pert = q_gen.generate_for_minimal_pair(base_scene, pert_scene, target_gauge_index=0)
    assert q_base.prompt == q_pert.prompt
    assert q_base.ground_truth != q_pert.ground_truth
    assert q_base.minimal_pair_group_id == q_pert.minimal_pair_group_id
    assert q_base.minimal_pair_variant == "base"
    assert q_pert.minimal_pair_variant == "perturbed"


def test_question_determinism_and_storage_roundtrip(tmp_path):
    panel_gen = IndustrialPanelGenerator()
    q_gen = QuestionGenerator()
    db = DatabaseManager(tmp_path / "p2.db")
    store = ArtifactStore(tmp_path / "batches")

    cfg = PanelConfig(seed=888, difficulty=DifficultyLevel.ADVERSARIAL)
    img, scene = panel_gen.generate(cfg, task_id="p2_store_01")
    q1 = q_gen.generate_questions(scene)
    q2 = q_gen.generate_questions(scene)
    assert [q.model_dump() for q in q1] == [q.model_dump() for q in q2]

    img_path, meta_path = store.save_panel("batch_p2", scene, img)
    q_path = store.save_questions("batch_p2", scene.task_id, q1)
    loaded_q = store.load_questions(q_path)
    assert [q.model_dump(mode="json") for q in loaded_q] == [q.model_dump(mode="json") for q in q1]

    db.insert_batch("batch_p2", "Phase 2 Test", panel_gen.domain_name, cfg.seed, cfg.model_dump(mode="json"), len(q1), len(q1))
    for q in q1:
        db.insert_question_task(q, str(img_path), str(meta_path), batch_id="batch_p2")

    rows = db.list_tasks_by_batch("batch_p2")
    assert len(rows) == len(q1)
    assert {r["question_type"] for r in rows} == {q.category.value for q in q1}
    assert compute_gauge_tolerance(scene.gauges[0]) > 0
