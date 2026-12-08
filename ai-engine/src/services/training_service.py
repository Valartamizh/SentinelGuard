"""
SentinelGuard Model Training Service
Executes the end-to-end model training workflow:
 1. Gathers historical telemetry events across active devices
 2. Constructs aligned feature windows and persists them
 3. Computes statistical baselines (Device, Employee, Department, Global)
 4. Trains Isolation Forest detector on aggregated features
 5. Evaluates model stability and score calibration
 6. Saves versioned model artifacts and registers metadata
"""
from datetime import datetime, timezone, timedelta
import logging
import uuid
from typing import Dict, Any, List, Optional
from ..config import (
    DEFAULT_WINDOW_SIZE_MINUTES,
    MIN_SAMPLES_FOR_ISOLATION_FOREST,
    FEATURE_SCHEMA_VERSION
)
from ..data.event_repository import EventRepository
from ..features.window_builder import WindowBuilder
from ..models.baseline_model import BaselineModel
from ..models.isolation_forest import IsolationForestDetector
from ..models.model_registry import ModelRegistry

logger = logging.getLogger(__name__)


class TrainingService:

    def __init__(
        self,
        repository: Optional[EventRepository] = None,
        registry: Optional[ModelRegistry] = None,
        window_size_minutes: int = DEFAULT_WINDOW_SIZE_MINUTES
    ):
        self.repository = repository or EventRepository()
        self.registry = registry or ModelRegistry.get_instance()
        self.window_size_minutes = window_size_minutes
        self.window_builder = WindowBuilder(window_size_minutes=window_size_minutes)

    def execute_training(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        force_retrain: bool = False
    ) -> Dict[str, Any]:
        with self.repository.analysis_transaction():
            return self._train(start_time, end_time)

    def _train(self, start_time, end_time):
        """
        Executes the full training workflow and activates the new model.
        """
        logger.info("Starting SentinelGuard Phase 4 AI Model Training Pipeline...")
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        def utc(value):
            return value.astimezone(timezone.utc).replace(tzinfo=None) if value and value.tzinfo else value
        step = timedelta(minutes=self.window_size_minutes)
        end_time = min(utc(end_time) or now, now)
        end_time -= (end_time - datetime(1970, 1, 1)) % step
        start_time = utc(start_time)
        if start_time:
            start_time += (datetime(1970, 1, 1) - start_time) % step
        devices = self.repository.get_active_devices()
        if not devices:
            logger.warning("No active devices found in database.")
            return {
                "status": "INSUFFICIENT_DATA",
                "message": "No enrolled devices found to train models.",
                "training_samples": 0
            }

        all_window_records: List[Dict[str, Any]] = []
        device_windows_map: Dict[str, List[Dict[str, Any]]] = {}
        employee_windows_map: Dict[str, List[Dict[str, Any]]] = {}
        department_windows_map: Dict[str, List[Dict[str, Any]]] = {}

        # ── Step 1 & 2: Build and persist feature windows per device ──
        for dev in devices:
            dev_id = str(dev["device_id"])
            emp_id = str(dev["employee_id"]) if dev.get("employee_id") else None
            dept_id = str(dev["department_id"]) if dev.get("department_id") else None

            raw_events = self.repository.get_raw_events_for_device(
                dev_id, start_time=start_time, end_time=end_time
            )

            if raw_events:
                windows = self.window_builder.build_windows_from_events(
                    raw_events,
                    device_id=dev_id,
                    employee_id=emp_id,
                    include_empty=False,
                )

                # Persist each window idempotently to database
                for w in windows:
                    w_id = self.repository.save_feature_window(w)
                    w["id"] = w_id
                    all_window_records.append(w)

                device_windows_map[dev_id] = windows
                if emp_id:
                    employee_windows_map.setdefault(emp_id, []).extend(windows)
                if dept_id:
                    department_windows_map.setdefault(dept_id, []).extend(windows)
            else:
                device_windows_map[dev_id] = []

        logger.info(
            "Constructed %d total feature windows across %d devices.",
            len(all_window_records), len(devices)
        )

        # ── Step 3: Compute & Persist Baselines ─────────────────
        if len(all_window_records) < MIN_SAMPLES_FOR_ISOLATION_FOREST:
            return {"status": "INSUFFICIENT_DATA", "training_samples": len(all_window_records),
                    "message": "More completed windows with observed activity are required."}

        self.repository.retire_baselines()
        # Device baselines
        for dev_id, wins in device_windows_map.items():
            dev_baseline = BaselineModel.build_baseline(
                entity_type="DEVICE",
                entity_id=dev_id,
                feature_windows=wins,
                window_size_minutes=self.window_size_minutes
            )
            self.repository.save_baseline(dev_baseline)

        # Employee baselines
        for emp_id, wins in employee_windows_map.items():
            emp_baseline = BaselineModel.build_baseline(
                entity_type="EMPLOYEE",
                entity_id=emp_id,
                feature_windows=wins,
                window_size_minutes=self.window_size_minutes
            )
            self.repository.save_baseline(emp_baseline)

        # Department baselines
        for dept_id, wins in department_windows_map.items():
            dept_baseline = BaselineModel.build_baseline(
                entity_type="DEPARTMENT",
                entity_id=dept_id,
                feature_windows=wins,
                window_size_minutes=self.window_size_minutes
            )
            self.repository.save_baseline(dept_baseline)

        # Global baseline (across all windows)
        global_baseline = BaselineModel.build_baseline(
            entity_type="GLOBAL",
            entity_id=None,
            feature_windows=all_window_records,
            window_size_minutes=self.window_size_minutes
        )
        self.repository.save_baseline(global_baseline)

        # ── Step 4: Validate Data Sufficiency for Isolation Forest ──
        feature_dicts = [
            w["features_json"] for w in all_window_records
            if w.get("features_json") and w.get("event_count", 0) > 0
        ]
        sample_count = len(feature_dicts)

        # ── Step 5: Train & Calibrate Isolation Forest ─────────
        model_version = f"if_v1_{uuid.uuid4().hex}"
        detector = IsolationForestDetector()
        metrics = detector.train(feature_dicts, model_version=model_version)

        # ── Step 6: Save Artifact & Register Model ────────────
        artifact_path = self.registry.save_model(detector, model_version=model_version)

        earliest_start = min((w["window_start"] for w in all_window_records), default=None)
        latest_end = max((w["window_end"] for w in all_window_records), default=None)

        model_info = {
            "model_version": model_version,
            "algorithm": "ISOLATION_FOREST",
            "status": "READY",
            "feature_schema_version": FEATURE_SCHEMA_VERSION,
            "training_samples": sample_count,
            "training_window_start": earliest_start,
            "training_window_end": latest_end,
            "metrics_json": metrics,
            "artifact_path": artifact_path,
            "is_active": True
        }
        self.repository.save_ai_model(model_info)

        logger.info(
            "Phase 4 Model %s trained and activated successfully with %d samples.",
            model_version, sample_count
        )

        return {
            "status": "READY",
            "model_version": model_version,
            "training_samples": sample_count,
            "artifact_path": artifact_path,
            "metrics": metrics,
            "window_count": len(all_window_records),
            "device_count": len(devices)
        }
