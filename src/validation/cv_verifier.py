"""OpenCV + NumPy independent pixel-level verifier for rendered industrial panels."""

import math
from pathlib import Path
from typing import Optional
import cv2
import numpy as np

from src.core.schemas import (
    AnalogGaugeSpec,
    BoundingBox,
    GaugeCVMeasurement,
    LEDCVMeasurement,
    PanelSceneGraph,
    StatusLEDSpec,
    ValidationCheck,
    ValidationConfig,
    ValidationReport,
    WarningCVMeasurement,
)
from src.factory.primitives import value_to_angle_deg
from src.factory.question_engine import angle_to_value


def _circular_angle_diff_deg(a: float, b: float) -> float:
    diff = (a - b + 180.0) % 360.0 - 180.0
    return abs(diff)


def _bbox_iou(a: BoundingBox, b: BoundingBox) -> float:
    ix1 = max(a.x1, b.x1)
    iy1 = max(a.y1, b.y1)
    ix2 = min(a.x2, b.x2)
    iy2 = min(a.y2, b.y2)
    iw = max(0, ix2 - ix1)
    ih = max(0, iy2 - iy1)
    inter = iw * ih
    if inter == 0:
        return 0.0
    area_a = max(1, a.width * a.height)
    area_b = max(1, b.width * b.height)
    return inter / float(area_a + area_b - inter)


def _detect_needle_angle_from_mask(
    mask: np.ndarray,
    cx: float,
    cy: float,
    r_min: float,
    r_max: float,
    min_pixels: int,
) -> Optional[float]:
    """Estimate needle angle in degrees [0, 360) using a radial angular histogram."""
    ys, xs = np.nonzero(mask)
    if len(xs) < min_pixels:
        return None

    dx = xs.astype(np.float64) - cx
    dy = ys.astype(np.float64) - cy
    dist = np.hypot(dx, dy)
    keep = (dist >= r_min) & (dist <= r_max)
    if int(np.count_nonzero(keep)) < min_pixels:
        return None

    dx = dx[keep]
    dy = dy[keep]
    angles = np.degrees(np.arctan2(dy, dx)) % 360.0

    hist, _ = np.histogram(angles, bins=360, range=(0.0, 360.0))
    # Circular smoothing with 7-degree box kernel
    kernel = np.ones(7, dtype=np.float64)
    padded = np.concatenate([hist[-3:], hist, hist[:3]])
    smoothed = np.convolve(padded, kernel, mode="valid")
    peak_deg = float(np.argmax(smoothed))

    # Circular mean of pixels within +-10 deg of peak
    diffs = np.abs((angles - peak_deg + 180.0) % 360.0 - 180.0)
    inliers = angles[diffs <= 10.0]
    if len(inliers) == 0:
        return peak_deg
    rad = np.radians(inliers)
    mean_ang = math.degrees(math.atan2(float(np.mean(np.sin(rad))), float(np.mean(np.cos(rad))))) % 360.0
    return round(mean_ang, 3)


def _classify_led_hsv(h: float, s: float, v: float) -> str:
    if s < 65.0 and v < 175.0:
        return "off"
    if s >= 65.0 and v >= 65.0:
        if h <= 12.0 or h >= 165.0:
            return "red"
        if 13.0 <= h <= 36.0:
            return "amber"
        if 37.0 <= h <= 92.0:
            return "green"
    return "unknown"


class VisualValidator:
    """Independently inspects rendered PNG pixels against `PanelSceneGraph` metadata."""

    def __init__(self, config: Optional[ValidationConfig] = None) -> None:
        self.config = config or ValidationConfig()

    def _check_geometry_and_collisions(
        self, scene: PanelSceneGraph, img_w: int, img_h: int
    ) -> tuple[float, list[ValidationCheck]]:
        boxes: list[BoundingBox] = (
            [g.bbox for g in scene.gauges]
            + [d.bbox for d in scene.displays]
            + [l.bbox for l in scene.leds]
            + [w.bbox for w in scene.warnings]
        )
        in_bounds = all(
            0 <= b.x1 < b.x2 <= img_w and 0 <= b.y1 < b.y2 <= img_h for b in boxes
        )
        max_iou = 0.0
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                max_iou = max(max_iou, _bbox_iou(boxes[i], boxes[j]))

        bounds_check = ValidationCheck(
            name="image_bounds",
            passed=in_bounds,
            measured=f"{img_w}x{img_h}",
            expected=f"{scene.image_width}x{scene.image_height}",
            details="All element bounding boxes within image dimensions"
            if in_bounds
            else "One or more bounding boxes exceed image boundaries",
        )
        collision_check = ValidationCheck(
            name="bbox_collision",
            passed=max_iou <= self.config.max_allowed_bbox_iou,
            measured=round(max_iou, 4),
            expected=f"<= {self.config.max_allowed_bbox_iou}",
            threshold=f"IoU <= {self.config.max_allowed_bbox_iou}",
            details="No harmful bounding-box overlap detected"
            if max_iou <= self.config.max_allowed_bbox_iou
            else f"Max pairwise IoU {max_iou:.4f} exceeds allowed threshold",
        )
        return round(max_iou, 4), [bounds_check, collision_check]

    def _measure_gauge(self, img_bgr: np.ndarray, gauge: AnalogGaugeSpec) -> GaugeCVMeasurement:
        cx, cy = gauge.center
        r = gauge.radius
        h_img, w_img = img_bgr.shape[:2]
        x1 = max(0, cx - r)
        y1 = max(0, cy - r)
        x2 = min(w_img, cx + r)
        y2 = min(h_img, cy + r)

        roi = img_bgr[y1:y2, x1:x2]
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        h_ch, s_ch, v_ch = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]

        local_cx = float(cx - x1)
        local_cy = float(cy - y1)

        # Primary red needle mask (calibrated for glare/noise)
        red_mask = ((h_ch <= 13) | (h_ch >= 165)) & (s_ch >= 75) & (v_ch >= 60)
        det_ang = _detect_needle_angle_from_mask(
            red_mask,
            local_cx,
            local_cy,
            r_min=0.30 * r,
            r_max=0.71 * r,
            min_pixels=self.config.min_needle_pixels,
        )

        ang_err: Optional[float] = None
        cv_val: Optional[float] = None
        val_err: Optional[float] = None
        primary_ok = False

        if det_ang is not None:
            ang_err = round(_circular_angle_diff_deg(det_ang, gauge.needle_angle_deg), 3)
            # Unwrap detected angle into gauge sweep range [start, start + sweep]
            unwrapped = det_ang
            if unwrapped < gauge.start_angle_deg - 20.0:
                unwrapped += 360.0
            cv_val = round(
                angle_to_value(
                    unwrapped,
                    gauge.min_val,
                    gauge.max_val,
                    gauge.start_angle_deg,
                    gauge.sweep_angle_deg,
                    gauge.is_reversed,
                ),
                3,
            )
            val_err = round(abs(cv_val - gauge.true_value), 3)
            primary_ok = ang_err <= self.config.max_needle_angle_error_deg

        # Optional distractor blue needle verification
        dist_det: Optional[float] = None
        dist_err: Optional[float] = None
        dist_ok = True
        if gauge.distractor_angle_deg is not None:
            blue_mask = (h_ch >= 92) & (h_ch <= 135) & (s_ch >= 65) & (v_ch >= 55)
            dist_det = _detect_needle_angle_from_mask(
                blue_mask,
                local_cx,
                local_cy,
                r_min=0.28 * r,
                r_max=0.63 * r,
                min_pixels=max(8, self.config.min_needle_pixels // 2),
            )
            if dist_det is None:
                dist_ok = False
            else:
                dist_err = round(_circular_angle_diff_deg(dist_det, gauge.distractor_angle_deg), 3)
                dist_ok = dist_err <= self.config.max_distractor_angle_error_deg

        return GaugeCVMeasurement(
            gauge_id=gauge.id,
            detected_angle_deg=det_ang,
            expected_angle_deg=gauge.needle_angle_deg,
            angle_error_deg=ang_err,
            cv_measured_value=cv_val,
            expected_value=gauge.true_value,
            value_error=val_err,
            distractor_detected_angle_deg=dist_det,
            distractor_expected_angle_deg=gauge.distractor_angle_deg,
            distractor_angle_error_deg=dist_err,
            safety_zones_verified=self._verify_safety_zone_arcs(hsv, local_cx, local_cy, r, gauge),
            major_ticks_detected=self._count_major_ticks(roi, local_cx, local_cy, r, gauge),
            passed=primary_ok and dist_ok,
        )

    @staticmethod
    def _verify_safety_zone_arcs(
        hsv: np.ndarray, local_cx: float, local_cy: float, r: int, gauge: AnalogGaugeSpec
    ) -> bool:
        """Sample rendered safety-zone arc pixels in HSV at radial center of arc (~0.785*r)."""
        if not gauge.safety_zones:
            return True
        arc_r = 0.785 * r
        h_roi, w_roi = hsv.shape[:2]
        for z in gauge.safety_zones:
            mid_val = 0.5 * (z.min_val + z.max_val)
            mid_ang = value_to_angle_deg(
                mid_val, gauge.min_val, gauge.max_val,
                gauge.start_angle_deg, gauge.sweep_angle_deg, gauge.is_reversed
            )
            # Sample +-4 deg around midpoint to avoid tick mark occlusion
            samples = []
            for delta in (-4.0, 0.0, 4.0):
                rad = math.radians(mid_ang + delta)
                px = int(round(local_cx + arc_r * math.cos(rad)))
                py = int(round(local_cy + arc_r * math.sin(rad)))
                if 0 <= px < w_roi and 0 <= py < h_roi:
                    samples.append(hsv[py, px])
            if not samples:
                return False
            med_h = float(np.median([s[0] for s in samples]))
            med_s = float(np.median([s[1] for s in samples]))
            if med_s < 60.0:
                return False
            if z.color_name == "green" and not (35.0 <= med_h <= 95.0):
                return False
            if z.color_name == "amber" and not (12.0 <= med_h <= 38.0):
                return False
            if z.color_name == "red" and not (med_h <= 14.0 or med_h >= 164.0):
                return False
        return True

    @staticmethod
    def _count_major_ticks(
        roi_bgr: np.ndarray, local_cx: float, local_cy: float, r: int, gauge: AnalogGaugeSpec
    ) -> int:
        """Count dark radial major tick peaks along r=0.73*r."""
        gray = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2GRAY)
        h_roi, w_roi = gray.shape
        tick_r = 0.73 * r
        dark_angles: list[float] = []
        for deg_step in range(int(gauge.sweep_angle_deg) + 1):
            ang = gauge.start_angle_deg + deg_step
            rad = math.radians(ang)
            px = int(round(local_cx + tick_r * math.cos(rad)))
            py = int(round(local_cy + tick_r * math.sin(rad)))
            if 0 <= px < w_roi and 0 <= py < h_roi and gray[py, px] < 130:
                dark_angles.append(float(deg_step))
        if not dark_angles:
            return 0
        clusters = 1
        for i in range(1, len(dark_angles)):
            if dark_angles[i] - dark_angles[i - 1] > 4.0:
                clusters += 1
        return clusters

    def _measure_led(self, img_bgr: np.ndarray, led: StatusLEDSpec) -> LEDCVMeasurement:
        cx, cy = led.center
        r = max(4, int(led.radius * 0.65))
        h_img, w_img = img_bgr.shape[:2]
        x1, y1 = max(0, cx - r), max(0, cy - r)
        x2, y2 = min(w_img, cx + r + 1), min(h_img, cy + r + 1)

        roi = img_bgr[y1:y2, x1:x2]
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        yy, xx = np.ogrid[y1:y2, x1:x2]
        circle_mask = ((xx - cx) ** 2 + (yy - cy) ** 2) <= (r ** 2)
        pixels = hsv[circle_mask]
        med_h, med_s, med_v = [round(float(v), 2) for v in np.median(pixels, axis=0)]
        detected = _classify_led_hsv(med_h, med_s, med_v)
        return LEDCVMeasurement(
            led_id=led.id,
            detected_state=detected,
            expected_state=led.state.value,
            median_hsv=[med_h, med_s, med_v],
            passed=(detected == led.state.value),
        )

    def _measure_displays(self, img_bgr: np.ndarray, scene: PanelSceneGraph) -> list[ValidationCheck]:
        checks: list[ValidationCheck] = []
        for disp in scene.displays:
            b = disp.bbox
            roi = img_bgr[b.y1 + 26 : b.y2 - 4, b.x1 + 4 : b.x2 - 4]
            if roi.size == 0:
                checks.append(ValidationCheck(name=f"display_{disp.id}", passed=False, details="Empty ROI"))
                continue
            gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
            p5, p98 = np.percentile(gray, [5, 98])
            local_contrast = float(p98 - p5)
            hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
            fg_mask = (hsv[:, :, 0] >= 35) & (hsv[:, :, 0] <= 95) & (hsv[:, :, 1] >= 40) & (hsv[:, :, 2] >= 90)
            fg_ratio = float(np.mean(fg_mask))
            passed = (
                local_contrast >= self.config.min_display_contrast
                and fg_ratio >= self.config.min_display_fg_ratio
            )
            checks.append(
                ValidationCheck(
                    name=f"display_{disp.id}",
                    passed=passed,
                    measured=f"contrast={local_contrast:.1f}, fg={fg_ratio:.4f}",
                    threshold=f"contrast>={self.config.min_display_contrast}, fg>={self.config.min_display_fg_ratio}",
                    details="Digital display readable" if passed else "Digital display unreadable or blank",
                )
            )
        return checks

    def _measure_warnings(self, img_bgr: np.ndarray, scene: PanelSceneGraph) -> list[WarningCVMeasurement]:
        results: list[WarningCVMeasurement] = []
        for warn in scene.warnings:
            b = warn.bbox
            roi = img_bgr[b.y1 + 4 : b.y2 - 4, b.x1 + 4 : b.x2 - 4]
            if roi.size == 0:
                results.append(
                    WarningCVMeasurement(
                        warning_id=warn.id, expected_active=warn.active, mean_s=0.0, mean_v=0.0, passed=False
                    )
                )
                continue
            hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
            mean_s = round(float(np.mean(hsv[:, :, 1])), 2)
            mean_v = round(float(np.mean(hsv[:, :, 2])), 2)
            if warn.active:
                passed = mean_v >= self.config.min_active_warning_v and mean_s >= self.config.min_active_warning_s
            else:
                passed = mean_v <= self.config.max_inactive_warning_v and mean_s <= self.config.max_inactive_warning_s
            results.append(
                WarningCVMeasurement(
                    warning_id=warn.id,
                    expected_active=warn.active,
                    mean_s=mean_s,
                    mean_v=mean_v,
                    passed=passed,
                )
            )
        return results

    def verify(self, image_path: Path, scene: PanelSceneGraph) -> ValidationReport:
        """Load PNG pixels from disk and run all independent OpenCV validation checks."""
        img_bgr = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
        if img_bgr is None:
            return ValidationReport(
                task_id=scene.task_id,
                passed=False,
                collision_score=1.0,
                contrast_score=0.0,
                sharpness_score=0.0,
                max_needle_angle_error_deg=999.0,
                max_value_error=999.0,
                checks=[ValidationCheck(name="image_load", passed=False, details=f"Could not read {image_path}")],
                rejection_reasons=[f"Unreadable image file: {image_path}"],
            )

        h_img, w_img = img_bgr.shape[:2]
        gray_raw = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        p5, p95 = np.percentile(gray_raw, [5, 95])
        contrast_score = round(float((p95 - p5) / (p95 + p5 + 1e-6)), 4)
        sharpness_score = round(float(cv2.Laplacian(gray_raw, cv2.CV_64F).var()), 2)

        checks: list[ValidationCheck] = [
            ValidationCheck(
                name="global_contrast",
                passed=contrast_score >= self.config.min_michelson_contrast,
                measured=contrast_score,
                threshold=f">= {self.config.min_michelson_contrast}",
                details="Sufficient global contrast"
                if contrast_score >= self.config.min_michelson_contrast
                else "Low global contrast",
            ),
            ValidationCheck(
                name="global_sharpness",
                passed=sharpness_score >= self.config.min_laplacian_sharpness,
                measured=sharpness_score,
                threshold=f">= {self.config.min_laplacian_sharpness}",
                details="Sufficient edge sharpness"
                if sharpness_score >= self.config.min_laplacian_sharpness
                else "Blurry or flat image",
            ),
        ]

        collision_score, geo_checks = self._check_geometry_and_collisions(scene, w_img, h_img)
        checks.extend(geo_checks)

        # Independent perspective quad integrity check on raw warped pixels
        if scene.distortion.perspective_matrix is not None:
            fg_mask = (gray_raw > 24).astype(np.uint8) * 255
            contours, _ = cv2.findContours(fg_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            max_area = max((cv2.contourArea(c) for c in contours), default=0.0)
            area_ratio = round(max_area / float(max(1, w_img * h_img)), 4)
            quad_ok = area_ratio >= 0.70
            checks.append(
                ValidationCheck(
                    name="perspective_quad_integrity",
                    passed=quad_ok,
                    measured=area_ratio,
                    threshold=">= 0.70",
                    details="Warped panel quad intact within frame"
                    if quad_ok
                    else f"Warped panel area ratio {area_ratio} too small/clipped",
                )
            )

        # Unwarp perspective back to canonical coordinates if perspective_matrix was applied
        canonical_bgr = img_bgr
        if scene.distortion.perspective_matrix is not None:
            mat = np.array(scene.distortion.perspective_matrix, dtype=np.float32)
            inv_mat = np.linalg.inv(mat)
            canonical_bgr = cv2.warpPerspective(
                img_bgr, inv_mat, (scene.image_width, scene.image_height), flags=cv2.INTER_LINEAR
            )

        gauge_measurements = [self._measure_gauge(canonical_bgr, g) for g in scene.gauges]
        led_measurements = [self._measure_led(canonical_bgr, l) for l in scene.leds]
        display_checks = self._measure_displays(canonical_bgr, scene)
        warning_measurements = self._measure_warnings(canonical_bgr, scene)

        checks.extend(display_checks)

        rejection_reasons: list[str] = [c.details for c in checks if not c.passed]
        for gm in gauge_measurements:
            if not gm.passed:
                rejection_reasons.append(
                    f"Gauge {gm.gauge_id} failed CV check: angle_err={gm.angle_error_deg}, "
                    f"distractor_err={gm.distractor_angle_error_deg}"
                )
        for lm in led_measurements:
            if not lm.passed:
                rejection_reasons.append(
                    f"LED {lm.led_id} color mismatch: detected={lm.detected_state}, expected={lm.expected_state}"
                )
        for wm in warning_measurements:
            if not wm.passed:
                rejection_reasons.append(
                    f"Warning {wm.warning_id} readability mismatch: active={wm.expected_active}, "
                    f"S={wm.mean_s}, V={wm.mean_v}"
                )

        angle_errors = [gm.angle_error_deg for gm in gauge_measurements if gm.angle_error_deg is not None]
        val_errors = [gm.value_error for gm in gauge_measurements if gm.value_error is not None]
        max_ang_err = max(angle_errors) if angle_errors else (999.0 if scene.gauges else 0.0)
        max_val_err = max(val_errors) if val_errors else (999.0 if scene.gauges else 0.0)

        passed = len(rejection_reasons) == 0
        return ValidationReport(
            task_id=scene.task_id,
            passed=passed,
            collision_score=collision_score,
            contrast_score=contrast_score,
            sharpness_score=sharpness_score,
            max_needle_angle_error_deg=max_ang_err,
            max_value_error=max_val_err,
            gauge_measurements=gauge_measurements,
            led_measurements=led_measurements,
            warning_measurements=warning_measurements,
            checks=checks,
            rejection_reasons=rejection_reasons,
        )
