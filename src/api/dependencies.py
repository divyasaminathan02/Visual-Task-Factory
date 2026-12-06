"""Shared FastAPI dependencies and thread-safe concurrency coordinator."""

import threading
from fastapi import Request

from src.core.config import AppConfig, DEFAULT_CONFIG
from src.storage.artifacts import ArtifactStore
from src.storage.database import DatabaseManager


class RunCoordinator:
    """Prevents concurrent execution of the same evaluation run_id."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._active_runs: set[str] = set()

    def try_acquire(self, run_id: str) -> bool:
        with self._lock:
            if run_id in self._active_runs:
                return False
            self._active_runs.add(run_id)
            return True

    def release(self, run_id: str) -> None:
        with self._lock:
            self._active_runs.discard(run_id)

    def is_active(self, run_id: str) -> bool:
        with self._lock:
            return run_id in self._active_runs


def get_app_config(request: Request) -> AppConfig:
    return getattr(request.app.state, "config", DEFAULT_CONFIG)


def get_db(request: Request) -> DatabaseManager:
    return request.app.state.db


def get_store(request: Request) -> ArtifactStore:
    return request.app.state.store


def get_coordinator(request: Request) -> RunCoordinator:
    return request.app.state.coordinator
