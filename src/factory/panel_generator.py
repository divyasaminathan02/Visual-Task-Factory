"""Deterministic Industrial Instrument & Telemetry Panel Generator."""

from typing import Optional
import numpy as np
from PIL import Image, ImageDraw

from src.core.rng import DeterministicRNG
from src.core.schemas import (
    AnalogGaugeSpec,
    BoundingBox,
    DigitalDisplaySpec,
    DifficultyLevel,
    DistortionSpec,
    GaugeKind,
    LEDState,
    PanelConfig,
    PanelSceneGraph,
    SafetyZone,
    StatusLEDSpec,
    TrapType,
    WarningIndicatorSpec,
)
from src.factory.base import BaseSceneGenerator
from src.factory.primitives import (
    apply_distortions,
    draw_analog_gauge,
    draw_digital_display,
    draw_panel_chassis,
    draw_status_led,
    draw_warning_indicator,
    load_font,
    value_to_angle_deg,
)

_PRESSURE_CATALOG = [
    ("MAIN BOILER PRESSURE", "PSI", "bar", 0.0, 200.0, 40.0),
    ("FEEDWATER LINE P1", "PSI", "kPa", 0.0, 150.0, 30.0),
    ("TURBINE INLET P2", "bar", "PSI", 0.0, 100.0, 20.0),
    ("HYDRAULIC MANIFOLD", "kPa", "bar", 100.0, 600.0, 100.0),
    ("CONDENSER VACUUM", "PSI", None, -30.0, 30.0, 10.0),
]

_TEMP_CATALOG = [
    ("CORE COOLANT TEMP", "°C", "°F", 0.0, 120.0, 20.0),
    ("EXHAUST GAS TEMP", "°C", "K", 100.0, 700.0, 100.0),
    ("BEARING OIL TEMP", "°F", "°C", 50.0, 250.0, 50.0),
    ("REACTOR JACKET T4", "°C", None, 20.0, 140.0, 20.0),
]

_LED_LABELS = ["PUMP A", "VALVE V1", "COOLANT", "BYPASS", "AUX PWR", "INTERLOCK"]
_WARNING_TEXTS = [
    ("OVERPRESSURE", "critical"),
    ("HIGH TEMP", "critical"),
    ("LOW FLOW", "warning"),
    ("VALVE FAULT", "warning"),
]

_LED_RGB = {
    LEDState.GREEN: (48, 215, 92),
    LEDState.AMBER: (245, 178, 36),
    LEDState.RED: (230, 48, 48),
    LEDState.OFF: (58, 64, 72),
}


def _build_safety_zones(min_val: float, max_val: float) -> list[SafetyZone]:
    span = max_val - min_val
    return [
        SafetyZone(
            label="safe",
            min_val=round(min_val, 3),
            max_val=round(min_val + 0.60 * span, 3),
            color_name="green",
            rgb=(46, 175, 80),
        ),
        SafetyZone(
            label="caution",
            min_val=round(min_val + 0.60 * span, 3),
            max_val=round(min_val + 0.85 * span, 3),
            color_name="amber",
            rgb=(235, 165, 30),
        ),
        SafetyZone(
            label="danger",
            min_val=round(min_val + 0.85 * span, 3),
            max_val=round(max_val, 3),
            color_name="red",
            rgb=(215, 45, 45),
        ),
    ]


def _classify_zone(value: float, zones: list[SafetyZone]) -> str:
    for z in zones:
        if z.min_val <= value <= z.max_val:
            return z.label
    return zones[-1].label


def _compute_perspective_matrix(
    width: int, height: int, rng: DeterministicRNG, strength: float = 0.025
) -> list[list[float]]:
    src = np.float32([[0, 0], [width, 0], [width, height], [0, height]])
    dx = width * strength
    dy = height * strength
    dst = np.float32([
        [rng.uniform(0, dx), rng.uniform(0, dy)],
        [width - rng.uniform(0, dx), rng.uniform(0, dy)],
        [width - rng.uniform(0, dx), height - rng.uniform(0, dy)],
        [rng.uniform(0, dx), height - rng.uniform(0, dy)],
    ])
    mat = cv2_get_perspective(src, dst)
    return [[float(v) for v in row] for row in mat]


def cv2_get_perspective(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    import cv2
    return cv2.getPerspectiveTransform(src, dst)


class IndustrialPanelGenerator(BaseSceneGenerator):
    """Generates deterministic synthetic industrial instrument & telemetry panels."""

    domain_name: str = "industrial_panel"

    def _resolve_traps(self, config: PanelConfig, rng: DeterministicRNG) -> list[TrapType]:
        if config.traps:
            return list(dict.fromkeys(config.traps))
        if config.difficulty == DifficultyLevel.EASY:
            return [TrapType.NONE]
        if config.difficulty == DifficultyLevel.MEDIUM:
            return [TrapType.NONE]
        if config.difficulty == DifficultyLevel.HARD:
            pool = [TrapType.CLOSELY_SPACED_TICKS, TrapType.SIMILAR_GAUGES, TrapType.DUAL_UNIT_SCALE]
            return [rng.choice(pool)]
        # ADVERSARIAL
        return [
            TrapType.REVERSED_SCALE,
            TrapType.DISTRACTOR_NEEDLE,
            TrapType.PERSPECTIVE_GLARE,
        ]

    def _build_scene_graph(self, config: PanelConfig, task_id: str) -> PanelSceneGraph:
        rng = DeterministicRNG(config.seed)
        traps = self._resolve_traps(config, rng)
        w, h = config.width, config.height
        _, font_name = load_font(16, style="bold")

        # Determine element counts by difficulty
        if config.difficulty == DifficultyLevel.EASY:
            n_gauges, n_displays, n_leds, n_warnings = 2, 1, 2, 2
        elif config.difficulty == DifficultyLevel.MEDIUM:
            n_gauges, n_displays, n_leds, n_warnings = 3, 2, 3, 3
        else:
            n_gauges, n_displays, n_leds, n_warnings = 4, 2, 4, 4

        # Build Analog Gauges
        gauges: list[AnalogGaugeSpec] = []
        gauge_y = 240 if n_gauges <= 3 else 210
        gauge_r = {2: 135, 3: 115, 4: 96}[n_gauges]
        margin_x = 80 if n_gauges == 2 else (60 if n_gauges == 3 else 48)
        usable_w = w - 2 * margin_x
        step_x = usable_w / n_gauges

        similar_mode = TrapType.SIMILAR_GAUGES in traps
        pressure_pool = rng.shuffle(_PRESSURE_CATALOG)
        temp_pool = rng.shuffle(_TEMP_CATALOG)

        for idx in range(n_gauges):
            cx = int(margin_x + step_x * (idx + 0.5))
            cy = gauge_y
            is_pressure = (idx % 2 == 0) if not similar_mode else True
            kind = GaugeKind.PRESSURE if is_pressure else GaugeKind.TEMPERATURE

            if similar_mode:
                base_label, unit, sec_unit, min_v, max_v, major_step = pressure_pool[0]
                label = f"{base_label} #{idx + 1}"
            else:
                pool = pressure_pool if is_pressure else temp_pool
                label, unit, sec_unit, min_v, max_v, major_step = pool[idx % len(pool)]

            minor_divs = 10 if TrapType.CLOSELY_SPACED_TICKS in traps else 4
            is_reversed = (TrapType.REVERSED_SCALE in traps) and (idx == 0)
            secondary_unit = sec_unit if TrapType.DUAL_UNIT_SCALE in traps else None

            zones = _build_safety_zones(min_v, max_v)
            true_val = round(rng.uniform(min_v + 0.06 * (max_v - min_v), max_v - 0.06 * (max_v - min_v)), 2)
            needle_ang = value_to_angle_deg(true_val, min_v, max_v, is_reversed=is_reversed)
            active_zone = _classify_zone(true_val, zones)

            dist_val: Optional[float] = None
            dist_ang: Optional[float] = None
            if TrapType.DISTRACTOR_NEEDLE in traps and idx == 0:
                offset = 0.25 * (max_v - min_v)
                dist_val = round(true_val + offset if true_val + offset < max_v else true_val - offset, 2)
                dist_ang = value_to_angle_deg(dist_val, min_v, max_v, is_reversed=is_reversed)

            gauges.append(
                AnalogGaugeSpec(
                    id=f"gauge_{idx + 1}",
                    label=label,
                    kind=kind,
                    unit=unit,
                    secondary_unit=secondary_unit,
                    min_val=min_v,
                    max_val=max_v,
                    is_reversed=is_reversed,
                    major_tick_step=major_step,
                    minor_tick_divisions=minor_divs,
                    safety_zones=zones,
                    true_value=true_val,
                    needle_angle_deg=round(needle_ang, 4),
                    active_zone=active_zone,
                    distractor_value=dist_val,
                    distractor_angle_deg=round(dist_ang, 4) if dist_ang is not None else None,
                    center=(cx, cy),
                    radius=gauge_r,
                    bbox=BoundingBox(
                        x1=cx - gauge_r,
                        y1=cy - gauge_r,
                        x2=cx + gauge_r,
                        y2=cy + gauge_r + 36,
                    ),
                )
            )

        # Build Digital Displays (lower left/center band)
        displays: list[DigitalDisplaySpec] = []
        disp_y1 = 440
        disp_h = 84
        disp_w = 210
        disp_gap = 28
        disp_start_x = 52
        for idx in range(n_displays):
            x1 = disp_start_x + idx * (disp_w + disp_gap)
            x2 = x1 + disp_w
            val = round(rng.uniform(10.0, 995.0), 1)
            unit = "RPM" if idx == 0 else "kW"
            displays.append(
                DigitalDisplaySpec(
                    id=f"display_{idx + 1}",
                    label="TURBINE SPEED" if idx == 0 else "AUX LOAD",
                    value=val,
                    formatted_value=f"{val:5.1f}",
                    unit=unit,
                    precision=1,
                    bbox=BoundingBox(x1=x1, y1=disp_y1, x2=x2, y2=disp_y1 + disp_h),
                )
            )

        # Build Status LEDs (lower right band)
        leds: list[StatusLEDSpec] = []
        led_r = 18
        led_y = 482
        led_start_x = 560
        led_spacing = 112
        led_labels = rng.shuffle(_LED_LABELS)
        led_states = [LEDState.GREEN, LEDState.AMBER, LEDState.RED, LEDState.OFF]
        for idx in range(n_leds):
            cx = led_start_x + idx * led_spacing
            state = rng.choice(led_states)
            leds.append(
                StatusLEDSpec(
                    id=f"led_{idx + 1}",
                    label=led_labels[idx],
                    state=state,
                    center=(cx, led_y),
                    radius=led_r,
                    rgb=_LED_RGB[state],
                    bbox=BoundingBox(x1=cx - led_r - 4, y1=led_y - led_r - 4, x2=cx + led_r + 4, y2=led_y + led_r + 24),
                )
            )

        # Build Warning Indicators (bottom annunciator strip)
        warnings: list[WarningIndicatorSpec] = []
        warn_y1 = 585
        warn_h = 54
        warn_w = 205
        warn_gap = 28
        warn_total_w = n_warnings * warn_w + (n_warnings - 1) * warn_gap
        warn_start_x = (w - warn_total_w) // 2
        for idx in range(n_warnings):
            text, sev = _WARNING_TEXTS[idx % len(_WARNING_TEXTS)]
            x1 = warn_start_x + idx * (warn_w + warn_gap)
            active = bool(rng.integers(0, 2))
            warnings.append(
                WarningIndicatorSpec(
                    id=f"warning_{idx + 1}",
                    text=text,
                    active=active,
                    severity=sev,
                    bbox=BoundingBox(x1=x1, y1=warn_y1, x2=x1 + warn_w, y2=warn_y1 + warn_h),
                )
            )

        # Controlled Distortions
        distortion = DistortionSpec()
        if config.difficulty == DifficultyLevel.MEDIUM:
            distortion.gaussian_noise_std = 3.0
        elif config.difficulty == DifficultyLevel.HARD:
            distortion.gaussian_noise_std = 5.0
            distortion.contrast_factor = round(rng.uniform(0.92, 1.08), 3)
        elif config.difficulty == DifficultyLevel.ADVERSARIAL or TrapType.PERSPECTIVE_GLARE in traps:
            distortion.gaussian_noise_std = 6.5
            distortion.brightness_delta = round(rng.uniform(-10.0, 10.0), 2)
            distortion.contrast_factor = round(rng.uniform(0.88, 1.12), 3)
            distortion.glare_center = (rng.integers(w // 4, 3 * w // 4), rng.integers(h // 4, 3 * h // 4))
            distortion.glare_intensity = 0.22
            distortion.perspective_matrix = _compute_perspective_matrix(w, h, rng, strength=0.025)

        return PanelSceneGraph(
            task_id=task_id,
            seed=config.seed,
            difficulty=config.difficulty,
            traps=traps,
            image_width=w,
            image_height=h,
            font_used=font_name,
            panel_title=f"UNIT-{rng.integers(1, 9)} TELEMETRY & CONTROL PANEL",
            gauges=gauges,
            displays=displays,
            leds=leds,
            warnings=warnings,
            distortion=distortion,
        )

    def render_scene(self, scene: PanelSceneGraph) -> Image.Image:
        """Render an existing `PanelSceneGraph` deterministically to a PIL Image."""
        font_bold, _ = load_font(18, style="bold")
        img = draw_panel_chassis(scene.image_width, scene.image_height, scene.panel_title, font_bold)
        draw = ImageDraw.Draw(img)

        for gauge in scene.gauges:
            draw_analog_gauge(draw, gauge)
        for disp in scene.displays:
            draw_digital_display(draw, disp)
        for led in scene.leds:
            draw_status_led(draw, led)
        for warn in scene.warnings:
            draw_warning_indicator(draw, warn)

        rng = DeterministicRNG(scene.seed).spawn("distortion")
        img, _ = apply_distortions(img, scene.distortion, rng)
        return img

    def generate(self, config: PanelConfig, task_id: str) -> tuple[Image.Image, PanelSceneGraph]:
        """Generate a panel image and its ground-truth `PanelSceneGraph`."""
        scene = self._build_scene_graph(config, task_id)
        image = self.render_scene(scene)
        return image, scene

    def generate_minimal_pair(
        self,
        config: PanelConfig,
        base_task_id: str,
        perturbed_task_id: str,
        target_gauge_index: int = 0,
    ) -> tuple[tuple[Image.Image, PanelSceneGraph], tuple[Image.Image, PanelSceneGraph]]:
        """Generate a minimal pair: identical layout/seed where only one target gauge shifts zone."""
        group_id = f"mp_{config.seed}_{target_gauge_index}"
        base_scene = self._build_scene_graph(config, base_task_id)
        base_scene.minimal_pair_group_id = group_id
        base_scene.minimal_pair_variant = "base"

        perturbed_scene = base_scene.model_copy(deep=True)
        perturbed_scene.task_id = perturbed_task_id
        perturbed_scene.minimal_pair_group_id = group_id
        perturbed_scene.minimal_pair_variant = "perturbed"

        g = perturbed_scene.gauges[target_gauge_index]
        span = g.max_val - g.min_val
        # Move value to a guaranteed different safety zone
        if g.active_zone == "safe":
            new_val = round(g.min_val + 0.90 * span, 2)  # move to danger
        else:
            new_val = round(g.min_val + 0.30 * span, 2)  # move to safe

        g.true_value = new_val
        g.needle_angle_deg = round(
            value_to_angle_deg(new_val, g.min_val, g.max_val, g.start_angle_deg, g.sweep_angle_deg, g.is_reversed),
            4,
        )
        g.active_zone = _classify_zone(new_val, g.safety_zones)

        base_img = self.render_scene(base_scene)
        perturbed_img = self.render_scene(perturbed_scene)
        return (base_img, base_scene), (perturbed_img, perturbed_scene)
