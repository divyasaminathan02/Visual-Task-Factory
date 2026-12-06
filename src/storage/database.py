"""SQLite database initialization and repository helpers."""

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS batches (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    domain TEXT NOT NULL,
    seed INTEGER NOT NULL,
    config_json TEXT NOT NULL,
    total_requested INTEGER NOT NULL DEFAULT 0,
    total_valid INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL,
    seed INTEGER NOT NULL,
    difficulty TEXT NOT NULL,
    question_type TEXT NOT NULL DEFAULT 'unassigned',
    trap_type TEXT NOT NULL DEFAULT 'none',
    minimal_pair_group_id TEXT,
    prompt TEXT NOT NULL DEFAULT '',
    ground_truth TEXT NOT NULL DEFAULT '',
    answer_type TEXT NOT NULL DEFAULT 'unassigned',
    tolerance REAL,
    image_path TEXT NOT NULL,
    metadata_path TEXT NOT NULL,
    is_valid INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    FOREIGN KEY (batch_id) REFERENCES batches(id)
);

CREATE TABLE IF NOT EXISTS validation_reports (
    task_id TEXT PRIMARY KEY,
    passed INTEGER NOT NULL,
    collision_score REAL,
    contrast_score REAL,
    cv_measured_value REAL,
    cv_error_delta REAL,
    checks_json TEXT NOT NULL,
    validated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS eval_runs (
    id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL,
    model_name TEXT NOT NULL,
    adapter_type TEXT NOT NULL,
    prompt_template_version TEXT NOT NULL,
    config_json TEXT NOT NULL DEFAULT '{}',
    dataset_hash TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    FOREIGN KEY (batch_id) REFERENCES batches(id)
);

CREATE TABLE IF NOT EXISTS eval_predictions (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    model_name TEXT NOT NULL DEFAULT '',
    provider TEXT NOT NULL DEFAULT '',
    raw_response TEXT,
    parsed_answer TEXT,
    parse_status TEXT,
    is_correct INTEGER,
    numeric_error REAL,
    latency_ms REAL,
    token_usage_json TEXT,
    error_type TEXT,
    error_message TEXT,
    UNIQUE(run_id, task_id),
    FOREIGN KEY (run_id) REFERENCES eval_runs(id),
    FOREIGN KEY (task_id) REFERENCES tasks(id)
);

CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    job_type TEXT NOT NULL,
    status TEXT NOT NULL,
    progress_current INTEGER NOT NULL DEFAULT 0,
    progress_total INTEGER NOT NULL DEFAULT 0,
    result_id TEXT,
    error_message TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    completed_at TEXT
);
"""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class DatabaseManager:
    """Manages SQLite connections and schema initialization."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.initialize()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA busy_timeout = 5000;")
            try:
                yield conn
                conn.commit()
            finally:
                conn.close()

    def initialize(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def insert_batch(
        self,
        batch_id: str,
        name: str,
        domain: str,
        seed: int,
        config: dict,
        total_requested: int,
        total_valid: int = 0,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO batches
                (id, name, domain, seed, config_json, total_requested, total_valid, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    batch_id,
                    name,
                    domain,
                    seed,
                    json.dumps(config, sort_keys=True),
                    total_requested,
                    total_valid,
                    utc_now_iso(),
                ),
            )

    def insert_task_record(
        self,
        task_id: str,
        batch_id: str,
        seed: int,
        difficulty: str,
        image_path: str,
        metadata_path: str,
        trap_type: str = "none",
        minimal_pair_group_id: Optional[str] = None,
        question_type: str = "unassigned",
        prompt: str = "",
        ground_truth: str = "",
        answer_type: str = "unassigned",
        tolerance: Optional[float] = None,
        is_valid: bool = True,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO tasks
                (id, batch_id, seed, difficulty, question_type, trap_type,
                 minimal_pair_group_id, prompt, ground_truth, answer_type,
                 tolerance, image_path, metadata_path, is_valid, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task_id,
                    batch_id,
                    seed,
                    difficulty,
                    question_type,
                    trap_type,
                    minimal_pair_group_id,
                    prompt,
                    ground_truth,
                    answer_type,
                    tolerance,
                    image_path,
                    metadata_path,
                    1 if is_valid else 0,
                    utc_now_iso(),
                ),
            )

    def get_task(self, task_id: str) -> Optional[dict]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            return dict(row) if row else None

    def list_tasks_by_batch(self, batch_id: str) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE batch_id = ? ORDER BY id ASC", (batch_id,)
            ).fetchall()
            return [dict(r) for r in rows]

    def insert_question_task(
        self,
        question: "QuestionTask",  # type: ignore[name-defined]
        image_path: str,
        metadata_path: str,
        batch_id: str,
        is_valid: bool = True,
    ) -> None:
        """Persist a QuestionTask into the `tasks` table."""
        self.insert_task_record(
            task_id=question.task_id,
            batch_id=batch_id,
            seed=question.seed,
            difficulty=question.difficulty.value,
            image_path=image_path,
            metadata_path=metadata_path,
            trap_type=question.trap_type.value,
            minimal_pair_group_id=question.minimal_pair_group_id,
            question_type=question.category.value,
            prompt=question.prompt,
            ground_truth=question.ground_truth,
            answer_type=question.answer_type.value,
            tolerance=question.tolerance,
            is_valid=is_valid,
        )

    def insert_validation_report(self, report: "ValidationReport") -> None:  # type: ignore[name-defined]
        """Persist a ValidationReport into `validation_reports`."""
        with self.connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO validation_reports
                (task_id, passed, collision_score, contrast_score,
                 cv_measured_value, cv_error_delta, checks_json, validated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report.task_id,
                    1 if report.passed else 0,
                    report.collision_score,
                    report.contrast_score,
                    report.gauge_measurements[0].cv_measured_value
                    if report.gauge_measurements
                    else None,
                    report.max_needle_angle_error_deg,
                    json.dumps(report.model_dump(mode="json"), sort_keys=True),
                    utc_now_iso(),
                ),
            )

    def get_validation_report(self, task_id: str) -> Optional[dict]:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM validation_reports WHERE task_id = ?", (task_id,)
            ).fetchone()
            return dict(row) if row else None

    def insert_eval_run(
        self,
        run_id: str,
        batch_id: str,
        model_name: str,
        adapter_type: str,
        prompt_template_version: str,
        config_json: dict,
        dataset_hash: str,
        status: str = "running",
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO eval_runs
                (id, batch_id, model_name, adapter_type, prompt_template_version,
                 config_json, dataset_hash, status, started_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    batch_id,
                    model_name,
                    adapter_type,
                    prompt_template_version,
                    json.dumps(config_json, sort_keys=True),
                    dataset_hash,
                    status,
                    utc_now_iso(),
                ),
            )

    def complete_eval_run(self, run_id: str, status: str = "completed") -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE eval_runs SET status = ?, completed_at = ? WHERE id = ?",
                (status, utc_now_iso(), run_id),
            )

    def insert_eval_prediction(self, pred: "EvalPredictionRecord") -> None:  # type: ignore[name-defined]
        with self.connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO eval_predictions
                (id, run_id, task_id, model_name, provider, raw_response,
                 parsed_answer, parse_status, is_correct, numeric_error,
                 latency_ms, token_usage_json, error_type, error_message)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pred.id,
                    pred.run_id,
                    pred.task_id,
                    pred.model_name,
                    pred.provider.value,
                    pred.raw_response,
                    pred.parsed_answer,
                    pred.parse_status.value if pred.parse_status else None,
                    1 if pred.is_correct else 0,
                    pred.numeric_error,
                    pred.latency_ms,
                    json.dumps(pred.token_usage.model_dump()) if pred.token_usage else None,
                    pred.error_type,
                    pred.error_message,
                ),
            )

    def list_eval_predictions(self, run_id: str) -> list["EvalPredictionRecord"]:  # type: ignore[name-defined]
        from src.core.schemas import EvalPredictionRecord, ParseStatus, ProviderType, TokenUsage

        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM eval_predictions WHERE run_id = ? ORDER BY id ASC", (run_id,)
            ).fetchall()
            out: list[EvalPredictionRecord] = []
            for r in rows:
                d = dict(r)
                out.append(
                    EvalPredictionRecord(
                        id=d["id"],
                        run_id=d["run_id"],
                        task_id=d["task_id"],
                        model_name=d["model_name"],
                        provider=ProviderType(d["provider"]),
                        raw_response=d["raw_response"],
                        parsed_answer=d["parsed_answer"],
                        parse_status=ParseStatus(d["parse_status"]) if d["parse_status"] else None,
                        is_correct=bool(d["is_correct"]),
                        numeric_error=d["numeric_error"],
                        latency_ms=d["latency_ms"] or 0.0,
                        token_usage=TokenUsage.model_validate_json(d["token_usage_json"])
                        if d["token_usage_json"]
                        else None,
                        error_type=d["error_type"],
                        error_message=d["error_message"],
                    )
                )
            return out

    def update_batch_counts(self, batch_id: str, total_requested: int, total_valid: int) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE batches SET total_requested = ?, total_valid = ? WHERE id = ?",
                (total_requested, total_valid, batch_id),
            )

    def get_batch(self, batch_id: str) -> Optional[dict]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM batches WHERE id = ?", (batch_id,)).fetchone()
            return dict(row) if row else None

    def list_batches_paginated(self, limit: int = 50, offset: int = 0) -> tuple[list[dict], int]:
        with self.connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM batches").fetchone()[0]
            rows = conn.execute(
                "SELECT * FROM batches ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            return [dict(r) for r in rows], int(total)

    def list_tasks_paginated(
        self,
        batch_id: str,
        valid_only: bool = True,
        difficulty: Optional[str] = None,
        category: Optional[str] = None,
        trap_type: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[dict], int]:
        clauses = ["batch_id = ?"]
        params: list = [batch_id]
        if valid_only:
            clauses.append("is_valid = 1")
        if difficulty:
            clauses.append("difficulty = ?")
            params.append(difficulty)
        if category:
            clauses.append("question_type = ?")
            params.append(category)
        if trap_type:
            clauses.append("trap_type = ?")
            params.append(trap_type)

        where_sql = " AND ".join(clauses)
        with self.connect() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) FROM tasks WHERE {where_sql}", tuple(params)
            ).fetchone()[0]
            rows = conn.execute(
                f"SELECT * FROM tasks WHERE {where_sql} ORDER BY id ASC LIMIT ? OFFSET ?",
                tuple(params + [limit, offset]),
            ).fetchall()
            return [dict(r) for r in rows], int(total)

    def get_eval_run(self, run_id: str) -> Optional[dict]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM eval_runs WHERE id = ?", (run_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            d["completed_tasks"] = int(
                conn.execute(
                    "SELECT COUNT(*) FROM eval_predictions WHERE run_id = ?", (run_id,)
                ).fetchone()[0]
            )
            return d

    def list_eval_runs_paginated(
        self, batch_id: Optional[str] = None, limit: int = 50, offset: int = 0
    ) -> tuple[list[dict], int]:
        with self.connect() as conn:
            if batch_id:
                total = conn.execute(
                    "SELECT COUNT(*) FROM eval_runs WHERE batch_id = ?", (batch_id,)
                ).fetchone()[0]
                rows = conn.execute(
                    "SELECT * FROM eval_runs WHERE batch_id = ? ORDER BY started_at DESC LIMIT ? OFFSET ?",
                    (batch_id, limit, offset),
                ).fetchall()
            else:
                total = conn.execute("SELECT COUNT(*) FROM eval_runs").fetchone()[0]
                rows = conn.execute(
                    "SELECT * FROM eval_runs ORDER BY started_at DESC LIMIT ? OFFSET ?",
                    (limit, offset),
                ).fetchall()
            items: list[dict] = []
            for r in rows:
                d = dict(r)
                d["completed_tasks"] = int(
                    conn.execute(
                        "SELECT COUNT(*) FROM eval_predictions WHERE run_id = ?", (d["id"],)
                    ).fetchone()[0]
                )
                items.append(d)
            return items, int(total)

    def list_eval_predictions_paginated(
        self, run_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[list["EvalPredictionRecord"], int]:  # type: ignore[name-defined]
        all_preds = self.list_eval_predictions(run_id)
        total = len(all_preds)
        return all_preds[offset : offset + limit], total

    def upsert_job(
        self,
        job_id: str,
        job_type: str,
        status: str,
        progress_current: int = 0,
        progress_total: int = 0,
        result_id: Optional[str] = None,
        error_message: Optional[str] = None,
        completed: bool = False,
    ) -> None:
        now = utc_now_iso()
        comp_at = now if completed else None
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO jobs
                (id, job_type, status, progress_current, progress_total, result_id, error_message, created_at, updated_at, completed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    status = excluded.status,
                    progress_current = excluded.progress_current,
                    progress_total = excluded.progress_total,
                    result_id = COALESCE(excluded.result_id, jobs.result_id),
                    error_message = excluded.error_message,
                    updated_at = excluded.updated_at,
                    completed_at = COALESCE(excluded.completed_at, jobs.completed_at)
                """,
                (
                    job_id,
                    job_type,
                    status,
                    progress_current,
                    progress_total,
                    result_id,
                    error_message,
                    now,
                    now,
                    comp_at,
                ),
            )

    def get_job(self, job_id: str) -> Optional[dict]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            return dict(row) if row else None

    def mark_interrupted_on_startup(self) -> None:
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                "UPDATE jobs SET status = 'interrupted', updated_at = ? WHERE status = 'running'",
                (now,),
            )
            conn.execute(
                "UPDATE eval_runs SET status = 'interrupted' WHERE status = 'running'"
            )

    def get_system_counts(self) -> dict:
        with self.connect() as conn:
            return {
                "batches": int(conn.execute("SELECT COUNT(*) FROM batches").fetchone()[0]),
                "valid_tasks": int(
                    conn.execute("SELECT COUNT(*) FROM tasks WHERE is_valid = 1").fetchone()[0]
                ),
                "rejected_tasks": int(
                    conn.execute("SELECT COUNT(*) FROM tasks WHERE is_valid = 0").fetchone()[0]
                ),
                "eval_runs": int(conn.execute("SELECT COUNT(*) FROM eval_runs").fetchone()[0]),
                "predictions": int(
                    conn.execute("SELECT COUNT(*) FROM eval_predictions").fetchone()[0]
                ),
            }
