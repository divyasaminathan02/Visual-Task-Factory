"""Pydantic request/response schemas for FastAPI with strict GT & secret isolation."""

import re
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.core.schemas import (
    DifficultyLevel,
    EvalPredictionRecord,
    ModelProviderConfig,
    TrapType,
)

_ENV_VAR_RE = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")


class ErrorResponse(BaseModel):
    error_code: str
    detail: str
    status_code: int


class HealthResponse(BaseModel):
    status: str
    version: str
    db_ok: bool


class SystemStatusResponse(BaseModel):
    status: str
    counts: dict[str, int]
    supported_providers: list[str]


class BatchGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    batch_id: Optional[str] = Field(default=None, pattern=r"^[A-Za-z0-9_-]{3,64}$")
    name: str = Field(min_length=1, max_length=120)
    seed: int = Field(default=42, ge=0, le=2_147_483_647)
    num_panels: int = Field(default=4, ge=1, le=50)
    difficulty_mix: dict[DifficultyLevel, float] = Field(
        default_factory=lambda: {
            DifficultyLevel.EASY: 0.25,
            DifficultyLevel.MEDIUM: 0.25,
            DifficultyLevel.HARD: 0.25,
            DifficultyLevel.ADVERSARIAL: 0.25,
        }
    )
    traps: list[TrapType] = Field(default_factory=list, max_length=10)
    include_minimal_pairs: bool = True
    run_in_background: bool = False

    @field_validator("difficulty_mix")
    @classmethod
    def validate_mix(cls, v: dict[DifficultyLevel, float]) -> dict[DifficultyLevel, float]:
        if not v:
            raise ValueError("difficulty_mix must not be empty")
        if any(w < 0 for w in v.values()):
            raise ValueError("difficulty_mix weights must be non-negative")
        if sum(v.values()) <= 0:
            raise ValueError("difficulty_mix weights must sum to > 0")
        return v


class BatchSummary(BaseModel):
    id: str
    name: str
    domain: str
    seed: int
    total_requested: int
    total_valid: int
    created_at: str


class JobStatusResponse(BaseModel):
    id: str
    job_type: str
    status: str
    progress_current: int
    progress_total: int
    result_id: Optional[str] = None
    error_message: Optional[str] = None
    created_at: str
    updated_at: str
    completed_at: Optional[str] = None


class PublicTaskResponse(BaseModel):
    """Public task view: strictly excludes ground_truth, tolerance, and evidence."""

    model_config = ConfigDict(extra="forbid")

    task_id: str
    scene_task_id: str
    batch_id: str
    seed: int
    difficulty: str
    category: str
    trap_type: str
    minimal_pair_group_id: Optional[str] = None
    minimal_pair_variant: Optional[str] = None
    prompt: str
    answer_type: str
    image_url: str
    is_valid: bool


class PublicValidationCheckSummary(BaseModel):
    name: str
    passed: bool
    details: str


class PublicValidationSummary(BaseModel):
    """Sanitized validation evidence: proves CV checks passed without leaking element answers."""

    task_id: str
    passed: bool
    collision_score: float
    contrast_score: float
    sharpness_score: float
    max_needle_angle_error_deg: float
    checks: list[PublicValidationCheckSummary]
    rejection_reasons: list[str]


class CreateEvalRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: Optional[str] = Field(default=None, pattern=r"^[A-Za-z0-9_-]{3,64}$")
    batch_id: str = Field(min_length=1, max_length=64)
    provider_config: ModelProviderConfig
    prompt_template_version: str = Field(default="v1", max_length=32)
    run_in_background: bool = False

    @field_validator("provider_config")
    @classmethod
    def validate_no_raw_secrets(cls, cfg: ModelProviderConfig) -> ModelProviderConfig:
        if cfg.api_key_env is not None and not _ENV_VAR_RE.match(cfg.api_key_env):
            raise ValueError(
                "api_key_env must be an uppercase environment variable name (e.g. OPENAI_API_KEY), never a raw secret"
            )
        return cfg


class EvalRunSummary(BaseModel):
    id: str
    batch_id: str
    model_name: str
    adapter_type: str
    prompt_template_version: str
    dataset_hash: str
    status: str
    completed_tasks: int
    total_valid_tasks: int
    started_at: str
    completed_at: Optional[str] = None


class PaginatedBatchesResponse(BaseModel):
    items: list[BatchSummary]
    total: int
    limit: int
    offset: int


class PaginatedTasksResponse(BaseModel):
    items: list[PublicTaskResponse]
    total: int
    limit: int
    offset: int


class PaginatedEvalRunsResponse(BaseModel):
    items: list[EvalRunSummary]
    total: int
    limit: int
    offset: int


class PaginatedPredictionsResponse(BaseModel):
    items: list[EvalPredictionRecord]
    total: int
    limit: int
    offset: int
