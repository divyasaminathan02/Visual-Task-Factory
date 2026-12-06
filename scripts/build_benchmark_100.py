"""Generate the reproducible 100-image validated IndustrialVisionBench dataset and export bundles."""

from collections import Counter
import json

from src.core.config import DEFAULT_CONFIG
from src.core.schemas import DifficultyLevel, PanelConfig, QuestionCategory, TrapType
from src.factory.panel_generator import IndustrialPanelGenerator
from src.factory.question_engine import QuestionGenerator
from src.storage.artifacts import ArtifactStore
from src.storage.database import DatabaseManager
from src.storage.exporter import export_batch_bundle
from src.validation.consistency import TaskConsistencyGate


def main() -> None:
    db = DatabaseManager(DEFAULT_CONFIG.db_path)
    store = ArtifactStore(DEFAULT_CONFIG.batches_dir)
    pgen = IndustrialPanelGenerator()
    qgen = QuestionGenerator()
    gate = TaskConsistencyGate()

    bid = "batch_vtf_100"
    db.insert_batch(
        bid,
        "IndustrialVisionBench 100-Image Standard Suite",
        pgen.domain_name,
        2000,
        {"num_images": 100, "seed_start": 2000, "minimal_pairs": 5},
        0,
        0,
    )

    diffs = (
        [DifficultyLevel.EASY] * 25
        + [DifficultyLevel.MEDIUM] * 25
        + [DifficultyLevel.HARD] * 20
        + [DifficultyLevel.ADVERSARIAL] * 20
    )
    trap_cycle = [
        [TrapType.CLOSELY_SPACED_TICKS],
        [TrapType.SIMILAR_GAUGES],
        [TrapType.DUAL_UNIT_SCALE],
        [TrapType.REVERSED_SCALE, TrapType.DISTRACTOR_NEEDLE, TrapType.PERSPECTIVE_GLARE],
    ]

    cat_counts: Counter[str] = Counter()
    diff_counts: Counter[str] = Counter()
    images_passed = 0
    total_q_req = 0
    total_q_val = 0

    for i, diff in enumerate(diffs):
        traps = trap_cycle[i % len(trap_cycle)] if diff in (DifficultyLevel.HARD, DifficultyLevel.ADVERSARIAL) else []
        cfg = PanelConfig(seed=2000 + i, difficulty=diff, traps=traps)
        img, scene = pgen.generate(cfg, f"{bid}_s{i + 1:03d}")
        scene.batch_id = bid
        ip, mp = store.save_panel(bid, scene, img)
        qs = qgen.generate_questions(scene)
        for q in qs:
            q.batch_id = bid
        store.save_questions(bid, scene.task_id, qs)

        rep, acc, _ = gate.validate_and_filter(ip, scene, qs, bid, db, store, mp)
        if rep.passed:
            images_passed += 1
        total_q_req += len(qs)
        total_q_val += len(acc)
        cat_counts.update(q.category.value for q in acc)
        diff_counts.update([diff.value] * len(acc))

    # 5 Minimal Pairs = 10 additional distinct images (total 100 images)
    for k in range(5):
        mp_cfg = PanelConfig(seed=3000 + k, difficulty=DifficultyLevel.MEDIUM)
        (b_im, b_sc), (p_im, p_sc) = pgen.generate_minimal_pair(
            mp_cfg, f"{bid}_mp{k + 1}_b", f"{bid}_mp{k + 1}_p"
        )
        b_sc.batch_id = bid
        p_sc.batch_id = bid
        bip, bmp = store.save_panel(bid, b_sc, b_im)
        pip, pmp = store.save_panel(bid, p_sc, p_im)
        q_cat = (
            QuestionCategory.NUMERIC_GAUGE_READING
            if k % 2 == 0
            else QuestionCategory.THRESHOLD_SAFETY_ZONE
        )
        qb, qp = qgen.generate_for_minimal_pair(b_sc, p_sc, question_category=q_cat)
        qb.batch_id = bid
        qp.batch_id = bid
        store.save_questions(bid, b_sc.task_id, [qb])
        store.save_questions(bid, p_sc.task_id, [qp])

        rb, acc_b, _ = gate.validate_and_filter(bip, b_sc, [qb], bid, db, store, bmp)
        rp, acc_p, _ = gate.validate_and_filter(pip, p_sc, [qp], bid, db, store, pmp)
        if rb.passed:
            images_passed += 1
        if rp.passed:
            images_passed += 1
        total_q_req += 2
        total_q_val += len(acc_b) + len(acc_p)
        cat_counts.update(q.category.value for q in acc_b + acc_p)
        diff_counts.update([b_sc.difficulty.value] * (len(acc_b) + len(acc_p)))

    db.update_batch_counts(bid, total_q_req, total_q_val)
    exp_100 = export_batch_bundle(bid, db, store, DEFAULT_CONFIG.data_dir / "exports")
    exp_g5 = export_batch_bundle("batch_gemini_5", db, store, DEFAULT_CONFIG.data_dir / "exports")

    print(
        json.dumps(
            {
                "batch_id": bid,
                "images_generated": 100,
                "images_cv_passed": images_passed,
                "questions_requested": total_q_req,
                "questions_validated": total_q_val,
                "by_difficulty": dict(diff_counts),
                "by_category": dict(cat_counts),
                "export_vtf_100": str(exp_100),
                "export_gemini_5": str(exp_g5),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
