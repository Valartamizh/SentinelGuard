"""
SentinelGuard Model Registry
Manages active model artifacts, versioning, loading, and persistence.
"""
from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Optional, Dict, Any
from .isolation_forest import IsolationForestDetector
from ..config import ARTIFACTS_DIR

logger = logging.getLogger(__name__)


class ModelRegistry:

    _instance: Optional["ModelRegistry"] = None
    _active_detector: Optional[IsolationForestDetector] = None

    def __init__(self, storage_dir: Path = ARTIFACTS_DIR):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)

    @classmethod
    def get_instance(cls) -> "ModelRegistry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def get_active_detector(self) -> Optional[IsolationForestDetector]:
        return self._active_detector

    def set_active_detector(self, detector: IsolationForestDetector) -> None:
        self._active_detector = detector

    def save_model(self, detector: IsolationForestDetector, model_version: str) -> str:
        """Saves a model to the artifacts directory and activates it."""
        filename = f"isolation_forest_{model_version}.joblib"
        artifact_path = self.storage_dir / filename
        detector.save(str(artifact_path))
        self.set_active_detector(detector)
        return str(artifact_path)

    def load_model(self, artifact_path: str) -> IsolationForestDetector:
        """Loads a model from disk and activates it."""
        path = Path(artifact_path).resolve()
        if path.parent != self.storage_dir.resolve() or not path.name.startswith("isolation_forest_") or path.suffix != ".joblib":
            raise ValueError("Artifact is outside the configured registry")
        detector = IsolationForestDetector.load(str(path))
        self.set_active_detector(detector)
        return detector

    def get_status(self) -> Dict[str, Any]:
        """Returns the current runtime model status."""
        detector = self._active_detector
        if detector is None or not detector.is_trained:
            return {
                "status": "NOT_TRAINED",
                "model_version": None,
                "is_active": False,
                "sample_count": 0,
                "trained_at": None
            }
        return {
            "status": "READY",
            "model_version": detector.model_version,
            "feature_schema_version": detector.feature_schema_version,
            "is_active": True,
            "sample_count": detector.sample_count,
            "trained_at": detector.trained_at.isoformat() if detector.trained_at else None
        }
