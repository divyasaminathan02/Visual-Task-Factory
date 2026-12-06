"""Question generation and independent mathematical ground-truth engine."""

from collections import defaultdict
from typing import Optional

from src.core.rng import DeterministicRNG
from src.core.schemas import (
    AnalogGaugeSpec,
    AnswerType,
    GroundTruthEvidence,
    PanelSceneGraph,
    QuestionCategory,
    QuestionTask,
    ScoringFormat,
    TrapType,
)
from src.factory.question_templates import TEMPLATES


_ORDINALS = ["first", "second", "third", "fourth"]


def angle_to_value(
    needle_angle_deg: float,
    min_val: float,
    max_val: float,
    start_angle_deg: float = 135.0,
    sweep_angle_deg: float = 270.0,
    is_reversed: bool = False,
) -> float:
    """Independently compute gauge value from rendered needle angle and scale geometry."""
    span = max_val - min_val
    if span <= 0 or sweep_angle_deg <= 0:
        raise ValueError("Invalid gauge range or sweep angle")
    if is_reversed:
        fraction = ((start_angle_deg + sweep_angle_deg) - needle_angle_deg) / sweep_angle_deg
    else:
        fraction = (needle_angle_deg - start_angle_deg) / sweep_angle_deg
    return min_val + fraction * span


def compute_gauge_tolerance(gauge: AnalogGaugeSpec) -> float:
    """Compute acceptable numeric tolerance from gauge tick resolution and span."""
    span = gauge.max_val - gauge.min_val
    minor_step = gauge.major_tick_step / max(1, gauge.minor_tick_divisions)
    return round(max(0.5 * minor_step, 0.02 * span), 4)


def classify_zone_from_value(value: float, gauge: AnalogGaugeSpec) -> str:
    for z in gauge.safety_zones:
        if z.min_val <= value <= z.max_val:
            return z.label
    return gauge.safety_zones[-1].label


def is_clear_of_zone_boundary(gauge: AnalogGaugeSpec, margin_ratio: float = 0.015) -> bool:
    """Ambiguity guard: reject if needle sits within `margin_ratio` of any zone boundary."""
    span = gauge.max_val - gauge.min_val
    margin = margin_ratio * span
    for z in gauge.safety_zones[:-1]:
        if abs(gauge.true_value - z.max_val) < margin:
            return False
    return True


def _has_unique_labels(items: list) -> bool:
    labels = [getattr(item, "label", getattr(item, "text", "")) for item in items]
    return len(labels) == len(set(labels))


class QuestionGenerator:
    """Generates unambiguous, independently verified QuestionTasks from PanelSceneGraph."""

    def _verify_gauge_value(self, gauge: AnalogGaugeSpec) -> float:
        derived = angle_to_value(
            gauge.needle_angle_deg,
            gauge.min_val,
            gauge.max_val,
            gauge.start_angle_deg,
            gauge.sweep_angle_deg,
            gauge.is_reversed,
        )
        if abs(derived - gauge.true_value) > 0.05:
            raise ValueError(
                f"Ground-truth mismatch on {gauge.id}: derived={derived:.4f}, meta={gauge.true_value:.4f}"
            )
        return round(derived, 2)

    def _make_numeric_reading(
        self, scene: PanelSceneGraph, rng: DeterministicRNG, idx: int
    ) -> Optional[QuestionTask]:
        if not scene.gauges or not _has_unique_labels(scene.gauges):
            return None
        # Prefer digital display occasionally if available, otherwise analog gauge
        if scene.displays and _has_unique_labels(scene.displays) and rng.integers(0, 4) == 0:
            disp = rng.choice(scene.displays)
            prompt = TEMPLATES[QuestionCategory.NUMERIC_GAUGE_READING][1].format(label=disp.label)
            return QuestionTask(
                task_id=f"{scene.task_id}_q{idx}",
                scene_task_id=scene.task_id,
                batch_id=scene.batch_id,
                seed=scene.seed,
                difficulty=scene.difficulty,
                category=QuestionCategory.NUMERIC_GAUGE_READING,
                trap_type=TrapType.NONE,
                minimal_pair_group_id=scene.minimal_pair_group_id,
                minimal_pair_variant=scene.minimal_pair_variant,
                prompt=prompt,
                ground_truth=f"{disp.value:.{disp.precision}f}",
                answer_type=AnswerType.FLOAT,
                scoring_format=ScoringFormat.NUMERIC_TOLERANCE,
                tolerance=0.05,
                unit=disp.unit,
                evidence=GroundTruthEvidence(
                    source_element_ids=[disp.id],
                    calculation_method="digital_display_readout",
                    intermediate_values={"formatted_value": disp.formatted_value, "unit": disp.unit},
                ),
            )

        gauge = rng.choice(scene.gauges)
        derived = self._verify_gauge_value(gauge)
        tol = compute_gauge_tolerance(gauge)
        prompt = TEMPLATES[QuestionCategory.NUMERIC_GAUGE_READING][0].format(label=gauge.label)
        return QuestionTask(
            task_id=f"{scene.task_id}_q{idx}",
            scene_task_id=scene.task_id,
            batch_id=scene.batch_id,
            seed=scene.seed,
            difficulty=scene.difficulty,
            category=QuestionCategory.NUMERIC_GAUGE_READING,
            trap_type=TrapType.REVERSED_SCALE if gauge.is_reversed else TrapType.NONE,
            minimal_pair_group_id=scene.minimal_pair_group_id,
            minimal_pair_variant=scene.minimal_pair_variant,
            prompt=prompt,
            ground_truth=f"{derived:.2f}",
            answer_type=AnswerType.FLOAT,
            scoring_format=ScoringFormat.NUMERIC_TOLERANCE,
            tolerance=tol,
            unit=gauge.unit,
            evidence=GroundTruthEvidence(
                source_element_ids=[gauge.id],
                calculation_method="angle_to_value_linear",
                intermediate_values={
                    "needle_angle_deg": gauge.needle_angle_deg,
                    "start_angle_deg": gauge.start_angle_deg,
                    "sweep_angle_deg": gauge.sweep_angle_deg,
                    "min_val": gauge.min_val,
                    "max_val": gauge.max_val,
                    "is_reversed": gauge.is_reversed,
                    "derived_value": derived,
                },
            ),
        )

    def _make_tick_interpretation(
        self, scene: PanelSceneGraph, rng: DeterministicRNG, idx: int
    ) -> Optional[QuestionTask]:
        if not scene.gauges or not _has_unique_labels(scene.gauges):
            return None
        gauge = rng.choice(scene.gauges)
        variant = rng.integers(0, 2)
        if variant == 0:
            step = round(gauge.major_tick_step / max(1, gauge.minor_tick_divisions), 4)
            prompt = TEMPLATES[QuestionCategory.TICK_MARK_INTERPRETATION][0].format(label=gauge.label)
            return QuestionTask(
                task_id=f"{scene.task_id}_q{idx}",
                scene_task_id=scene.task_id,
                batch_id=scene.batch_id,
                seed=scene.seed,
                difficulty=scene.difficulty,
                category=QuestionCategory.TICK_MARK_INTERPRETATION,
                trap_type=TrapType.CLOSELY_SPACED_TICKS if gauge.minor_tick_divisions >= 10 else TrapType.NONE,
                prompt=prompt,
                ground_truth=f"{step:g}",
                answer_type=AnswerType.FLOAT,
                scoring_format=ScoringFormat.NUMERIC_TOLERANCE,
                tolerance=1e-3,
                unit=gauge.unit,
                evidence=GroundTruthEvidence(
                    source_element_ids=[gauge.id],
                    calculation_method="major_step_divided_by_minor_divisions",
                    intermediate_values={
                        "major_tick_step": gauge.major_tick_step,
                        "minor_tick_divisions": gauge.minor_tick_divisions,
                        "minor_tick_value": step,
                    },
                ),
            )
        prompt = TEMPLATES[QuestionCategory.TICK_MARK_INTERPRETATION][1].format(label=gauge.label)
        return QuestionTask(
            task_id=f"{scene.task_id}_q{idx}",
            scene_task_id=scene.task_id,
            batch_id=scene.batch_id,
            seed=scene.seed,
            difficulty=scene.difficulty,
            category=QuestionCategory.TICK_MARK_INTERPRETATION,
            trap_type=TrapType.CLOSELY_SPACED_TICKS if gauge.minor_tick_divisions >= 10 else TrapType.NONE,
            prompt=prompt,
            ground_truth=str(gauge.minor_tick_divisions),
            answer_type=AnswerType.INT,
            scoring_format=ScoringFormat.EXACT_MATCH,
            tolerance=0.0,
            evidence=GroundTruthEvidence(
                source_element_ids=[gauge.id],
                calculation_method="minor_tick_division_count",
                intermediate_values={"minor_tick_divisions": gauge.minor_tick_divisions},
            ),
        )

    def _make_unit_identification(
        self, scene: PanelSceneGraph, rng: DeterministicRNG, idx: int
    ) -> Optional[QuestionTask]:
        if not scene.gauges or not _has_unique_labels(scene.gauges):
            return None
        gauge = rng.choice(scene.gauges)
        prompt = TEMPLATES[QuestionCategory.UNIT_IDENTIFICATION][0].format(label=gauge.label)
        return QuestionTask(
            task_id=f"{scene.task_id}_q{idx}",
            scene_task_id=scene.task_id,
            batch_id=scene.batch_id,
            seed=scene.seed,
            difficulty=scene.difficulty,
            category=QuestionCategory.UNIT_IDENTIFICATION,
            trap_type=TrapType.DUAL_UNIT_SCALE if gauge.secondary_unit else TrapType.NONE,
            prompt=prompt,
            ground_truth=gauge.unit,
            answer_type=AnswerType.STRING,
            scoring_format=ScoringFormat.CASE_INSENSITIVE_EXACT,
            tolerance=None,
            evidence=GroundTruthEvidence(
                source_element_ids=[gauge.id],
                calculation_method="direct_unit_lookup",
                intermediate_values={"unit": gauge.unit, "secondary_unit": gauge.secondary_unit},
            ),
        )

    def _make_warning_detection(
        self, scene: PanelSceneGraph, rng: DeterministicRNG, idx: int
    ) -> Optional[QuestionTask]:
        if not scene.warnings or not _has_unique_labels(scene.warnings):
            return None
        variant = rng.integers(0, 2)
        if variant == 0:
            active_labels = [w.text for w in scene.warnings if w.active]
            gt = ", ".join(active_labels) if active_labels else "NONE"
            prompt = TEMPLATES[QuestionCategory.WARNING_INDICATOR_DETECTION][0]
            return QuestionTask(
                task_id=f"{scene.task_id}_q{idx}",
                scene_task_id=scene.task_id,
                batch_id=scene.batch_id,
                seed=scene.seed,
                difficulty=scene.difficulty,
                category=QuestionCategory.WARNING_INDICATOR_DETECTION,
                prompt=prompt,
                ground_truth=gt,
                answer_type=AnswerType.LIST_STR,
                scoring_format=ScoringFormat.SET_MATCH,
                evidence=GroundTruthEvidence(
                    source_element_ids=[w.id for w in scene.warnings],
                    calculation_method="active_warning_filter",
                    intermediate_values={"active_warnings": active_labels},
                ),
            )
        warn = rng.choice(scene.warnings)
        prompt = TEMPLATES[QuestionCategory.WARNING_INDICATOR_DETECTION][1].format(text=warn.text)
        return QuestionTask(
            task_id=f"{scene.task_id}_q{idx}",
            scene_task_id=scene.task_id,
            batch_id=scene.batch_id,
            seed=scene.seed,
            difficulty=scene.difficulty,
            category=QuestionCategory.WARNING_INDICATOR_DETECTION,
            prompt=prompt,
            ground_truth="true" if warn.active else "false",
            answer_type=AnswerType.BOOLEAN,
            scoring_format=ScoringFormat.CASE_INSENSITIVE_EXACT,
            evidence=GroundTruthEvidence(
                source_element_ids=[warn.id],
                calculation_method="warning_active_flag",
                intermediate_values={"text": warn.text, "active": warn.active},
            ),
        )

    def _make_spatial_relationship(
        self, scene: PanelSceneGraph, rng: DeterministicRNG, idx: int
    ) -> Optional[QuestionTask]:
        if len(scene.leds) >= 2 and _has_unique_labels(scene.leds) and rng.integers(0, 2) == 0:
            sorted_leds = sorted(scene.leds, key=lambda l: l.center[0])
            pos = rng.integers(0, len(sorted_leds) - 1)
            left_led = sorted_leds[pos]
            right_led = sorted_leds[pos + 1]
            prompt = TEMPLATES[QuestionCategory.SPATIAL_RELATIONSHIP][0].format(
                left_label=left_led.label
            )
            return QuestionTask(
                task_id=f"{scene.task_id}_q{idx}",
                scene_task_id=scene.task_id,
                batch_id=scene.batch_id,
                seed=scene.seed,
                difficulty=scene.difficulty,
                category=QuestionCategory.SPATIAL_RELATIONSHIP,
                prompt=prompt,
                ground_truth=right_led.state.value,
                answer_type=AnswerType.CATEGORICAL,
                scoring_format=ScoringFormat.CASE_INSENSITIVE_EXACT,
                evidence=GroundTruthEvidence(
                    source_element_ids=[left_led.id, right_led.id],
                    calculation_method="spatial_x_adjacency_leds",
                    intermediate_values={
                        "left_x": left_led.center[0],
                        "right_x": right_led.center[0],
                        "right_state": right_led.state.value,
                    },
                ),
            )

        if scene.gauges and _has_unique_labels(scene.gauges):
            sorted_gauges = sorted(scene.gauges, key=lambda g: g.center[0])
            pos = rng.integers(0, min(len(sorted_gauges), len(_ORDINALS)))
            target = sorted_gauges[pos]
            prompt = TEMPLATES[QuestionCategory.SPATIAL_RELATIONSHIP][1].format(
                ordinal=_ORDINALS[pos]
            )
            return QuestionTask(
                task_id=f"{scene.task_id}_q{idx}",
                scene_task_id=scene.task_id,
                batch_id=scene.batch_id,
                seed=scene.seed,
                difficulty=scene.difficulty,
                category=QuestionCategory.SPATIAL_RELATIONSHIP,
                prompt=prompt,
                ground_truth=target.label,
                answer_type=AnswerType.STRING,
                scoring_format=ScoringFormat.CASE_INSENSITIVE_EXACT,
                evidence=GroundTruthEvidence(
                    source_element_ids=[g.id for g in sorted_gauges],
                    calculation_method="spatial_x_sort_gauges",
                    intermediate_values={
                        "sorted_centers_x": [g.center[0] for g in sorted_gauges],
                        "selected_index": pos,
                    },
                ),
            )
        return None

    def _make_multiple_gauge_comparison(
        self, scene: PanelSceneGraph, rng: DeterministicRNG, idx: int
    ) -> Optional[QuestionTask]:
        if len(scene.gauges) < 2 or not _has_unique_labels(scene.gauges):
            return None

        # Group gauges by unit and check tie-breaking ambiguity guard
        by_unit: dict[str, list[AnalogGaugeSpec]] = defaultdict(list)
        for g in scene.gauges:
            by_unit[g.unit].append(g)

        for unit, group in by_unit.items():
            if len(group) >= 2:
                ranked = sorted(group, key=lambda g: self._verify_gauge_value(g), reverse=True)
                v1 = self._verify_gauge_value(ranked[0])
                v2 = self._verify_gauge_value(ranked[1])
                min_gap = 2.0 * max(compute_gauge_tolerance(ranked[0]), compute_gauge_tolerance(ranked[1]))
                if (v1 - v2) >= min_gap:
                    labels = ", ".join(g.label for g in group)
                    prompt = TEMPLATES[QuestionCategory.MULTIPLE_GAUGE_COMPARISON][0].format(
                        unit=unit, labels=labels
                    )
                    return QuestionTask(
                        task_id=f"{scene.task_id}_q{idx}",
                        scene_task_id=scene.task_id,
                        batch_id=scene.batch_id,
                        seed=scene.seed,
                        difficulty=scene.difficulty,
                        category=QuestionCategory.MULTIPLE_GAUGE_COMPARISON,
                        prompt=prompt,
                        ground_truth=ranked[0].label,
                        answer_type=AnswerType.STRING,
                        scoring_format=ScoringFormat.CASE_INSENSITIVE_EXACT,
                        evidence=GroundTruthEvidence(
                            source_element_ids=[g.id for g in group],
                            calculation_method="same_unit_max_with_gap_guard",
                            intermediate_values={
                                "unit": unit,
                                "values": {g.label: self._verify_gauge_value(g) for g in group},
                                "gap": round(v1 - v2, 4),
                                "min_required_gap": min_gap,
                            },
                        ),
                    )

        # Fallback: count gauges in danger zone (only if all gauges clear of boundary)
        if all(is_clear_of_zone_boundary(g) for g in scene.gauges):
            danger_ids = [
                g.id for g in scene.gauges
                if classify_zone_from_value(self._verify_gauge_value(g), g) == "danger"
            ]
            prompt = TEMPLATES[QuestionCategory.MULTIPLE_GAUGE_COMPARISON][1]
            return QuestionTask(
                task_id=f"{scene.task_id}_q{idx}",
                scene_task_id=scene.task_id,
                batch_id=scene.batch_id,
                seed=scene.seed,
                difficulty=scene.difficulty,
                category=QuestionCategory.MULTIPLE_GAUGE_COMPARISON,
                prompt=prompt,
                ground_truth=str(len(danger_ids)),
                answer_type=AnswerType.INT,
                scoring_format=ScoringFormat.EXACT_MATCH,
                tolerance=0.0,
                evidence=GroundTruthEvidence(
                    source_element_ids=[g.id for g in scene.gauges],
                    calculation_method="danger_zone_count",
                    intermediate_values={"danger_gauge_ids": danger_ids},
                ),
            )
        return None

    def _make_threshold_safety_zone(
        self, scene: PanelSceneGraph, rng: DeterministicRNG, idx: int
    ) -> Optional[QuestionTask]:
        if not scene.gauges or not _has_unique_labels(scene.gauges):
            return None
        clear_gauges = [g for g in scene.gauges if is_clear_of_zone_boundary(g)]
        if not clear_gauges:
            return None
        gauge = rng.choice(clear_gauges)
        derived = self._verify_gauge_value(gauge)
        zone = classify_zone_from_value(derived, gauge)
        prompt = TEMPLATES[QuestionCategory.THRESHOLD_SAFETY_ZONE][0].format(label=gauge.label)
        return QuestionTask(
            task_id=f"{scene.task_id}_q{idx}",
            scene_task_id=scene.task_id,
            batch_id=scene.batch_id,
            seed=scene.seed,
            difficulty=scene.difficulty,
            category=QuestionCategory.THRESHOLD_SAFETY_ZONE,
            prompt=prompt,
            ground_truth=zone,
            answer_type=AnswerType.CATEGORICAL,
            scoring_format=ScoringFormat.CASE_INSENSITIVE_EXACT,
            evidence=GroundTruthEvidence(
                source_element_ids=[gauge.id],
                calculation_method="zone_interval_lookup",
                intermediate_values={
                    "derived_value": derived,
                    "zone_bounds": [z.model_dump(mode="json") for z in gauge.safety_zones],
                    "active_zone": zone,
                },
            ),
        )

    def _make_adversarial_trap(
        self, scene: PanelSceneGraph, rng: DeterministicRNG, idx: int
    ) -> Optional[QuestionTask]:
        if not scene.gauges or not _has_unique_labels(scene.gauges):
            return None
        trap_gauges = [
            g for g in scene.gauges if g.is_reversed or g.distractor_angle_deg is not None
        ]
        if not trap_gauges:
            return None
        gauge = rng.choice(trap_gauges)
        derived = self._verify_gauge_value(gauge)
        tol = compute_gauge_tolerance(gauge)

        if gauge.distractor_angle_deg is not None:
            trap_type = TrapType.DISTRACTOR_NEEDLE
            prompt = TEMPLATES[QuestionCategory.ADVERSARIAL_TRAP_INTERPRETATION][1].format(
                label=gauge.label
            )
        else:
            trap_type = TrapType.REVERSED_SCALE
            prompt = TEMPLATES[QuestionCategory.ADVERSARIAL_TRAP_INTERPRETATION][0].format(
                label=gauge.label
            )

        return QuestionTask(
            task_id=f"{scene.task_id}_q{idx}",
            scene_task_id=scene.task_id,
            batch_id=scene.batch_id,
            seed=scene.seed,
            difficulty=scene.difficulty,
            category=QuestionCategory.ADVERSARIAL_TRAP_INTERPRETATION,
            trap_type=trap_type,
            prompt=prompt,
            ground_truth=f"{derived:.2f}",
            answer_type=AnswerType.FLOAT,
            scoring_format=ScoringFormat.NUMERIC_TOLERANCE,
            tolerance=tol,
            unit=gauge.unit,
            evidence=GroundTruthEvidence(
                source_element_ids=[gauge.id],
                calculation_method="angle_to_value_adversarial",
                intermediate_values={
                    "needle_angle_deg": gauge.needle_angle_deg,
                    "distractor_angle_deg": gauge.distractor_angle_deg,
                    "is_reversed": gauge.is_reversed,
                    "derived_value": derived,
                },
            ),
        )

    def generate_questions(
        self,
        scene: PanelSceneGraph,
        categories: Optional[list[QuestionCategory]] = None,
    ) -> list[QuestionTask]:
        """Generate all valid, unambiguous QuestionTasks for a given PanelSceneGraph."""
        rng = DeterministicRNG(scene.seed).spawn("questions")
        builders = {
            QuestionCategory.NUMERIC_GAUGE_READING: self._make_numeric_reading,
            QuestionCategory.TICK_MARK_INTERPRETATION: self._make_tick_interpretation,
            QuestionCategory.UNIT_IDENTIFICATION: self._make_unit_identification,
            QuestionCategory.WARNING_INDICATOR_DETECTION: self._make_warning_detection,
            QuestionCategory.SPATIAL_RELATIONSHIP: self._make_spatial_relationship,
            QuestionCategory.MULTIPLE_GAUGE_COMPARISON: self._make_multiple_gauge_comparison,
            QuestionCategory.THRESHOLD_SAFETY_ZONE: self._make_threshold_safety_zone,
            QuestionCategory.ADVERSARIAL_TRAP_INTERPRETATION: self._make_adversarial_trap,
        }
        target_cats = categories if categories is not None else list(builders.keys())
        tasks: list[QuestionTask] = []
        for idx, cat in enumerate(target_cats, start=1):
            q = builders[cat](scene, rng.spawn(cat.value), idx)
            if q is not None:
                tasks.append(q)
        return tasks

    def generate_for_minimal_pair(
        self,
        base_scene: PanelSceneGraph,
        perturbed_scene: PanelSceneGraph,
        target_gauge_index: int = 0,
        question_category: QuestionCategory = QuestionCategory.THRESHOLD_SAFETY_ZONE,
    ) -> tuple[QuestionTask, QuestionTask]:
        """Generate aligned minimal-pair QuestionTasks with identical prompts and different GT."""
        g_base = base_scene.gauges[target_gauge_index]
        g_pert = perturbed_scene.gauges[target_gauge_index]

        val_base = self._verify_gauge_value(g_base)
        val_pert = self._verify_gauge_value(g_pert)

        if question_category == QuestionCategory.NUMERIC_GAUGE_READING:
            prompt = TEMPLATES[QuestionCategory.NUMERIC_GAUGE_READING][0].format(label=g_base.label)
            tol = compute_gauge_tolerance(g_base)
            q_base = QuestionTask(
                task_id=f"{base_scene.task_id}_mp_num_q1",
                scene_task_id=base_scene.task_id,
                batch_id=base_scene.batch_id,
                seed=base_scene.seed,
                difficulty=base_scene.difficulty,
                category=QuestionCategory.NUMERIC_GAUGE_READING,
                minimal_pair_group_id=base_scene.minimal_pair_group_id,
                minimal_pair_variant="base",
                prompt=prompt,
                ground_truth=f"{val_base:.2f}",
                answer_type=AnswerType.FLOAT,
                scoring_format=ScoringFormat.NUMERIC_TOLERANCE,
                tolerance=tol,
                unit=g_base.unit,
                evidence=GroundTruthEvidence(
                    source_element_ids=[g_base.id],
                    calculation_method="minimal_pair_angle_to_value",
                    intermediate_values={"needle_angle_deg": g_base.needle_angle_deg, "derived_value": val_base},
                ),
            )
            q_pert = QuestionTask(
                task_id=f"{perturbed_scene.task_id}_mp_num_q1",
                scene_task_id=perturbed_scene.task_id,
                batch_id=perturbed_scene.batch_id,
                seed=perturbed_scene.seed,
                difficulty=perturbed_scene.difficulty,
                category=QuestionCategory.NUMERIC_GAUGE_READING,
                minimal_pair_group_id=perturbed_scene.minimal_pair_group_id,
                minimal_pair_variant="perturbed",
                prompt=prompt,
                ground_truth=f"{val_pert:.2f}",
                answer_type=AnswerType.FLOAT,
                scoring_format=ScoringFormat.NUMERIC_TOLERANCE,
                tolerance=tol,
                unit=g_pert.unit,
                evidence=GroundTruthEvidence(
                    source_element_ids=[g_pert.id],
                    calculation_method="minimal_pair_angle_to_value",
                    intermediate_values={"needle_angle_deg": g_pert.needle_angle_deg, "derived_value": val_pert},
                ),
            )
            return q_base, q_pert

        zone_base = classify_zone_from_value(val_base, g_base)
        zone_pert = classify_zone_from_value(val_pert, g_pert)
        prompt = TEMPLATES[QuestionCategory.THRESHOLD_SAFETY_ZONE][0].format(label=g_base.label)
        q_base = QuestionTask(
            task_id=f"{base_scene.task_id}_mp_q1",
            scene_task_id=base_scene.task_id,
            batch_id=base_scene.batch_id,
            seed=base_scene.seed,
            difficulty=base_scene.difficulty,
            category=QuestionCategory.THRESHOLD_SAFETY_ZONE,
            minimal_pair_group_id=base_scene.minimal_pair_group_id,
            minimal_pair_variant="base",
            prompt=prompt,
            ground_truth=zone_base,
            answer_type=AnswerType.CATEGORICAL,
            scoring_format=ScoringFormat.CASE_INSENSITIVE_EXACT,
            evidence=GroundTruthEvidence(
                source_element_ids=[g_base.id],
                calculation_method="minimal_pair_zone_lookup",
                intermediate_values={"derived_value": val_base, "active_zone": zone_base},
            ),
        )
        q_pert = QuestionTask(
            task_id=f"{perturbed_scene.task_id}_mp_q1",
            scene_task_id=perturbed_scene.task_id,
            batch_id=perturbed_scene.batch_id,
            seed=perturbed_scene.seed,
            difficulty=perturbed_scene.difficulty,
            category=QuestionCategory.THRESHOLD_SAFETY_ZONE,
            minimal_pair_group_id=perturbed_scene.minimal_pair_group_id,
            minimal_pair_variant="perturbed",
            prompt=prompt,
            ground_truth=zone_pert,
            answer_type=AnswerType.CATEGORICAL,
            scoring_format=ScoringFormat.CASE_INSENSITIVE_EXACT,
            evidence=GroundTruthEvidence(
                source_element_ids=[g_pert.id],
                calculation_method="minimal_pair_zone_lookup",
                intermediate_values={"derived_value": val_pert, "active_zone": zone_pert},
            ),
        )
        return q_base, q_pert
