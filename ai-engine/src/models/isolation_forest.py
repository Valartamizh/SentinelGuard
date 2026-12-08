"""
SentinelGuard Isolation Forest Anomaly Detection Model
Wraps scikit-learn's Isolation Forest algorithm with deterministic initialization,
missing value handling, feature schema validation, and score calibration (0-100 scale).
Higher scores strictly represent greater anomaly.
"""
from datetime import datetime, timezone
import logging
from typing import List, Dict, Any, Tuple, Optional
import joblib
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from ..config import (
    IF_N_ESTIMATORS,
    IF_RANDOM_STATE,
    IF_CONTAMINATION,
    FEATURE_SCHEMA_VERSION,
    MIN_SAMPLES_FOR_ISOLATION_FOREST
)
from ..features.feature_schema import FEATURE_COLUMNS, feature_dict_to_vector, validate_feature_dict

logger = logging.getLogger(__name__)


class IsolationForestDetector:

    def __init__(
        self,
        n_estimators: int = IF_N_ESTIMATORS,
        random_state: int = IF_RANDOM_STATE,
        contamination: Any = IF_CONTAMINATION
    ):
        self.n_estimators = n_estimators
        self.random_state = random_state
        self.contamination = contamination

        self.model: Optional[IsolationForest] = None
        self.imputer = SimpleImputer(strategy="median")
        self.model_version: Optional[str] = None
        self.feature_schema_version: str = FEATURE_SCHEMA_VERSION
        self.is_trained: bool = False
        self.trained_at: Optional[datetime] = None
        self.sample_count: int = 0

        # Calibration parameters
        self.calibration_offset: float = 0.0
        self.calibration_scale: float = 0.2

    def train(self, feature_dicts: List[Dict[str, float]], model_version: str) -> Dict[str, Any]:
        """
        Trains the Isolation Forest model on historical feature windows.
        Validates minimum data requirements and computes score calibration.
        """
        if len(feature_dicts) < MIN_SAMPLES_FOR_ISOLATION_FOREST:
            raise ValueError(
                f"Insufficient training samples ({len(feature_dicts)}). "
                f"Minimum required is {MIN_SAMPLES_FOR_ISOLATION_FOREST}."
            )

        # Build feature matrix (N, len(FEATURE_COLUMNS))
        X_raw = np.array([feature_dict_to_vector(f) for f in feature_dicts], dtype=np.float64)

        # Impute missing or infinite values
        X = self.imputer.fit_transform(X_raw)

        # Initialize and fit Isolation Forest
        self.model = IsolationForest(
            n_estimators=self.n_estimators,
            random_state=self.random_state,
            contamination=self.contamination,
            max_samples="auto",
            n_jobs=1
        )
        self.model.fit(X)

        # Calibrate scoring based on training decision function distribution
        raw_scores = self.model.decision_function(X)
        q25 = float(np.percentile(raw_scores, 25))
        median = float(np.median(raw_scores))
        q75 = float(np.percentile(raw_scores, 75))
        iqr = max(1e-3, q75 - q25)

        # Calibration: map decision values so normal points score < 40 and outliers score > 75
        self.calibration_offset = median
        self.calibration_scale = iqr

        self.model_version = model_version
        self.feature_schema_version = FEATURE_SCHEMA_VERSION
        self.is_trained = True
        self.trained_at = datetime.now(timezone.utc).replace(tzinfo=None)
        self.sample_count = len(feature_dicts)

        metrics = {
            "n_estimators": self.n_estimators,
            "random_state": self.random_state,
            "training_samples": self.sample_count,
            "decision_median": round(median, 4),
            "decision_q25": round(q25, 4),
            "decision_q75": round(q75, 4),
            "decision_min": round(float(np.min(raw_scores)), 4),
            "decision_max": round(float(np.max(raw_scores)), 4)
        }

        logger.info(
            "Trained IsolationForest %s on %d samples (median decision=%.4f)",
            model_version, self.sample_count, median
        )
        return metrics

    def compute_anomaly_score(self, feature_dict: Dict[str, float]) -> float:
        """
        Calculates a calibrated anomaly score in [0.0, 100.0].
        Higher score = greater anomaly.
        """
        if not self.is_trained or self.model is None:
            raise RuntimeError("Model is not trained. Cannot perform inference.")

        # Vectorize and impute
        x_vec = feature_dict_to_vector(feature_dict).reshape(1, -1)
        x_clean = self.imputer.transform(x_vec)

        # Raw decision score: higher = more normal, lower/negative = more anomalous
        raw_decision = float(self.model.decision_function(x_clean)[0])

        # Logistic transformation centered around calibration_offset
        # Z = (calibration_offset - raw_decision) / calibration_scale
        scale = max(1e-3, self.calibration_scale)
        z = (self.calibration_offset - raw_decision) / scale

        # Sigmoid mapping scaled to [0, 100]
        # At z=0 (median normal), score is ~35-40
        # When decision is much lower (outlier, z > 2), score approaches 80-100
        # When decision is much higher (very typical, z < -1), score is 5-20
        calibrated_score = 100.0 / (1.0 + np.exp(np.clip(-2.5 * z + 0.4, -700, 700)))
        return round(float(np.clip(calibrated_score, 0.0, 100.0)), 2)

    def save(self, file_path: str) -> None:
        """Serializes the detector bundle safely using joblib."""
        payload = {
            "model": self.model,
            "imputer": self.imputer,
            "model_version": self.model_version,
            "feature_schema_version": self.feature_schema_version,
            "is_trained": self.is_trained,
            "trained_at": self.trained_at,
            "sample_count": self.sample_count,
            "calibration_offset": self.calibration_offset,
            "calibration_scale": self.calibration_scale,
            "feature_columns": FEATURE_COLUMNS
        }
        joblib.dump(payload, file_path)
        logger.info("Saved model artifact to %s", file_path)

    @classmethod
    def load(cls, file_path: str) -> "IsolationForestDetector":
        """Loads and verifies a serialized model bundle."""
        payload = joblib.load(file_path)

        # Validate schema version compatibility
        saved_schema = payload.get("feature_schema_version")
        if saved_schema != FEATURE_SCHEMA_VERSION:
            raise ValueError(
                f"Incompatible feature schema version: saved={saved_schema}, current={FEATURE_SCHEMA_VERSION}"
            )

        saved_cols = payload.get("feature_columns", [])
        if saved_cols != FEATURE_COLUMNS:
            raise ValueError("Feature columns in artifact do not match current schema.")

        detector = cls()
        detector.model = payload["model"]
        detector.imputer = payload["imputer"]
        detector.model_version = payload["model_version"]
        detector.feature_schema_version = saved_schema
        detector.is_trained = payload["is_trained"]
        detector.trained_at = payload["trained_at"]
        detector.sample_count = payload["sample_count"]
        detector.calibration_offset = payload["calibration_offset"]
        detector.calibration_scale = payload["calibration_scale"]

        return detector
