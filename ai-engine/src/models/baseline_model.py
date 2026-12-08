"""
SentinelGuard Behavioral Baseline Engine
Computes statistical normal-behavior baselines across devices, employees, departments,
and global fallback using robust statistics (Median, IQR, MAD).
Handles cold-start scenarios and prevents division-by-zero errors.
"""
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
import numpy as np
from ..config import (
    MIN_SAMPLES_FOR_LIMITED_HISTORY,
    MIN_SAMPLES_FOR_SUFFICIENT_BASELINE,
    FEATURE_SCHEMA_VERSION
)
from ..features.feature_schema import FEATURE_COLUMNS, validate_feature_dict

EPSILON = 1e-4  # Minimum scale to prevent division by zero in zero-variance cases


class BaselineModel:

    @staticmethod
    def compute_baseline_metrics(feature_dicts: List[Dict[str, float]]) -> Dict[str, Any]:
        """
        Computes robust statistical metrics across a collection of feature vectors.
        """
        if not feature_dicts:
            return {}

        n_samples = len(feature_dicts)
        metrics: Dict[str, Dict[str, float]] = {}

        for col in FEATURE_COLUMNS:
            vals = np.array([f.get(col, 0.0) for f in feature_dicts], dtype=np.float64)

            median = float(np.median(vals))
            p25 = float(np.percentile(vals, 25))
            p75 = float(np.percentile(vals, 75))
            iqr = float(p75 - p25)

            # Median Absolute Deviation (MAD)
            mad = float(np.median(np.abs(vals - median)))
            # If MAD is zero (e.g., constant 0 feature), provide minimum scale
            scale = mad if mad > EPSILON else (iqr if iqr > EPSILON else 1.0)

            mean = float(np.mean(vals))
            std = float(np.std(vals))
            min_val = float(np.min(vals))
            max_val = float(np.max(vals))

            metrics[col] = {
                "median": round(median, 4),
                "q25": round(p25, 4),
                "q75": round(p75, 4),
                "iqr": round(iqr, 4),
                "mad": round(mad, 4),
                "scale": round(scale, 4),
                "mean": round(mean, 4),
                "std": round(std, 4),
                "min": round(min_val, 4),
                "max": round(max_val, 4)
            }

        return metrics

    @staticmethod
    def determine_status(sample_count: int) -> str:
        """Determines the data sufficiency status for a baseline."""
        if sample_count == 0:
            return "INSUFFICIENT_DATA"
        elif sample_count < MIN_SAMPLES_FOR_SUFFICIENT_BASELINE:
            return "LIMITED_HISTORY"
        else:
            return "ACTIVE"

    @classmethod
    def build_baseline(
        cls,
        entity_type: str,
        entity_id: Optional[str],
        feature_windows: List[Dict[str, Any]],
        window_size_minutes: int = 15
    ) -> Dict[str, Any]:
        """
        Builds a baseline profile for an entity (DEVICE, EMPLOYEE, DEPARTMENT, GLOBAL).
        """
        feature_dicts = [
            w.get("features_json") or w.get("features")
            for w in feature_windows
            if w.get("features_json") or w.get("features")
        ]

        sample_count = len(feature_dicts)
        metrics = cls.compute_baseline_metrics(feature_dicts)
        status = cls.determine_status(sample_count)

        return {
            "entity_type": entity_type,
            "entity_id": entity_id,
            "baseline_version": FEATURE_SCHEMA_VERSION,
            "window_size_minutes": window_size_minutes,
            "sample_count": sample_count,
            "metrics_json": metrics,
            "status": status,
            "calculated_at": datetime.now(timezone.utc).replace(tzinfo=None)
        }

    @staticmethod
    def calculate_feature_deviation(
        observed_value: float,
        feature_metric: Dict[str, float]
    ) -> Dict[str, Any]:
        """
        Calculates robust deviation of an observed feature value against baseline.
        Returns:
            { "deviation_score", "z_score", "is_elevated", "baseline_median" }
        """
        if not feature_metric:
            return {
                "deviation_score": 0.0,
                "is_elevated": False,
                "baseline_median": 0.0
            }

        median = feature_metric.get("median", 0.0)
        scale = feature_metric.get("scale", 1.0)
        if scale <= 0:
            scale = 1.0

        # Robust z-score using MAD: 0.6745 * (x - median) / MAD
        mad = feature_metric.get("mad", 0.0)
        if mad > EPSILON:
            robust_z = (observed_value - median) / (1.4826 * mad)
        else:
            robust_z = (observed_value - median) / scale

        # Absolute deviation from median relative to scale
        diff = observed_value - median
        is_elevated = diff > 0 and (diff / scale) >= 2.0

        return {
            "deviation_score": round(float(robust_z), 2),
            "is_elevated": is_elevated,
            "baseline_median": round(float(median), 2),
            "observed_value": round(float(observed_value), 2)
        }
