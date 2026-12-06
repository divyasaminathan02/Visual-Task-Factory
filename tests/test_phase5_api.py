"""Phase 5 tests: FastAPI endpoints, background jobs, concurrency, pagination, and security."""

import time
from fastapi.testclient import TestClient
import pytest

from src.api.main import create_app
from src.core.config import AppConfig


@pytest.fixture
def client(tmp_path):
    cfg = AppConfig(
        data_dir=tmp_path / "data",
        batches_dir=tmp_path / "data" / "batches",
        db_path=tmp_path / "data" / "vtf_test.db",
    )
    app = create_app(cfg)
    with TestClient(app) as tc:
        yield tc, app


def test_health_system_and_openapi(client):
    tc, _ = client
    r1 = tc.get("/api/v1/health")
    assert r1.status_code == 200
    assert r1.json()["db_ok"] is True

    r2 = tc.get("/api/v1/system/status")
    assert r2.status_code == 200
    assert "mock" in r2.json()["supported_providers"]

    r3 = tc.get("/openapi.json")
    assert r3.status_code == 200
    assert r3.json()["info"]["title"] == "IndustrialVisionBench API"


def test_batch_generation_ground_truth_isolation_and_pagination(client):
    tc, _ = client
    resp = tc.post(
        "/api/v1/batches/generate",
        json={
            "batch_id": "api_batch_1",
            "name": "API Sync Batch",
            "seed": 101,
            "num_panels": 2,
            "include_minimal_pairs": True,
            "run_in_background": False,
        },
    )
    assert resp.status_code == 201
    batch = resp.json()
    assert batch["id"] == "api_batch_1"
    assert batch["total_valid"] > 0

    # Pagination on tasks
    t_page1 = tc.get("/api/v1/batches/api_batch_1/tasks?limit=3&offset=0").json()
    t_page2 = tc.get("/api/v1/batches/api_batch_1/tasks?limit=3&offset=3").json()
    assert len(t_page1["items"]) == 3
    assert t_page1["total"] == batch["total_valid"]
    assert t_page1["items"][0]["task_id"] != t_page2["items"][0]["task_id"]

    # Ground-truth isolation on public task & validation endpoints
    first_task = t_page1["items"][0]
    for forbidden_key in ("ground_truth", "tolerance", "evidence"):
        assert forbidden_key not in first_task

    single = tc.get(f"/api/v1/tasks/{first_task['task_id']}").json()
    assert "ground_truth" not in single

    val_summary = tc.get(f"/api/v1/tasks/{first_task['task_id']}/validation").json()
    assert val_summary["passed"] is True
    for leaked_key in ("expected_value", "cv_measured_value", "expected_state", "gauge_measurements"):
        assert leaked_key not in val_summary


def test_image_serving_and_path_traversal_rejected(client):
    tc, _ = client
    tc.post(
        "/api/v1/batches/generate",
        json={"batch_id": "img_batch", "name": "Img Batch", "seed": 7, "num_panels": 1, "include_minimal_pairs": False},
    )
    tasks = tc.get("/api/v1/batches/img_batch/tasks").json()["items"]
    img_url = tasks[0]["image_url"]

    ok = tc.get(img_url)
    assert ok.status_code == 200
    assert ok.headers["content-type"] == "image/png"

    # Path traversal & invalid filenames
    bad1 = tc.get("/api/v1/images/img_batch/..%2F..%2Fvtf_test.db")
    assert bad1.status_code in (400, 404)
    bad2 = tc.get("/api/v1/images/img_batch/secret.json")
    assert bad2.status_code == 400


def test_input_validation_and_secret_rejection(client):
    tc, _ = client
    # num_panels > 50 rejected
    bad_batch = tc.post(
        "/api/v1/batches/generate",
        json={"name": "Too Big", "num_panels": 100},
    )
    assert bad_batch.status_code == 422
    assert bad_batch.json()["error_code"] == "VALIDATION_ERROR"

    # Raw API key in api_key_env rejected
    bad_eval = tc.post(
        "/api/v1/evaluations/runs",
        json={
            "batch_id": "any",
            "provider_config": {
                "provider": "openai_compatible",
                "model_name": "gpt-4o-mini",
                "api_key_env": "sk-raw-secret-1234567890",
            },
        },
    )
    assert bad_eval.status_code == 422


def test_unvalidated_tasks_rejected_from_evaluation(client):
    tc, app = client
    db = app.state.db
    db.insert_batch("bad_only_batch", "Invalid Batch", "industrial_panel", 1, {}, 1, 0)
    db.insert_task_record(
        task_id="bad_t1",
        batch_id="bad_only_batch",
        seed=1,
        difficulty="easy",
        image_path="none.png",
        metadata_path="none.json",
        is_valid=False,
    )

    resp = tc.post(
        "/api/v1/evaluations/runs",
        json={
            "batch_id": "bad_only_batch",
            "provider_config": {"provider": "mock", "model_name": "mock-v1"},
        },
    )
    assert resp.status_code == 400
    assert "no Phase 3-validated tasks" in resp.json()["detail"]


def test_background_batch_background_eval_concurrency_and_comparison(client):
    tc, app = client
    # 1. Background batch generation
    b_resp = tc.post(
        "/api/v1/batches/generate",
        json={
            "batch_id": "bg_batch",
            "name": "BG Batch",
            "seed": 303,
            "num_panels": 2,
            "include_minimal_pairs": True,
            "run_in_background": True,
        },
    )
    assert b_resp.status_code == 202
    job_id = b_resp.json()["id"]

    for _ in range(40):
        j = tc.get(f"/api/v1/jobs/{job_id}").json()
        if j["status"] == "completed":
            break
        time.sleep(0.05)
    assert j["status"] == "completed"

    # 2. Concurrency lock test (409 Conflict when run_id is active)
    assert app.state.coordinator.try_acquire("run_locked")
    try:
        conflict = tc.post(
            "/api/v1/evaluations/runs",
            json={
                "run_id": "run_locked",
                "batch_id": "bg_batch",
                "provider_config": {"provider": "mock", "model_name": "mock-a"},
            },
        )
        assert conflict.status_code == 409
    finally:
        app.state.coordinator.release("run_locked")

    # 3. Background evaluation run
    e1 = tc.post(
        "/api/v1/evaluations/runs",
        json={
            "run_id": "run_bg_1",
            "batch_id": "bg_batch",
            "provider_config": {"provider": "mock", "model_name": "mock-a", "seed": 1},
            "run_in_background": True,
        },
    )
    assert e1.status_code == 202

    for _ in range(40):
        st = tc.get("/api/v1/evaluations/runs/run_bg_1").json()
        if st["status"] == "completed":
            break
        time.sleep(0.05)
    assert st["status"] == "completed"
    assert st["completed_tasks"] == st["total_valid_tasks"]

    # 4. Second model + paginated predictions + metrics + comparison
    e2 = tc.post(
        "/api/v1/evaluations/runs",
        json={
            "run_id": "run_sync_2",
            "batch_id": "bg_batch",
            "provider_config": {"provider": "mock", "model_name": "mock-b", "seed": 2},
            "run_in_background": False,
        },
    )
    assert e2.status_code == 201

    preds_page = tc.get("/api/v1/evaluations/runs/run_bg_1/predictions?limit=5&offset=0").json()
    assert len(preds_page["items"]) == 5

    metrics = tc.get("/api/v1/evaluations/runs/run_bg_1/metrics").json()
    assert metrics["run_id"] == "run_bg_1"
    assert metrics["is_mock"] is True

    comp = tc.get("/api/v1/batches/bg_batch/comparison").json()
    assert len(comp["reports"]) == 2

    # 5. Mutation metrics & batch export endpoints
    mut_rep = tc.get("/api/v1/validation/mutation-metrics")
    assert mut_rep.status_code == 200
    assert mut_rep.json()["precision"] == 1.0
    assert mut_rep.json()["recall"] >= 0.9

    exp_rep = tc.post("/api/v1/batches/bg_batch/export")
    assert exp_rep.status_code == 200
    assert exp_rep.json()["manifest"]["batch_id"] == "bg_batch"
