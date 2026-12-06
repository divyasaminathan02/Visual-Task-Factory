"""Phase 1 tests: determinism, geometry, traps, minimal pairs, and storage."""

import numpy as np
import pytest

from src.core.schemas import (
    BoundingBox,
    DifficultyLevel,
    PanelConfig,
    TrapType,
)
from src.factory.panel_generator import IndustrialPanelGenerator
from src.factory.primitives import value_to_angle_deg
from src.storage.artifacts import ArtifactStore
from src.storage.database import DatabaseManager


def _boxes_overlap(a: BoundingBox, b: BoundingBox) -> bool:
    return not (a.x2 <= b.x1 or b.x2 <= a.x1 or a.y2 <= b.y1 or b.y2 <= a.y1)


def test_bit_for_bit_determinism(tmp_path):
    gen = IndustrialPanelGenerator()
    cfg = PanelConfig(seed=12345, difficulty=DifficultyLevel.HARD)

    img1, scene1 = gen.generate(cfg, task_id="det_001")
    img2, scene2 = gen.generate(cfg, task_id="det_001")

    assert scene1.model_dump() == scene2.model_dump()
    assert np.array_equal(np.array(img1), np.array(img2))

    store = ArtifactStore(tmp_path / "batches")
    p1_img, p1_meta = store.save_panel("batch_a", scene1, img1)
    p2_img, p2_meta = store.save_panel("batch_b", scene2, img2)

    assert store.sha256_file(p1_img) == store.sha256_file(p2_img)
    assert store.sha256_file(p1_meta) == store.sha256_file(p2_meta)


def test_different_seeds_produce_different_panels():
    gen = IndustrialPanelGenerator()
    img1, scene1 = gen.generate(PanelConfig(seed=100), task_id="t1")
    img2, scene2 = gen.generate(PanelConfig(seed=200), task_id="t2")

    assert scene1.gauges[0].true_value != scene2.gauges[0].true_value
    assert not np.array_equal(np.array(img1), np.array(img2))


@pytest.mark.parametrize(
    "difficulty,expected_gauges",
    [
        (DifficultyLevel.EASY, 2),
        (DifficultyLevel.MEDIUM, 3),
        (DifficultyLevel.HARD, 4),
        (DifficultyLevel.ADVERSARIAL, 4),
    ],
)
def test_difficulty_levels_bounds_and_no_overlap(difficulty, expected_gauges):
    gen = IndustrialPanelGenerator()
    cfg = PanelConfig(seed=77, difficulty=difficulty)
    img, scene = gen.generate(cfg, task_id=f"task_{difficulty.value}")

    assert img.size == (cfg.width, cfg.height)
    assert len(scene.gauges) == expected_gauges

    all_boxes: list[BoundingBox] = (
        [g.bbox for g in scene.gauges]
        + [d.bbox for d in scene.displays]
        + [l.bbox for l in scene.leds]
        + [w.bbox for w in scene.warnings]
    )

    for box in all_boxes:
        assert 0 <= box.x1 < box.x2 <= cfg.width
        assert 0 <= box.y1 < box.y2 <= cfg.height

    for i in range(len(all_boxes)):
        for j in range(i + 1, len(all_boxes)):
            assert not _boxes_overlap(all_boxes[i], all_boxes[j]), (
                f"Overlap between box {i} ({all_boxes[i]}) and box {j} ({all_boxes[j]})"
            )


def test_reversed_scale_angle_math():
    # Normal scale: min_val -> 135 deg, max_val -> 405 deg
    assert value_to_angle_deg(0.0, 0.0, 100.0, is_reversed=False) == pytest.approx(135.0)
    assert value_to_angle_deg(100.0, 0.0, 100.0, is_reversed=False) == pytest.approx(405.0)

    # Reversed scale: min_val -> 405 deg, max_val -> 135 deg
    assert value_to_angle_deg(0.0, 0.0, 100.0, is_reversed=True) == pytest.approx(405.0)
    assert value_to_angle_deg(100.0, 0.0, 100.0, is_reversed=True) == pytest.approx(135.0)


def test_traps_metadata_and_distortions():
    gen = IndustrialPanelGenerator()
    cfg = PanelConfig(
        seed=999,
        difficulty=DifficultyLevel.ADVERSARIAL,
        traps=[
            TrapType.REVERSED_SCALE,
            TrapType.DISTRACTOR_NEEDLE,
            TrapType.CLOSELY_SPACED_TICKS,
            TrapType.DUAL_UNIT_SCALE,
            TrapType.PERSPECTIVE_GLARE,
        ],
    )
    img, scene = gen.generate(cfg, task_id="trap_test")

    assert scene.gauges[0].is_reversed is True
    assert scene.gauges[0].distractor_value is not None
    assert scene.gauges[0].distractor_angle_deg is not None
    assert scene.gauges[0].minor_tick_divisions == 10
    assert scene.distortion.perspective_matrix is not None
    assert scene.distortion.glare_center is not None
    assert img.size == (1024, 768)


def test_minimal_pair_generation():
    gen = IndustrialPanelGenerator()
    cfg = PanelConfig(seed=555, difficulty=DifficultyLevel.MEDIUM)
    (base_img, base_scene), (pert_img, pert_scene) = gen.generate_minimal_pair(
        cfg, base_task_id="mp_base", perturbed_task_id="mp_pert", target_gauge_index=0
    )

    assert base_scene.minimal_pair_group_id == pert_scene.minimal_pair_group_id
    assert base_scene.minimal_pair_variant == "base"
    assert pert_scene.minimal_pair_variant == "perturbed"

    # Target gauge must shift zone and value
    assert base_scene.gauges[0].active_zone != pert_scene.gauges[0].active_zone
    assert base_scene.gauges[0].true_value != pert_scene.gauges[0].true_value

    # All other gauges & elements remain identical
    assert base_scene.gauges[1:] == pert_scene.gauges[1:]
    assert base_scene.displays == pert_scene.displays
    assert base_scene.leds == pert_scene.leds
    assert base_scene.warnings == pert_scene.warnings

    # Rendered images must differ
    assert not np.array_equal(np.array(base_img), np.array(pert_img))


def test_sqlite_and_artifact_roundtrip(tmp_path):
    db = DatabaseManager(tmp_path / "test_vtf.db")
    store = ArtifactStore(tmp_path / "batches")
    gen = IndustrialPanelGenerator()

    cfg = PanelConfig(seed=321, difficulty=DifficultyLevel.EASY)
    img, scene = gen.generate(cfg, task_id="db_task_001")
    img_path, meta_path = store.save_panel("batch_001", scene, img)

    db.insert_batch(
        batch_id="batch_001",
        name="Phase 1 Smoke Batch",
        domain=gen.domain_name,
        seed=cfg.seed,
        config=cfg.model_dump(mode="json"),
        total_requested=1,
        total_valid=1,
    )
    db.insert_task_record(
        task_id=scene.task_id,
        batch_id="batch_001",
        seed=scene.seed,
        difficulty=scene.difficulty.value,
        image_path=str(img_path),
        metadata_path=str(meta_path),
    )

    row = db.get_task("db_task_001")
    assert row is not None
    assert row["difficulty"] == "easy"
    loaded_scene = store.load_scene(meta_path)
    assert loaded_scene.model_dump() == scene.model_dump()
