"""
readability_validator.py
------------------------
Post-generation validation to ensure document images remain readable.

This module provides quality checks for synthetic document images:
- Contrast analysis (text must be distinguishable from background)
- Edge detection (text edges should be sharp, not smeared)
- Noise level estimation
- Blur detection
- Overall corruption detection

The validator can flag or reject samples that would be unusable for training.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageFilter

LOGGER = logging.getLogger(__name__)


class ReadabilityGrade(Enum):
    """Readability assessment grades."""

    EXCELLENT = "excellent"
    GOOD = "good"
    ACCEPTABLE = "acceptable"
    MARGINAL = "marginal"
    UNREADABLE = "unreadable"


@dataclass
class ReadabilityReport:
    """Detailed readability assessment report."""

    grade: ReadabilityGrade
    overall_score: float
    contrast_score: float
    sharpness_score: float
    noise_score: float
    corruption_score: float
    details: Dict[str, Any]

    def is_acceptable(self) -> bool:
        """Check if image meets minimum quality threshold."""
        return self.grade in (
            ReadabilityGrade.EXCELLENT,
            ReadabilityGrade.GOOD,
            ReadabilityGrade.ACCEPTABLE,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "grade": self.grade.value,
            "overall_score": round(self.overall_score, 3),
            "contrast_score": round(self.contrast_score, 3),
            "sharpness_score": round(self.sharpness_score, 3),
            "noise_score": round(self.noise_score, 3),
            "corruption_score": round(self.corruption_score, 3),
            "is_acceptable": self.is_acceptable(),
            "details": self.details,
        }


class ReadabilityValidator:
    """
    Validates readability of synthetic document images.

    Uses multiple heuristics to detect common quality issues:
    - Low contrast
    - Excessive blur
    - High noise levels
    - Corruption artifacts (horizontal/vertical lines, pixel repetition)
    """

    def __init__(
        self,
        cfg: Optional[Dict[str, Any]] = None,
        min_contrast: float = 0.15,
        min_sharpness: float = 0.20,
        max_noise_ratio: float = 0.30,
        max_corruption: float = 0.10,
    ):
        self.cfg = cfg or {}
        self.min_contrast = min_contrast
        self.min_sharpness = min_sharpness
        self.max_noise_ratio = max_noise_ratio
        self.max_corruption = max_corruption

    def validate(self, image: Image.Image) -> ReadabilityReport:
        """
        Perform full readability validation on an image.

        Args:
            image: PIL Image to validate

        Returns:
            ReadabilityReport with detailed assessment
        """
        arr = np.array(image.convert("L"), dtype=np.float32)

        contrast = self._measure_contrast(arr)
        sharpness = self._measure_sharpness(arr)
        noise = self._measure_noise(arr)
        corruption = self._detect_corruption(arr)

        weights = {
            "contrast": 0.30,
            "sharpness": 0.35,
            "noise": 0.20,
            "corruption": 0.15,
        }

        noise_score = 1.0 - min(1.0, noise / self.max_noise_ratio)
        corruption_score = 1.0 - min(1.0, corruption / self.max_corruption)

        contrast_score = min(1.0, contrast / self.min_contrast)
        sharpness_score = min(1.0, sharpness / self.min_sharpness)

        overall = (
            weights["contrast"] * contrast_score
            + weights["sharpness"] * sharpness_score
            + weights["noise"] * noise_score
            + weights["corruption"] * corruption_score
        )

        grade = self._compute_grade(overall, contrast_score, sharpness_score, noise_score, corruption_score)

        details = {
            "raw_contrast": round(contrast, 4),
            "raw_sharpness": round(sharpness, 4),
            "raw_noise_ratio": round(noise, 4),
            "raw_corruption": round(corruption, 4),
            "image_size": image.size,
            "thresholds": {
                "min_contrast": self.min_contrast,
                "min_sharpness": self.min_sharpness,
                "max_noise_ratio": self.max_noise_ratio,
                "max_corruption": self.max_corruption,
            },
        }

        return ReadabilityReport(
            grade=grade,
            overall_score=overall,
            contrast_score=contrast_score,
            sharpness_score=sharpness_score,
            noise_score=noise_score,
            corruption_score=corruption_score,
            details=details,
        )

    def _measure_contrast(self, arr: np.ndarray) -> float:
        """
        Measure local contrast using standard deviation in sliding windows.

        Higher values indicate better text/background separation.
        """
        local_std = np.zeros_like(arr)
        window = 15

        for y in range(0, arr.shape[0] - window, window // 2):
            for x in range(0, arr.shape[1] - window, window // 2):
                patch = arr[y : y + window, x : x + window]
                local_std[y : y + window, x : x + window] = np.std(patch)

        median_std = np.median(local_std[local_std > 0])

        global_std = np.std(arr)

        contrast = (median_std / 128.0) * 0.6 + (global_std / 128.0) * 0.4
        return float(contrast)

    def _measure_sharpness(self, arr: np.ndarray) -> float:
        """
        Measure image sharpness using Laplacian variance.

        Higher values indicate sharper edges (better text definition).
        """
        laplacian = np.array([[0, 1, 0], [1, -4, 1], [0, 1, 0]], dtype=np.float32)

        padded = np.pad(arr, 1, mode="edge")
        h, w = arr.shape
        result = np.zeros_like(arr)

        for y in range(h):
            for x in range(w):
                patch = padded[y : y + 3, x : x + 3]
                result[y, x] = np.abs(np.sum(patch * laplacian))

        laplacian_var = np.var(result)

        normalized = laplacian_var / 1000.0
        return float(min(1.0, normalized))

    def _measure_noise(self, arr: np.ndarray) -> float:
        """
        Estimate noise level using high-frequency component analysis.

        Uses difference from median-filtered version as noise proxy.
        """
        h, w = arr.shape

        small = arr[::4, ::4].copy()
        sh, sw = small.shape

        denoised = np.zeros_like(small)
        for y in range(1, sh - 1):
            for x in range(1, sw - 1):
                neighborhood = small[y - 1 : y + 2, x - 1 : x + 2].flatten()
                denoised[y, x] = np.median(neighborhood)

        denoised[0, :] = small[0, :]
        denoised[-1, :] = small[-1, :]
        denoised[:, 0] = small[:, 0]
        denoised[:, -1] = small[:, -1]

        noise = np.abs(small.astype(np.float32) - denoised.astype(np.float32))
        noise_ratio = np.mean(noise) / 255.0

        return float(noise_ratio)

    def _detect_corruption(self, arr: np.ndarray) -> float:
        """
        Detect corruption artifacts like repeated rows/columns.

        These artifacts are characteristic of broken mesh transforms.
        """
        h, w = arr.shape

        sample_rows = arr[:: max(1, h // 100), :]
        row_diffs = np.diff(sample_rows, axis=0)
        identical_rows = np.sum(np.all(np.abs(row_diffs) < 2, axis=1))
        row_repetition = identical_rows / max(1, len(row_diffs))

        sample_cols = arr[:, :: max(1, w // 100)]
        col_diffs = np.diff(sample_cols, axis=1)
        identical_cols = np.sum(np.all(np.abs(col_diffs) < 2, axis=0))
        col_repetition = identical_cols / max(1, col_diffs.shape[1])

        block_size = 32
        blocks = []
        for y in range(0, h - block_size, block_size * 2):
            for x in range(0, w - block_size, block_size * 2):
                block = arr[y : y + block_size, x : x + block_size]
                blocks.append(block.flatten()[:100])

        if len(blocks) > 2:
            blocks_arr = np.array(blocks)
            block_vars = np.var(blocks_arr, axis=1)
            zero_var_blocks = np.sum(block_vars < 1.0) / len(block_vars)
        else:
            zero_var_blocks = 0.0

        corruption = max(row_repetition, col_repetition) * 0.6 + zero_var_blocks * 0.4
        return float(corruption)

    def _compute_grade(
        self,
        overall: float,
        contrast: float,
        sharpness: float,
        noise: float,
        corruption: float,
    ) -> ReadabilityGrade:
        """Determine final grade from component scores."""
        if corruption < 0.5:
            return ReadabilityGrade.UNREADABLE

        if contrast < 0.3 or sharpness < 0.2:
            return ReadabilityGrade.UNREADABLE

        if overall >= 0.85:
            return ReadabilityGrade.EXCELLENT
        elif overall >= 0.70:
            return ReadabilityGrade.GOOD
        elif overall >= 0.55:
            return ReadabilityGrade.ACCEPTABLE
        elif overall >= 0.40:
            return ReadabilityGrade.MARGINAL
        else:
            return ReadabilityGrade.UNREADABLE

    def quick_check(self, image: Image.Image) -> bool:
        """
        Fast check for obvious corruption without full analysis.

        Returns True if image appears valid, False if obviously corrupted.
        """
        arr = np.array(image.convert("L"))
        h, w = arr.shape

        sample_rows = arr[:: max(1, h // 50), :]
        row_diffs = np.diff(sample_rows.astype(np.float32), axis=0)
        zero_diffs = np.sum(np.all(np.abs(row_diffs) < 1, axis=1))

        if zero_diffs > len(row_diffs) * 0.3:
            return False

        if np.std(arr) < 10:
            return False

        return True


def validate_batch(
    images: List[Image.Image],
    validator: Optional[ReadabilityValidator] = None,
) -> Tuple[List[ReadabilityReport], Dict[str, Any]]:
    """
    Validate a batch of images and return summary statistics.

    Args:
        images: List of PIL Images
        validator: ReadabilityValidator instance (created if None)

    Returns:
        Tuple of (list of reports, summary dict)
    """
    if validator is None:
        validator = ReadabilityValidator()

    reports = [validator.validate(img) for img in images]

    grade_counts = {g: 0 for g in ReadabilityGrade}
    for r in reports:
        grade_counts[r.grade] += 1

    acceptable = sum(1 for r in reports if r.is_acceptable())
    avg_score = sum(r.overall_score for r in reports) / max(1, len(reports))

    summary = {
        "total": len(reports),
        "acceptable": acceptable,
        "acceptable_rate": acceptable / max(1, len(reports)),
        "average_score": round(avg_score, 3),
        "grade_distribution": {g.value: c for g, c in grade_counts.items()},
    }

    return reports, summary
