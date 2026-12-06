"""Pydantic v2 schemas for IndustrialVisionBench."""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class DifficultyLevel(str, Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"
    ADVERSARIAL = "adversarial"


class TrapType(str, Enum):
    NONE = "none"
    REVERSED_SCALE = "reversed_scale"
    DISTRACTOR_NEEDLE = "distractor_needle"
    CLOSELY_SPACED_TICKS = "closely_spaced_ticks"
    SIMILAR_GAUGES = "similar_gauges"
    DUAL_UNIT_SCALE = "dual_unit_scale"
    PERSPECTIVE_GLARE = "perspective_glare"


class GaugeKind(str, Enum):
    PRESSURE = "pressure"
    TEMPERATURE = "temperature"


class LEDState(str, Enum):
    GREEN = "green"
    AMBER = "amber"
    RED = "red"
    OFF = "off"


class BoundingBox(BaseModel):
    """Axis-aligned pixel bounding box (x1, y1, x2, y2)."""

    x1: int
    y1: int
    x2: int
    y2: int

    @property
    def width(self) -> int:
        return max(0, self.x2 - self.x1)

    @property
    def height(self) -> int:
        return max(0, self.y2 - self.y1)

    @property
    def center(self) -> tuple[int, int]:
        return ((self.x1 + self.x2) // 2, (self.y1 + self.y2) // 2)


class SafetyZone(BaseModel):
    """Arc safety zone on an analog gauge."""

    label: str  # "safe" | "caution" | "danger"
    min_val: float
    max_val: float
    color_name: str
    rgb: tuple[int, int, int]


class AnalogGaugeSpec(BaseModel):
    """Complete specification of a rendered analog dial gauge.

    Angle convention (screen coordinates, 0 deg = +X right, 90 deg = +Y down):
    - Standard sweep starts at `start_angle_deg` (default 135 deg, bottom-left)
      and sweeps clockwise by `sweep_angle_deg` (default 270 deg) to 405 deg (bottom-right).
    - If `is_reversed` is True, `min_val` is at `start_angle_deg + sweep_angle_deg`
      and `max_val` is at `start_angle_deg` (scale increases counter-clockwise).
    """

    id: str
    label: str
    kind: GaugeKind
    unit: str
    secondary_unit: Optional[str] = None
    min_val: float
    max_val: float
    is_reversed: bool = False
    major_tick_step: float
    minor_tick_divisions: int = 4
    start_angle_deg: float = 135.0
    sweep_angle_deg: float = 270.0
    safety_zones: list[SafetyZone] = Field(default_factory=list)
    true_value: float
    needle_angle_deg: float
    active_zone: str
    distractor_value: Optional[float] = None
    distractor_angle_deg: Optional[float] = None
    center: tuple[int, int]
    radius: int
    bbox: BoundingBox


class DigitalDisplaySpec(BaseModel):
    """Specification of a digital LCD/LED numeric readout."""

    id: str
    label: str
    value: float
    formatted_value: str
    unit: str
    precision: int = 1
    bbox: BoundingBox


class StatusLEDSpec(BaseModel):
    """Specification of a circular status indicator LED."""

    id: str
    label: str
    state: LEDState
    center: tuple[int, int]
    radius: int
    rgb: tuple[int, int, int]
    bbox: BoundingBox


class WarningIndicatorSpec(BaseModel):
    """Specification of a rectangular annunciator warning tile."""

    id: str
    text: str
    active: bool
    severity: str  # "info" | "warning" | "critical"
    bbox: BoundingBox


class DistortionSpec(BaseModel):
    """Controlled visual distortions applied after base rendering."""

    brightness_delta: float = 0.0
    contrast_factor: float = 1.0
    gaussian_noise_std: float = 0.0
    glare_center: Optional[tuple[int, int]] = None
    glare_intensity: float = 0.0
    perspective_matrix: Optional[list[list[float]]] = None


class PanelConfig(BaseModel):
    """Configuration for generating a single industrial instrument panel."""

    width: int = 1024
    height: int = 768
    difficulty: DifficultyLevel = DifficultyLevel.MEDIUM
    traps: list[TrapType] = Field(default_factory=list)
    seed: int = 42
    theme: str = "dark_industrial"


class PanelSceneGraph(BaseModel):
    """Complete structured ground-truth representation of a generated panel."""

    task_id: str
    batch_id: Optional[str] = None
    seed: int
    difficulty: DifficultyLevel
    traps: list[TrapType] = Field(default_factory=list)
    image_width: int
    image_height: int
    font_used: str
    panel_title: str
    gauges: list[AnalogGaugeSpec] = Field(default_factory=list)
    displays: list[DigitalDisplaySpec] = Field(default_factory=list)
    leds: list[StatusLEDSpec] = Field(default_factory=list)
    warnings: list[WarningIndicatorSpec] = Field(default_factory=list)
    distortion: DistortionSpec = Field(default_factory=DistortionSpec)
    minimal_pair_group_id: Optional[str] = None
    minimal_pair_variant: Optional[str] = None  # "base" | "perturbed"


class QuestionCategory(str, Enum):
    NUMERIC_GAUGE_READING = "numeric_gauge_reading"
    TICK_MARK_INTERPRETATION = "tick_mark_interpretation"
    UNIT_IDENTIFICATION = "unit_identification"
    WARNING_INDICATOR_DETECTION = "warning_indicator_detection"
    SPATIAL_RELATIONSHIP = "spatial_relationship"
    MULTIPLE_GAUGE_COMPARISON = "multiple_gauge_comparison"
    THRESHOLD_SAFETY_ZONE = "threshold_safety_zone"
    ADVERSARIAL_TRAP_INTERPRETATION = "adversarial_trap_interpretation"


class AnswerType(str, Enum):
    FLOAT = "float"
    INT = "int"
    STRING = "string"
    BOOLEAN = "boolean"
    CATEGORICAL = "categorical"
    LIST_STR = "list_str"


class ScoringFormat(str, Enum):
    NUMERIC_TOLERANCE = "numeric_tolerance"
    EXACT_MATCH = "exact_match"
    CASE_INSENSITIVE_EXACT = "case_insensitive_exact"
    SET_MATCH = "set_match"


class GroundTruthEvidence(BaseModel):
    """Independently calculated mathematical/scene evidence for a ground-truth answer."""

    source_element_ids: list[str]
    calculation_method: str
    intermediate_values: dict = Field(default_factory=dict)


class QuestionTask(BaseModel):
    """A single verifiable visual question-answer task grounded in a PanelSceneGraph."""

    task_id: str
    scene_task_id: str
    batch_id: Optional[str] = None
    seed: int
    difficulty: DifficultyLevel
    category: QuestionCategory
    trap_type: TrapType = TrapType.NONE
    minimal_pair_group_id: Optional[str] = None
    minimal_pair_variant: Optional[str] = None
    prompt: str
    ground_truth: str
    answer_type: AnswerType
    scoring_format: ScoringFormat
    tolerance: Optional[float] = None
    unit: Optional[str] = None
    evidence: GroundTruthEvidence


class ValidationConfig(BaseModel):
    """Configurable thresholds for independent OpenCV pixel validation."""

    min_michelson_contrast: float = 0.35
    min_laplacian_sharpness: float = 25.0
    max_allowed_bbox_iou: float = 0.02
    max_needle_angle_error_deg: float = 5.0
    max_distractor_angle_error_deg: float = 6.5
    min_needle_pixels: int = 12
    min_display_contrast: float = 35.0
    min_display_fg_ratio: float = 0.005
    min_active_warning_v: float = 130.0
    min_active_warning_s: float = 110.0
    max_inactive_warning_v: float = 125.0
    max_inactive_warning_s: float = 95.0
    min_dial_visible_ratio: float = 0.45
    min_label_fg_ratio: float = 0.008
    min_major_ticks_detected: int = 3


class ValidationCheck(BaseModel):
    """Single named validation gate result."""

    name: str
    passed: bool
    measured: Optional[float | str] = None
    expected: Optional[float | str] = None
    threshold: Optional[str] = None
    details: str = ""


class GaugeCVMeasurement(BaseModel):
    """Independent OpenCV measurement of an analog gauge's rendered needles."""

    gauge_id: str
    detected_angle_deg: Optional[float] = None
    expected_angle_deg: float
    angle_error_deg: Optional[float] = None
    cv_measured_value: Optional[float] = None
    expected_value: float
    value_error: Optional[float] = None
    distractor_detected_angle_deg: Optional[float] = None
    distractor_expected_angle_deg: Optional[float] = None
    distractor_angle_error_deg: Optional[float] = None
    safety_zones_verified: bool = True
    major_ticks_detected: Optional[int] = None
    label_present: bool = True
    dial_visible_ratio: float = 1.0
    passed: bool


class LEDCVMeasurement(BaseModel):
    """Independent OpenCV HSV measurement of a status LED."""

    led_id: str
    detected_state: str
    expected_state: str
    median_hsv: list[float]
    passed: bool


class WarningCVMeasurement(BaseModel):
    """Independent OpenCV readability measurement of a warning annunciator tile."""

    warning_id: str
    expected_active: bool
    mean_s: float
    mean_v: float
    passed: bool


class OCRStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class GaugeOCRMeasurement(BaseModel):
    """Independent OpenCV OCR verification measurement for a gauge's unit label."""

    gauge_id: str
    expected_unit: str
    detected_unit: Optional[str] = None
    confidence: float = 0.0
    margin: float = 0.0
    status: OCRStatus
    reason: str = ""


class ValidationReport(BaseModel):
    """Complete pixel-level validation report and evidence for a generated panel."""

    task_id: str
    passed: bool
    collision_score: float
    contrast_score: float
    sharpness_score: float
    max_needle_angle_error_deg: float
    max_value_error: float
    ocr_status: OCRStatus = OCRStatus.PASS
    gauge_measurements: list[GaugeCVMeasurement] = Field(default_factory=list)
    ocr_measurements: list[GaugeOCRMeasurement] = Field(default_factory=list)
    led_measurements: list[LEDCVMeasurement] = Field(default_factory=list)
    warning_measurements: list[WarningCVMeasurement] = Field(default_factory=list)
    checks: list[ValidationCheck] = Field(default_factory=list)
    rejection_reasons: list[str] = Field(default_factory=list)


class ProviderType(str, Enum):
    MOCK = "mock"
    OLLAMA = "ollama"
    OPENAI_COMPATIBLE = "openai_compatible"
    GEMINI = "gemini"


class ModelProviderConfig(BaseModel):
    """Configuration for a multimodal model provider (no raw credentials)."""

    provider: ProviderType
    model_name: str
    base_url: Optional[str] = None
    api_key_env: Optional[str] = None
    temperature: float = 0.0
    seed: Optional[int] = 42
    max_tokens: int = 256
    timeout_s: float = 60.0
    max_retries: int = 2
    mock_mode: str = "deterministic_sim"  # "deterministic_sim" | "always_error" | "ambiguous" | "constant"
    mock_constant_response: Optional[str] = None


class TokenUsage(BaseModel):
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None


class ModelResponse(BaseModel):
    """Raw output returned by a VLM adapter (zero ground-truth or scoring fields)."""

    raw_text: str
    model_name: str
    provider: ProviderType
    latency_ms: float
    token_usage: Optional[TokenUsage] = None
    finish_reason: Optional[str] = None


class ParseStatus(str, Enum):
    OK = "ok"
    AMBIGUOUS = "ambiguous"
    UNPARSEABLE = "unparseable"


class ParseResult(BaseModel):
    status: ParseStatus
    parsed_value: Optional[str] = None
    reason: Optional[str] = None


class EvalPredictionRecord(BaseModel):
    """Persisted evaluation record for a single (run_id, task_id)."""

    id: str
    run_id: str
    task_id: str
    model_name: str
    provider: ProviderType
    raw_response: Optional[str] = None
    parsed_answer: Optional[str] = None
    parse_status: Optional[ParseStatus] = None
    is_correct: bool = False
    numeric_error: Optional[float] = None
    latency_ms: float = 0.0
    token_usage: Optional[TokenUsage] = None
    error_type: Optional[str] = None
    error_message: Optional[str] = None


class StratifiedMetric(BaseModel):
    correct: int
    total: int
    scored_total: int
    accuracy: float
    scored_accuracy: Optional[float] = None


class ConfusionMatrix(BaseModel):
    labels: list[str]
    matrix: dict[str, dict[str, int]]  # expected -> predicted (includes "__UNKNOWN__")


class MinimalPairMetrics(BaseModel):
    total_pairs: int
    completed_pairs: int
    both_correct_count: int
    distinguished_count: int
    consistency_rate: float
    distinguished_rate: float


class FailureCase(BaseModel):
    task_id: str
    category: QuestionCategory
    difficulty: DifficultyLevel
    expected: str
    parsed_answer: Optional[str]
    parse_status: Optional[ParseStatus]
    raw_response: Optional[str]
    error_message: Optional[str] = None


class MetricsReport(BaseModel):
    """Aggregated evaluation metrics and failure analysis for an EvalRun."""

    run_id: str
    batch_id: str
    model_name: str
    provider: ProviderType
    is_mock: bool
    dataset_hash: str
    prompt_template_version: str
    provider_config: ModelProviderConfig
    evaluated_at: str
    total_tasks: int
    evaluated_tasks: int
    error_count: int
    error_rate: float
    unparseable_count: int
    unparseable_rate: float
    overall_accuracy: float
    scored_accuracy: Optional[float] = None
    numeric_mae: Optional[float] = None
    numeric_rmse: Optional[float] = None
    mean_latency_ms: float
    total_tokens: int
    accuracy_by_category: dict[str, StratifiedMetric] = Field(default_factory=dict)
    accuracy_by_difficulty: dict[str, StratifiedMetric] = Field(default_factory=dict)
    accuracy_by_trap: dict[str, StratifiedMetric] = Field(default_factory=dict)
    minimal_pair_metrics: Optional[MinimalPairMetrics] = None
    confusion_matrices: dict[str, ConfusionMatrix] = Field(default_factory=dict)
    failure_cases: list[FailureCase] = Field(default_factory=list)


class ModelComparisonReport(BaseModel):
    """Side-by-side comparison across multiple evaluated models on a batch."""

    batch_id: str
    dataset_hash: str
    reports: list[MetricsReport]



