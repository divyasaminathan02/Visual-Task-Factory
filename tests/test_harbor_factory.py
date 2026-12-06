"""Automated regression tests for Harbor v0.25.0 task factory, provenance, and API."""

import json
from pathlib import Path
from fastapi.testclient import TestClient

from src.api.main import app
from src.harbor_factory.generator import HarborTaskPackageGenerator, load_upstream_provenance
from src.harbor_factory.validator import validate_harbor_suite


def test_upstream_provenance_recorded() -> None:
    prov = load_upstream_provenance(Path("upstream/PROVENANCE.json"))
    assert prov["selected_repository"] == "pallets/click"
    assert prov["baseline_commit_sha"] == "08b803cf32ceb2ae6a772c62d5da42757a897d44"
    assert prov["license"] == "BSD-3-Clause"


def test_harbor_packages_exist_isolated_and_verified() -> None:
    harbor_dir = Path("harbor_tasks")
    assert (harbor_dir / "manifest.json").exists()
    manifest = json.loads((harbor_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["harbor_version"] == "0.25.0"
    assert manifest["total_packages"] == 8
    assert len(manifest["category_distribution"]) == 8

    report = validate_harbor_suite(harbor_dir)
    assert report.total_packages == 8
    assert report.passed_packages == 8
    assert report.oracle_pass_count == 8
    assert report.negative_reject_count == 8
    for r in report.results:
        assert r.structure_valid
        assert r.schema_valid
        assert r.gt_isolated
        assert r.oracle_passed
        assert r.negative_rejected


def test_harbor_reproducible_generation(tmp_path: Path) -> None:
    from src.core.schemas import DifficultyLevel, PanelConfig
    from src.factory.panel_generator import IndustrialPanelGenerator
    from src.factory.question_engine import QuestionGenerator
    from src.storage.artifacts import ArtifactStore
    from src.storage.database import DatabaseManager
    from src.validation.cv_verifier import VisualValidator

    db = DatabaseManager(tmp_path / "test.db")
    store = ArtifactStore(tmp_path / "batches")
    db.insert_batch("test_batch", "test_batch", "industrial", 101, {}, 2, 2)

    pgen = IndustrialPanelGenerator()
    qgen = QuestionGenerator()
    val = VisualValidator()

    for idx in range(2):
        sid = f"rep_s{idx}"
        img, scene = pgen.generate(PanelConfig(seed=500 + idx, difficulty=DifficultyLevel.EASY), sid)
        ip, mp = store.save_panel("test_batch", scene, img)
        rep = val.verify(ip, scene)
        assert rep.passed
        tasks = qgen.generate_questions(scene)
        store.save_questions("test_batch", sid, tasks)
        for t in tasks:
            db.insert_question_task(t, str(ip), str(mp), batch_id="test_batch", is_valid=True)

    gen = HarborTaskPackageGenerator(db=db, store=store)
    m1 = gen.generate_packages(tmp_path / "run1", batch_id="test_batch", per_category=1)
    m2 = gen.generate_packages(tmp_path / "run2", batch_id="test_batch", per_category=1)
    assert m1["total_packages"] == m2["total_packages"] >= 5
    ids1 = [t["harbor_task_id"] for t in m1["tasks"]]
    ids2 = [t["harbor_task_id"] for t in m2["tasks"]]
    assert ids1 == ids2
    hashes1 = [t["image_sha256"] for t in m1["tasks"]]
    hashes2 = [t["image_sha256"] for t in m2["tasks"]]
    assert hashes1 == hashes2


def test_harbor_status_api_endpoint() -> None:
    client = TestClient(app)
    resp = client.get("/api/v1/harbor/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["harbor_version"] == "0.25.0"
    assert body["upstream_repository"] == "pallets/click"
    assert body["total_packages"] == 8
    assert body["passed_packages"] == 8
