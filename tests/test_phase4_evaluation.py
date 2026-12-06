"""Phase 4 tests: VLM adapters, leakage isolation, unambiguous parsing, scoring, metrics, and resumable DB persistence."""

import inspect
import os
from pathlib import Path
import sqlite3
import pytest

from src.core.schemas import (
    AnswerType,
    DifficultyLevel,
    ModelProviderConfig,
    ModelResponse,
    PanelConfig,
    ParseStatus,
    ProviderType,
    QuestionCategory,
    TokenUsage,
    TrapType,
)
from src.evaluation.adapters import (
    BaseVLMClient,
    MockVLMClient,
    OpenAICompatibleVLMClient,
    PermanentProviderError,
    RetryableProviderError,
    create_vlm_client,
)
from src.evaluation.metrics import UNKNOWN_LABEL, build_comparison_report, compute_eval_metrics
from src.evaluation.parser import parse_model_response
from src.evaluation.runner import EvaluationRunner
from src.evaluation.scoring import score_prediction
from src.factory.panel_generator import IndustrialPanelGenerator
from src.factory.question_engine import QuestionGenerator
from src.storage.artifacts import ArtifactStore
from src.storage.database import DatabaseManager


def _make_sample_tasks(tmp_path):
    pgen = IndustrialPanelGenerator()
    qgen = QuestionGenerator()
    store = ArtifactStore(tmp_path / "batches")

    cfg = PanelConfig(
        seed=2026,
        difficulty=DifficultyLevel.ADVERSARIAL,
        traps=[TrapType.REVERSED_SCALE, TrapType.DISTRACTOR_NEEDLE],
    )
    img, scene = pgen.generate(cfg, "p4_scene_01")
    img_path, meta_path = store.save_panel("p4_batch", scene, img)
    tasks = qgen.generate_questions(scene)

    (b_im, b_sc), (p_im, p_sc) = pgen.generate_minimal_pair(
        PanelConfig(seed=555, difficulty=DifficultyLevel.MEDIUM), "p4_mp_b", "p4_mp_p"
    )
    b_ip, _ = store.save_panel("p4_batch", b_sc, b_im)
    p_ip, _ = store.save_panel("p4_batch", p_sc, p_im)
    qb, qp = qgen.generate_for_minimal_pair(b_sc, p_sc)

    all_tasks = tasks + [qb, qp]
    image_paths = {
        scene.task_id: img_path,
        b_sc.task_id: b_ip,
        p_sc.task_id: p_ip,
    }
    return store, all_tasks, image_paths, meta_path


def test_ground_truth_isolation_and_signature(tmp_path):
    sig = inspect.signature(BaseVLMClient.predict)
    assert list(sig.parameters.keys()) == ["self", "image_path", "prompt"]

    _, tasks, image_paths, _ = _make_sample_tasks(tmp_path)
    seen_calls: list[tuple[Path, str]] = []

    class SpyVLM(BaseVLMClient):
        def predict(self, image_path: Path, prompt: str) -> ModelResponse:
            seen_calls.append((image_path, prompt))
            return ModelResponse(
                raw_text="safe",
                model_name="spy",
                provider=ProviderType.MOCK,
                latency_ms=1.0,
            )

    cfg = ModelProviderConfig(provider=ProviderType.MOCK, model_name="spy")
    runner = EvaluationRunner()
    runner.run("run_spy", "p4_batch", tasks, image_paths, cfg, client=SpyVLM(cfg))

    assert len(seen_calls) == len(tasks)
    for (img_p, pr), t in zip(seen_calls, tasks):
        assert img_p == image_paths[t.scene_task_id]
        assert pr == t.prompt
        assert t.evidence.calculation_method not in pr


def test_unambiguous_numeric_and_categorical_parsing(tmp_path):
    _, tasks, _, _ = _make_sample_tasks(tmp_path)
    num_q = next(t for t in tasks if t.answer_type == AnswerType.FLOAT)
    zone_q = next(t for t in tasks if t.category == QuestionCategory.THRESHOLD_SAFETY_ZONE)

    # Unambiguous numeric with unit
    res_ok = parse_model_response(num_q, "42.5 PSI")
    assert res_ok.status == ParseStatus.OK
    assert res_ok.parsed_value == "42.5"

    # Ambiguous multiple numbers -> MUST NOT pick one silently
    res_amb = parse_model_response(num_q, "It is between 40 and 50.")
    assert res_amb.status == ParseStatus.AMBIGUOUS
    assert res_amb.parsed_value is None

    # Unparseable text
    res_bad = parse_model_response(num_q, "Cannot determine from image.")
    assert res_bad.status == ParseStatus.UNPARSEABLE

    # Ambiguous zone
    z_amb = parse_model_response(zone_q, "Either safe or caution.")
    assert z_amb.status == ParseStatus.AMBIGUOUS


def test_scoring_all_eight_categories(tmp_path):
    _, tasks, _, _ = _make_sample_tasks(tmp_path)
    for t in tasks:
        # Exact ground truth must score True
        parsed, ok, _ = score_prediction(t, t.ground_truth)
        assert parsed.status == ParseStatus.OK
        assert ok is True, f"Failed scoring own GT for {t.category}: {t.ground_truth}"

        # Garbage response must score False
        _, bad_ok, _ = score_prediction(t, "??invalid??")
        assert bad_ok is False


def test_retry_on_transient_and_no_retry_on_permanent(tmp_path):
    _, tasks, image_paths, _ = _make_sample_tasks(tmp_path)
    single_task = [tasks[0]]

    class FlakyClient(BaseVLMClient):
        def __init__(self, cfg):
            super().__init__(cfg)
            self.calls = 0

        def predict(self, image_path: Path, prompt: str) -> ModelResponse:
            self.calls += 1
            if self.calls < 3:
                raise RetryableProviderError("429 Rate Limit")
            return ModelResponse(
                raw_text=single_task[0].ground_truth,
                model_name="flaky",
                provider=ProviderType.MOCK,
                latency_ms=2.0,
            )

    cfg = ModelProviderConfig(provider=ProviderType.MOCK, model_name="flaky", max_retries=2)
    flaky = FlakyClient(cfg)
    runner = EvaluationRunner(sleep_fn=lambda _: None)
    preds, _ = runner.run("run_flaky", "p4_batch", single_task, image_paths, cfg, client=flaky)
    assert flaky.calls == 3
    assert preds[0].is_correct is True

    class AuthFailClient(BaseVLMClient):
        def __init__(self, cfg):
            super().__init__(cfg)
            self.calls = 0

        def predict(self, image_path: Path, prompt: str) -> ModelResponse:
            self.calls += 1
            raise PermanentProviderError("401 Unauthorized")

    auth_client = AuthFailClient(cfg)
    preds2, report2 = runner.run("run_auth", "p4_batch", single_task, image_paths, cfg, client=auth_client)
    assert auth_client.calls == 1  # Never retried permanent auth failure
    assert preds2[0].error_type == "PermanentProviderError"
    assert report2.error_count == 1
    assert report2.scored_accuracy is None


def test_api_key_never_persisted_or_leaked(tmp_path, monkeypatch):
    secret = "sk-super-secret-test-key-999"
    monkeypatch.setenv("TEST_VLM_SECRET_KEY", secret)
    cfg = ModelProviderConfig(
        provider=ProviderType.OPENAI_COMPATIBLE,
        model_name="test-model",
        api_key_env="TEST_VLM_SECRET_KEY",
    )
    assert secret not in cfg.model_dump_json()

    # Even if missing env var raises PermanentProviderError, no secret leaks
    monkeypatch.delenv("TEST_VLM_SECRET_KEY")
    client = OpenAICompatibleVLMClient(cfg)
    with pytest.raises(PermanentProviderError) as exc_info:
        client.predict(tmp_path / "none.png", "hi")
    assert secret not in str(exc_info.value)


def test_minimal_pair_distinction_and_confusion_matrix_unknown(tmp_path):
    _, tasks, image_paths, _ = _make_sample_tasks(tmp_path)
    mp_tasks = [t for t in tasks if t.minimal_pair_group_id is not None]

    # Constant "safe" model gets base right, perturbed wrong -> 0 distinguished pairs
    cfg_const = ModelProviderConfig(
        provider=ProviderType.MOCK,
        model_name="mock-const-safe",
        mock_mode="constant",
        mock_constant_response="safe",
    )
    runner = EvaluationRunner()
    _, rep_const = runner.run("run_const", "p4_batch", mp_tasks, image_paths, cfg_const)
    assert rep_const.minimal_pair_metrics is not None
    assert rep_const.minimal_pair_metrics.distinguished_count == 0

    # Ambiguous model -> confusion matrix must count "__UNKNOWN__"
    cfg_amb = ModelProviderConfig(
        provider=ProviderType.MOCK, model_name="mock-amb", mock_mode="ambiguous"
    )
    _, rep_amb = runner.run("run_amb", "p4_batch", mp_tasks, image_paths, cfg_amb)
    cm = rep_amb.confusion_matrices["safety_zone"]
    assert UNKNOWN_LABEL in cm.labels
    total_unknown = sum(row[UNKNOWN_LABEL] for row in cm.matrix.values())
    assert total_unknown == len(mp_tasks)


def test_resumable_deduplication_and_sqlite_persistence(tmp_path):
    store, tasks, image_paths, meta_path = _make_sample_tasks(tmp_path)
    db = DatabaseManager(tmp_path / "p4.db")
    db.insert_batch("p4_batch", "Phase 4 Batch", "industrial_panel", 2026, {}, len(tasks), len(tasks))
    for t in tasks:
        db.insert_question_task(t, str(image_paths[t.scene_task_id]), str(meta_path), "p4_batch", is_valid=True)

    cfg = ModelProviderConfig(provider=ProviderType.MOCK, model_name="mock-sim", seed=42)
    runner = EvaluationRunner(db=db, store=store)

    # Simulate interrupted run: evaluate only first 3 tasks
    preds_part, _ = runner.run("run_resume", "p4_batch", tasks[:3], image_paths, cfg)
    assert len(preds_part) == 3

    # Resume with full task list -> must skip first 3 and evaluate remaining without duplicates
    call_counter = {"n": 0}
    orig_client = create_vlm_client(cfg)

    class CountingClient(BaseVLMClient):
        def predict(self, image_path: Path, prompt: str) -> ModelResponse:
            call_counter["n"] += 1
            return orig_client.predict(image_path, prompt)

    preds_full, report = runner.run(
        "run_resume", "p4_batch", tasks, image_paths, cfg, client=CountingClient(cfg)
    )
    assert call_counter["n"] == len(tasks) - 3
    assert len(preds_full) == len(tasks)
    assert len(db.list_eval_predictions("run_resume")) == len(tasks)

    # Verify JSON report persistence & comparison report
    report_path = tmp_path / "batches" / "p4_batch" / "evaluations" / "run_resume_metrics.json"
    loaded_report = store.load_evaluation_report(report_path)
    assert loaded_report.dataset_hash == report.dataset_hash
    assert loaded_report.is_mock is True

    comp = build_comparison_report("p4_batch", [loaded_report])
    assert len(comp.reports) == 1


def test_gemini_vision_adapter_mocked_http(tmp_path, monkeypatch):
    import httpx
    from src.evaluation.adapters import InvalidProviderResponseError

    _, tasks, image_paths, _ = _make_sample_tasks(tmp_path)
    img_path = image_paths[tasks[0].scene_task_id]

    secret = "AIzaTestFakeGeminiKey12345"
    monkeypatch.setenv("GEMINI_API_KEY", secret)

    captured = {}

    class FakeResp:
        def __init__(self, status_code, data=None, text=""):
            self.status_code = status_code
            self._data = data
            self.text = text

        def json(self):
            if self._data is None:
                raise ValueError("bad json")
            return self._data

    class FakeHttpxClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            captured["url"] = url
            captured["headers"] = headers
            captured["json"] = json
            return FakeResp(
                200,
                {
                    "choices": [{"message": {"content": "safe"}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 120, "completion_tokens": 4, "total_tokens": 124},
                },
            )

    monkeypatch.setattr(httpx, "Client", FakeHttpxClient)

    cfg = ModelProviderConfig(
        provider=ProviderType.GEMINI,
        model_name="gemini-3.5-flash-lite",
        temperature=0.0,
        seed=42,
    )
    client = create_vlm_client(cfg)
    resp = client.predict(img_path, "Which safety zone is the gauge in?")

    assert resp.provider == ProviderType.GEMINI
    assert resp.raw_text == "safe"
    assert resp.token_usage.total_tokens == 124
    assert captured["url"] == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    assert captured["headers"]["Authorization"] == f"Bearer {secret}"
    assert "seed" not in captured["json"]
    content = captured["json"]["messages"][0]["content"]
    assert content[0] == {"type": "text", "text": "Which safety zone is the gauge in?"}
    assert content[1]["type"] == "image_url"
    assert content[1]["image_url"]["url"].startswith("data:image/png;base64,")

    # Test rate limit (429) -> RetryableProviderError
    class RateLimitClient(FakeHttpxClient):
        def post(self, url, headers=None, json=None):
            return FakeResp(429, text="rate limited")

    monkeypatch.setattr(httpx, "Client", RateLimitClient)
    with pytest.raises(RetryableProviderError):
        client.predict(img_path, "test")

    # Test auth failure (401) -> PermanentProviderError without secret leak
    class AuthErrorClient(FakeHttpxClient):
        def post(self, url, headers=None, json=None):
            return FakeResp(401, text=f"bad key {secret}")

    monkeypatch.setattr(httpx, "Client", AuthErrorClient)
    with pytest.raises(PermanentProviderError) as exc_info:
        client.predict(img_path, "test")
    assert secret not in str(exc_info.value)

    # Test timeout -> RetryableProviderError without secret leak
    class TimeoutClient(FakeHttpxClient):
        def post(self, url, headers=None, json=None):
            raise httpx.ReadTimeout(f"timeout for {secret}")

    monkeypatch.setattr(httpx, "Client", TimeoutClient)
    with pytest.raises(RetryableProviderError) as t_exc:
        client.predict(img_path, "test")
    assert secret not in str(t_exc.value)

    # Test malformed response -> InvalidProviderResponseError
    class BadJsonClient(FakeHttpxClient):
        def post(self, url, headers=None, json=None):
            return FakeResp(200, data=None)

    monkeypatch.setattr(httpx, "Client", BadJsonClient)
    with pytest.raises(InvalidProviderResponseError):
        client.predict(img_path, "test")

    # Test missing GEMINI_API_KEY -> PermanentProviderError
    monkeypatch.delenv("GEMINI_API_KEY")
    with pytest.raises(PermanentProviderError, match="GEMINI_API_KEY"):
        client.predict(img_path, "test")
