"""Reusable Pillow, NumPy, and OpenCV drawing primitives for industrial panels."""

import math
from pathlib import Path
from typing import Optional
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from src.core.rng import DeterministicRNG
from src.core.schemas import (
    AnalogGaugeSpec,
    DigitalDisplaySpec,
    DistortionSpec,
    LEDState,
    StatusLEDSpec,
    WarningIndicatorSpec,
)

# Standard TrueType font candidates across Windows and Linux
_SANS_CANDIDATES = [
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]
_BOLD_CANDIDATES = [
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]
_MONO_CANDIDATES = [
    "C:/Windows/Fonts/consola.ttf",
    "C:/Windows/Fonts/lucon.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
]


def resolve_font_path(candidates: list[str]) -> Optional[str]:
    for path in candidates:
        if Path(path).exists():
            return path
    return None


def load_font(size: int, style: str = "sans") -> tuple[ImageFont.FreeTypeFont | ImageFont.ImageFont, str]:
    if style == "bold":
        candidates = _BOLD_CANDIDATES + _SANS_CANDIDATES
    elif style == "mono":
        candidates = _MONO_CANDIDATES + _BOLD_CANDIDATES
    else:
        candidates = _SANS_CANDIDATES

    path = resolve_font_path(candidates)
    if path is not None:
        return ImageFont.truetype(path, size=size), Path(path).name
    return ImageFont.load_default(), "PIL_default"


def value_to_angle_deg(
    value: float,
    min_val: float,
    max_val: float,
    start_angle_deg: float = 135.0,
    sweep_angle_deg: float = 270.0,
    is_reversed: bool = False,
) -> float:
    """Map a numeric gauge value to screen-coordinate angle in degrees.

    0 deg = +X (3 o'clock), 90 deg = +Y (6 o'clock), increasing clockwise.
    """
    span = max_val - min_val
    if span <= 0:
        raise ValueError("max_val must be greater than min_val")
    fraction = (value - min_val) / span
    if is_reversed:
        return (start_angle_deg + sweep_angle_deg) - fraction * sweep_angle_deg
    return start_angle_deg + fraction * sweep_angle_deg


def _polar_point(cx: float, cy: float, radius: float, angle_deg: float) -> tuple[float, float]:
    rad = math.radians(angle_deg)
    return cx + radius * math.cos(rad), cy + radius * math.sin(rad)


def _draw_centered_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    font: ImageFont.ImageFont,
    fill: tuple[int, int, int],
) -> None:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text((xy[0] - tw / 2, xy[1] - th / 2 - bbox[1] * 0.5), text, font=font, fill=fill)


def draw_panel_chassis(
    width: int,
    height: int,
    title: str,
    font_bold: ImageFont.ImageFont,
) -> Image.Image:
    """Create the dark metallic industrial panel background with header bar and corner bolts."""
    img = Image.new("RGB", (width, height), (28, 33, 40))
    draw = ImageDraw.Draw(img)

    # Outer recessed frame
    draw.rectangle([10, 10, width - 11, height - 11], outline=(70, 78, 90), width=3)
    draw.rectangle([16, 16, width - 17, height - 17], fill=(34, 40, 48), outline=(52, 60, 70), width=1)

    # Header plate
    draw.rectangle([20, 20, width - 21, 66], fill=(22, 27, 34), outline=(65, 75, 88), width=1)
    _draw_centered_text(draw, (width / 2, 43), title, font_bold, (220, 228, 238))

    # Corner hex bolts
    for bx, by in [(32, 32), (width - 33, 32), (32, height - 33), (width - 33, height - 33)]:
        draw.ellipse([bx - 7, by - 7, bx + 7, by + 7], fill=(95, 104, 118), outline=(45, 50, 58), width=1)
        draw.line([bx - 4, by, bx + 4, by], fill=(45, 50, 58), width=2)

    return img


def _convert_unit(val: float, src: str, dst: str) -> float:
    pair = (src, dst)
    if pair == ("PSI", "bar"):
        return val * 0.0689476
    if pair == ("PSI", "kPa"):
        return val * 6.89476
    if pair == ("bar", "PSI"):
        return val * 14.5038
    if pair == ("kPa", "bar"):
        return val * 0.01
    if pair == ("°C", "°F"):
        return val * 9.0 / 5.0 + 32.0
    if pair == ("°C", "K"):
        return val + 273.15
    if pair == ("°F", "°C"):
        return (val - 32.0) * 5.0 / 9.0
    return val


def draw_analog_gauge(draw: ImageDraw.ImageDraw, spec: AnalogGaugeSpec) -> None:
    """Render an industrial analog dial gauge matching `spec`."""
    cx, cy = spec.center
    r = spec.radius

    font_tick, _ = load_font(max(11, int(r * 0.12)), style="bold")
    font_sub_tick, _ = load_font(max(9, int(r * 0.085)), style="sans")
    font_label, _ = load_font(max(13, int(r * 0.13)), style="bold")
    font_unit, _ = load_font(max(11, int(r * 0.11)), style="sans")

    # Outer metallic bezel
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(82, 90, 102), outline=(130, 140, 154), width=3)
    inner_r = int(r * 0.90)
    draw.ellipse([cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r], fill=(244, 246, 248), outline=(40, 45, 52), width=2)

    # Safety zone arcs
    arc_r = int(r * 0.82)
    arc_bbox = [cx - arc_r, cy - arc_r, cx + arc_r, cy + arc_r]
    arc_width = max(6, int(r * 0.08))
    for zone in spec.safety_zones:
        a1 = value_to_angle_deg(
            zone.min_val, spec.min_val, spec.max_val,
            spec.start_angle_deg, spec.sweep_angle_deg, spec.is_reversed
        )
        a2 = value_to_angle_deg(
            zone.max_val, spec.min_val, spec.max_val,
            spec.start_angle_deg, spec.sweep_angle_deg, spec.is_reversed
        )
        start_a, end_a = (min(a1, a2), max(a1, a2))
        draw.arc(arc_bbox, start=start_a, end=end_a, fill=zone.rgb, width=arc_width)

    # Major and minor ticks
    total_range = spec.max_val - spec.min_val
    num_major = max(1, int(round(total_range / spec.major_tick_step)))
    tick_outer = int(r * 0.85)
    major_inner = int(r * 0.70)
    minor_inner = int(r * 0.77)
    label_r = int(r * 0.56)

    for i in range(num_major + 1):
        val = spec.min_val + i * spec.major_tick_step
        if val > spec.max_val + 1e-6:
            break
        ang = value_to_angle_deg(
            val, spec.min_val, spec.max_val,
            spec.start_angle_deg, spec.sweep_angle_deg, spec.is_reversed
        )
        p1 = _polar_point(cx, cy, major_inner, ang)
        p2 = _polar_point(cx, cy, tick_outer, ang)
        draw.line([p1, p2], fill=(25, 28, 34), width=max(2, int(r * 0.022)))

        # Tick label
        lp = _polar_point(cx, cy, label_r, ang)
        txt = f"{int(round(val))}" if abs(val - round(val)) < 1e-6 else f"{val:.1f}"
        _draw_centered_text(draw, lp, txt, font_tick, (20, 24, 30))

        # Minor ticks between this major tick and the next
        if i < num_major and spec.minor_tick_divisions > 1:
            for m in range(1, spec.minor_tick_divisions):
                m_val = val + (m / spec.minor_tick_divisions) * spec.major_tick_step
                if m_val >= spec.max_val - 1e-6:
                    break
                m_ang = value_to_angle_deg(
                    m_val, spec.min_val, spec.max_val,
                    spec.start_angle_deg, spec.sweep_angle_deg, spec.is_reversed
                )
                mp1 = _polar_point(cx, cy, minor_inner, m_ang)
                mp2 = _polar_point(cx, cy, tick_outer, m_ang)
                draw.line([mp1, mp2], fill=(60, 66, 75), width=max(1, int(r * 0.012)))

    # Optional secondary concentric unit ring (dual-unit trap)
    if spec.secondary_unit:
        sec_arc_r = int(r * 0.44)
        sec_bbox = [cx - sec_arc_r, cy - sec_arc_r, cx + sec_arc_r, cy + sec_arc_r]
        draw.arc(
            sec_bbox,
            start=spec.start_angle_deg,
            end=spec.start_angle_deg + spec.sweep_angle_deg,
            fill=(55, 105, 175),
            width=2,
        )
        for i in range(num_major + 1):
            val = spec.min_val + i * spec.major_tick_step
            if val > spec.max_val + 1e-6:
                break
            ang = value_to_angle_deg(
                val, spec.min_val, spec.max_val,
                spec.start_angle_deg, spec.sweep_angle_deg, spec.is_reversed
            )
            sp1 = _polar_point(cx, cy, int(r * 0.40), ang)
            sp2 = _polar_point(cx, cy, int(r * 0.45), ang)
            draw.line([sp1, sp2], fill=(55, 105, 175), width=1)
            sec_val = _convert_unit(val, spec.unit, spec.secondary_unit)
            slp = _polar_point(cx, cy, int(r * 0.32), ang)
            stxt = f"{sec_val:.1f}" if abs(sec_val) < 20 else f"{int(round(sec_val))}"
            _draw_centered_text(draw, slp, stxt, font_sub_tick, (45, 95, 165))

        _draw_centered_text(draw, (cx, cy + int(r * 0.25)), spec.unit, font_unit, (35, 42, 52))
        _draw_centered_text(draw, (cx, cy + int(r * 0.40)), f"[{spec.secondary_unit}]", font_sub_tick, (45, 95, 165))
    else:
        _draw_centered_text(draw, (cx, cy + int(r * 0.34)), spec.unit, font_unit, (55, 62, 72))

    # Optional distractor needle (drawn before primary needle)
    if spec.distractor_angle_deg is not None:
        d_tip = _polar_point(cx, cy, int(r * 0.64), spec.distractor_angle_deg)
        d_tail = _polar_point(cx, cy, int(r * 0.14), spec.distractor_angle_deg + 180.0)
        draw.line([d_tail, d_tip], fill=(45, 110, 200), width=max(2, int(r * 0.025)))

    # Primary needle
    n_tip = _polar_point(cx, cy, int(r * 0.74), spec.needle_angle_deg)
    n_tail = _polar_point(cx, cy, int(r * 0.18), spec.needle_angle_deg + 180.0)
    n_left = _polar_point(cx, cy, max(3, int(r * 0.035)), spec.needle_angle_deg - 90.0)
    n_right = _polar_point(cx, cy, max(3, int(r * 0.035)), spec.needle_angle_deg + 90.0)
    draw.polygon([n_tip, n_left, n_tail, n_right], fill=(215, 38, 38), outline=(140, 18, 18))

    # Center hub cap
    hub_r = max(6, int(r * 0.08))
    draw.ellipse([cx - hub_r, cy - hub_r, cx + hub_r, cy + hub_r], fill=(45, 50, 58), outline=(180, 188, 198), width=2)

    # Label plate below gauge
    plate_y1 = cy + r + 8
    plate_y2 = plate_y1 + 26
    draw.rectangle([cx - r + 10, plate_y1, cx + r - 10, plate_y2], fill=(20, 24, 30), outline=(80, 90, 104), width=1)
    _draw_centered_text(draw, (cx, (plate_y1 + plate_y2) / 2), spec.label, font_label, (230, 236, 244))


def draw_digital_display(draw: ImageDraw.ImageDraw, spec: DigitalDisplaySpec) -> None:
    """Render a recessed digital LCD/LED numeric readout."""
    b = spec.bbox
    font_label, _ = load_font(13, style="bold")
    font_val, _ = load_font(28, style="mono")
    font_unit, _ = load_font(14, style="bold")

    draw.rectangle([b.x1, b.y1, b.x2, b.y2], fill=(16, 22, 20), outline=(92, 102, 116), width=2)
    draw.rectangle([b.x1 + 4, b.y1 + 4, b.x2 - 4, b.y1 + 26], fill=(28, 34, 42))
    _draw_centered_text(draw, ((b.x1 + b.x2) / 2, b.y1 + 15), spec.label, font_label, (205, 214, 226))

    readout = f"{spec.formatted_value}"
    _draw_centered_text(draw, ((b.x1 + b.x2) / 2 - 18, (b.y1 + 26 + b.y2) / 2), readout, font_val, (65, 235, 130))
    _draw_centered_text(draw, (b.x2 - 28, (b.y1 + 26 + b.y2) / 2 + 4), spec.unit, font_unit, (140, 210, 165))


def draw_status_led(draw: ImageDraw.ImageDraw, spec: StatusLEDSpec) -> None:
    """Render a circular status indicator LED with label."""
    cx, cy = spec.center
    r = spec.radius
    font_label, _ = load_font(12, style="bold")

    draw.ellipse([cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3], fill=(75, 82, 92), outline=(125, 135, 148), width=2)
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=spec.rgb, outline=(30, 34, 40), width=1)
    if spec.state != LEDState.OFF:
        # Subtle specular highlight
        hr = max(2, r // 3)
        draw.ellipse([cx - r // 2, cy - r // 2, cx - r // 2 + hr, cy - r // 2 + hr], fill=(255, 255, 255))

    _draw_centered_text(draw, (cx, cy + r + 14), spec.label, font_label, (218, 226, 236))


def draw_warning_indicator(draw: ImageDraw.ImageDraw, spec: WarningIndicatorSpec) -> None:
    """Render a rectangular annunciator warning tile."""
    b = spec.bbox
    font_text, _ = load_font(14, style="bold")

    if spec.active:
        if spec.severity == "critical":
            bg, fg, border = (210, 42, 42), (255, 255, 255), (255, 140, 140)
        else:
            bg, fg, border = (232, 168, 32), (20, 22, 26), (255, 220, 120)
    else:
        bg, fg, border = (44, 50, 58), (110, 118, 128), (68, 76, 86)

    draw.rectangle([b.x1, b.y1, b.x2, b.y2], fill=bg, outline=border, width=2)
    _draw_centered_text(draw, ((b.x1 + b.x2) / 2, (b.y1 + b.y2) / 2), spec.text, font_text, fg)


def apply_distortions(
    image: Image.Image,
    distortion: DistortionSpec,
    rng: DeterministicRNG,
) -> tuple[Image.Image, DistortionSpec]:
    """Apply controlled lighting, glare, noise, and perspective distortions using OpenCV/NumPy."""
    arr = np.array(image, dtype=np.float32)

    # Brightness and contrast
    if distortion.contrast_factor != 1.0 or distortion.brightness_delta != 0.0:
        arr = (arr - 127.5) * distortion.contrast_factor + 127.5 + distortion.brightness_delta

    # Radial glare overlay
    if distortion.glare_center is not None and distortion.glare_intensity > 0.0:
        h, w = arr.shape[:2]
        gx, gy = distortion.glare_center
        yy, xx = np.mgrid[0:h, 0:w]
        dist = np.sqrt((xx - gx) ** 2 + (yy - gy) ** 2)
        sigma = max(w, h) * 0.22
        glare = np.exp(-(dist ** 2) / (2.0 * sigma ** 2)) * (255.0 * distortion.glare_intensity)
        arr = arr + glare[:, :, None]

    # Seeded Gaussian sensor noise
    if distortion.gaussian_noise_std > 0.0:
        noise = rng.np_rng.normal(0.0, distortion.gaussian_noise_std, size=arr.shape)
        arr = arr + noise

    arr = np.clip(arr, 0, 255).astype(np.uint8)

    # Mild perspective warp (if matrix provided)
    if distortion.perspective_matrix is not None:
        h, w = arr.shape[:2]
        mat = np.array(distortion.perspective_matrix, dtype=np.float32)
        arr = cv2.warpPerspective(
            arr,
            mat,
            (w, h),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(22, 26, 32),
        )

    return Image.fromarray(arr, mode="RGB"), distortion
