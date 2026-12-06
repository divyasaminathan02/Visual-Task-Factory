"""Independent OpenCV OCR / unit-label verification for analog gauges.

Verifies rendered unit labels (PSI, bar, kPa, °C, °F) directly from image pixels
without downloading external OCR model weights or reading ground-truth answers.
Returns explicit PASS, FAIL, or NEEDS_REVIEW statuses.
"""

from functools import lru_cache
from typing import Optional
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from src.core.schemas import AnalogGaugeSpec, GaugeOCRMeasurement, OCRStatus

SUPPORTED_UNITS = ("PSI", "bar", "kPa", "°C", "°F")

_FONT_CANDIDATES = [
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]


def normalize_unit_label(raw: Optional[str]) -> str:
    """Normalize unit strings into canonical form."""
    if not raw:
        return ""
    cleaned = raw.strip().strip("[]()").strip()
    low = cleaned.lower().replace("deg ", "°").replace("deg", "°")
    mapping = {
        "psi": "PSI",
        "bar": "bar",
        "kpa": "kPa",
        "°c": "°C",
        "c": "°C",
        "°f": "°F",
        "f": "°F",
    }
    return mapping.get(low, cleaned)


@lru_cache(maxsize=1)
def _build_unit_templates() -> dict[str, list[np.ndarray]]:
    """Pre-render multi-font, multi-scale grayscale glyph templates for unit classes."""
    fonts: list[ImageFont.FreeTypeFont | ImageFont.ImageFont] = []
    for path in _FONT_CANDIDATES:
        try:
            for sz in (10, 12, 14, 16, 18, 20, 22):
                fonts.append(ImageFont.truetype(path, sz))
        except OSError:
            continue
    if not fonts:
        fonts.append(ImageFont.load_default())

    templates: dict[str, list[np.ndarray]] = {u: [] for u in SUPPORTED_UNITS}
    for unit in SUPPORTED_UNITS:
        for font in fonts:
            canvas = Image.new("L", (110, 48), 255)
            draw = ImageDraw.Draw(canvas)
            bbox = draw.textbbox((0, 0), unit, font=font)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            if tw <= 2 or th <= 2:
                continue
            draw.text((8 - bbox[0], 8 - bbox[1]), unit, fill=0, font=font)
            arr = np.array(canvas)
            ys, xs = np.where(arr < 180)
            if ys.size == 0 or xs.size == 0:
                continue
            y1 = max(0, int(ys.min()) - 2)
            y2 = min(arr.shape[0], int(ys.max()) + 3)
            x1 = max(0, int(xs.min()) - 2)
            x2 = min(arr.shape[1], int(xs.max()) + 3)
            crop = arr[y1:y2, x1:x2]
            templates[unit].append(crop)
    return templates


class UnitLabelOCRVerifier:
    """Independent pixel-level OCR verifier for gauge unit labels."""

    def __init__(
        self,
        confident_threshold: float = 0.52,
        unreadable_threshold: float = 0.35,
        min_margin: float = 0.07,
        min_contrast_spread: float = 25.0,
        min_fg_ratio: float = 0.003,
    ) -> None:
        self.confident_threshold = confident_threshold
        self.unreadable_threshold = unreadable_threshold
        self.min_margin = min_margin
        self.min_contrast_spread = min_contrast_spread
        self.min_fg_ratio = min_fg_ratio
        self._templates = _build_unit_templates()

    def _extract_unit_roi(self, img_bgr: np.ndarray, gauge: AnalogGaugeSpec) -> np.ndarray:
        cx, cy = gauge.center
        r = gauge.radius
        h_img, w_img = img_bgr.shape[:2]
        y_frac = 0.25 if gauge.secondary_unit else 0.34
        y_center = cy + int(r * y_frac)
        half_h = max(10, int(r * 0.085)) if gauge.secondary_unit else max(12, int(r * 0.11))
        half_w = max(26, int(r * 0.34))
        x1 = max(0, cx - half_w)
        x2 = min(w_img, cx + half_w)
        y1 = max(0, y_center - half_h)
        y2 = min(h_img, y_center + half_h)
        if x2 <= x1 or y2 <= y1:
            return np.empty((0, 0, 3), dtype=np.uint8)
        return img_bgr[y1:y2, x1:x2]

    @staticmethod
    def _clean_neutral_text_gray(roi_bgr: np.ndarray) -> np.ndarray:
        """Convert ROI to grayscale while suppressing bright red/blue needle pixels."""
        hsv = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2HSV)
        gray = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2GRAY).copy()
        h_ch, s_ch, v_ch = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
        red_needle = ((h_ch <= 13) | (h_ch >= 165)) & (s_ch >= 90) & (v_ch >= 90)
        blue_needle = (h_ch >= 92) & (h_ch <= 135) & (s_ch >= 90) & (v_ch >= 90)
        colored = (red_needle | blue_needle).astype(np.uint8)
        colored_dilated = cv2.dilate(colored, np.ones((3, 3), np.uint8), iterations=1) > 0
        if np.any(~colored_dilated):
            bg_val = int(np.percentile(gray[~colored_dilated], 85))
        else:
            bg_val = 244
        gray[colored_dilated] = bg_val
        return gray

    def verify_gauge_unit(
        self, img_bgr: np.ndarray, gauge: AnalogGaugeSpec
    ) -> GaugeOCRMeasurement:
        """Verify the rendered unit label of a single analog gauge."""
        expected = normalize_unit_label(gauge.unit)
        roi = self._extract_unit_roi(img_bgr, gauge)
        if roi.size == 0:
            return GaugeOCRMeasurement(
                gauge_id=gauge.id,
                expected_unit=expected,
                status=OCRStatus.FAIL,
                reason="unit_roi_out_of_bounds",
            )

        gray = self._clean_neutral_text_gray(roi)
        p_low, p_high = float(np.min(gray)), float(np.percentile(gray, 95))
        spread = p_high - p_low
        if spread < self.min_contrast_spread:
            return GaugeOCRMeasurement(
                gauge_id=gauge.id,
                expected_unit=expected,
                status=OCRStatus.FAIL,
                reason="unit_label_missing_or_low_contrast",
            )

        # Isolate dark text pixels via Otsu thresholding on the cleaned grayscale ROI
        _, binary_inv = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        # Keep only pixels noticeably darker than background
        dark_mask = (binary_inv > 0) & (gray < (p_high - 0.35 * spread))
        fg_ratio = float(np.mean(dark_mask))
        if fg_ratio < self.min_fg_ratio:
            return GaugeOCRMeasurement(
                gauge_id=gauge.id,
                expected_unit=expected,
                status=OCRStatus.FAIL,
                reason="unit_label_missing",
            )

        ys, xs = np.where(dark_mask)
        if ys.size < 8 or xs.size < 8:
            return GaugeOCRMeasurement(
                gauge_id=gauge.id,
                expected_unit=expected,
                status=OCRStatus.FAIL,
                reason="unit_label_missing",
            )

        # Group letters horizontally into word components and pick the one closest to ROI center
        word_mask = cv2.dilate(dark_mask.astype(np.uint8) * 255, np.ones((3, 9), np.uint8), iterations=1)
        num_labels, _, stats, centroids = cv2.connectedComponentsWithStats(word_mask)
        if num_labels <= 1:
            return GaugeOCRMeasurement(
                gauge_id=gauge.id,
                expected_unit=expected,
                status=OCRStatus.FAIL,
                reason="unit_label_missing",
            )
        rcx, rcy = gray.shape[1] / 2.0, gray.shape[0] / 2.0
        best_idx = max(
            range(1, num_labels),
            key=lambda i: (stats[i, cv2.CC_STAT_AREA] >= 12, -((centroids[i][0] - rcx) ** 2 + (centroids[i][1] - rcy) ** 2)),
        )
        bx, by, bw, bh, b_area = [int(v) for v in stats[best_idx]]
        if b_area < 12 or bh < 5 or bw < 5:
            return GaugeOCRMeasurement(
                gauge_id=gauge.id,
                expected_unit=expected,
                status=OCRStatus.FAIL,
                reason="unit_label_unreadable_too_small",
            )

        pad = 4
        py1 = max(0, by - pad)
        py2 = min(gray.shape[0], by + bh + pad)
        px1 = max(0, bx - pad)
        px2 = min(gray.shape[1], bx + bw + pad)
        patch_norm = cv2.normalize(gray[py1:py2, px1:px2], None, 0, 255, cv2.NORM_MINMAX)
        text_h = max(6, bh - 2)
        text_w = max(6, bw - 6)

        class_scores: dict[str, float] = {}
        for unit_cls, tmpls in self._templates.items():
            best_cls_score = -1.0
            for tmpl in tmpls:
                th, tw = tmpl.shape[:2]
                if not (0.55 * text_h <= th <= 1.55 * text_h and 0.50 * text_w <= tw <= 1.60 * text_w):
                    continue
                if th >= patch_norm.shape[0] or tw >= patch_norm.shape[1]:
                    ph = max(patch_norm.shape[0], th + 2)
                    pw = max(patch_norm.shape[1], tw + 2)
                    target = np.full((ph, pw), 255, dtype=np.uint8)
                    oy = (ph - patch_norm.shape[0]) // 2
                    ox = (pw - patch_norm.shape[1]) // 2
                    target[oy : oy + patch_norm.shape[0], ox : ox + patch_norm.shape[1]] = patch_norm
                else:
                    target = patch_norm
                res = cv2.matchTemplate(target, tmpl, cv2.TM_CCOEFF_NORMED)
                score = float(np.max(res))
                if score > best_cls_score:
                    best_cls_score = score
            class_scores[unit_cls] = best_cls_score

        ranked = sorted(class_scores.items(), key=lambda kv: kv[1], reverse=True)
        best_unit, best_score = ranked[0]
        second_score = ranked[1][1] if len(ranked) > 1 else 0.0
        margin = round(best_score - second_score, 4)
        conf = round(best_score, 4)

        if best_score < 0:
            if fg_ratio < 0.012:
                return GaugeOCRMeasurement(
                    gauge_id=gauge.id,
                    expected_unit=expected,
                    detected_unit=None,
                    confidence=0.0,
                    margin=0.0,
                    status=OCRStatus.FAIL,
                    reason="unit_label_missing",
                )
            return GaugeOCRMeasurement(
                gauge_id=gauge.id,
                expected_unit=expected,
                detected_unit=None,
                confidence=0.0,
                margin=0.0,
                status=OCRStatus.NEEDS_REVIEW,
                reason="unit_label_uncertain_geometry",
            )

        if best_score < self.unreadable_threshold:
            return GaugeOCRMeasurement(
                gauge_id=gauge.id,
                expected_unit=expected,
                detected_unit=best_unit,
                confidence=conf,
                margin=margin,
                status=OCRStatus.FAIL,
                reason="unit_label_unreadable",
            )

        if best_score < self.confident_threshold or margin < self.min_margin:
            return GaugeOCRMeasurement(
                gauge_id=gauge.id,
                expected_unit=expected,
                detected_unit=best_unit,
                confidence=conf,
                margin=margin,
                status=OCRStatus.NEEDS_REVIEW,
                reason="unit_label_uncertain",
            )

        if normalize_unit_label(best_unit) == expected:
            return GaugeOCRMeasurement(
                gauge_id=gauge.id,
                expected_unit=expected,
                detected_unit=best_unit,
                confidence=conf,
                margin=margin,
                status=OCRStatus.PASS,
                reason="unit_label_verified",
            )

        return GaugeOCRMeasurement(
            gauge_id=gauge.id,
            expected_unit=expected,
            detected_unit=best_unit,
            confidence=conf,
            margin=margin,
            status=OCRStatus.FAIL,
            reason=f"unit_label_mismatch:expected_{expected}_detected_{best_unit}",
        )
