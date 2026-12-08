"""
SentinelGuard Anomaly Inference Service
Executes behavioral anomaly inference across feature windows:
 1. Loads device/employee baseline or global fallback
 2. Evaluates active Isolation Forest and Behavioral Rules
 3. Persists detected anomalies idempotently into PostgreSQL
 4. Maps source events for administrative audit drilldown
"""
from datetime import timedelta
from hashlib import sha256
from ..config import DEFAULT_WINDOW_SIZE_MINUTES, ANALYSIS_POLICY, POLICY_ID
from ..detection.peer_baseline import compare
from ..features.window_builder import WindowBuilder
import logging
from typing import List, Dict, Any, Optional
from ..data.event_repository import EventRepository
from ..models.model_registry import ModelRegistry
from ..detection.anomaly_detector import CompositeAnomalyDetector

logger = logging.getLogger(__name__)


class InferenceService:

    def __init__(
        self,
        repository: Optional[EventRepository] = None,
        registry: Optional[ModelRegistry] = None
    ):
        self.repository = repository or EventRepository()
        self.registry = registry or ModelRegistry.get_instance()

    def _ensure_active_model(self):
        """Loads the active model from the database if not yet loaded in memory."""
        active_meta = self.repository.get_active_ai_model()
        current = self.registry.get_active_detector()
        if not active_meta:
            self.registry.set_active_detector(None)
        elif not current or current.model_version != active_meta["model_version"]:
            self.registry.load_model(active_meta["artifact_path"])
        return active_meta

    def analyze_windows(
        self,
        windows: List[Dict[str, Any]],
        persist_anomalies: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Runs anomaly detection on a batch of feature windows.
        """
        self._ensure_active_model()
        detector = CompositeAnomalyDetector(ml_detector=self.registry.get_active_detector())
        results = []

        for window in windows:
            dev_id = str(window.get("device_id", ""))
            emp_id = str(window.get("employee_id", "")) if window.get("employee_id") else None

            # Retrieve baseline hierarchy: Device -> Employee -> Global
            baseline = None
            if dev_id:
                baseline = self.repository.get_baseline("DEVICE", dev_id)
            if (not baseline or not baseline.get("sample_count")) and emp_id:
                baseline = self.repository.get_baseline("EMPLOYEE", emp_id)
            if not baseline or not baseline.get("sample_count"):
                baseline = self.repository.get_baseline("GLOBAL", None)

            device_info = self.repository.get_device_by_id(dev_id) if dev_id else None

            anomaly_result = detector.analyze_window(
                window=window,
                baseline_record=baseline,
                device_info=device_info
            )
            if persist_anomalies:
                window["department_id"] = (device_info or {}).get("department_id")
                peer = compare(window, self.repository.peer_observations(window, ANALYSIS_POLICY))
                for deviation in peer["features"]:
                    if deviation["unusual"]:
                        anomaly_result["reasons_json"].append({
                            "type": "PEER_CONTEXT", "feature": deviation["feature"],
                            "observedValue": deviation["observed"], "baselineValue": deviation["median"],
                            "description": f"Peer deviation {deviation['robustZ']:+.2f} across {peer['peerCount']} eligible employees."
                        })
                self.repository.save_decision(anomaly_result, peer, POLICY_ID, ANALYSIS_POLICY)

            # Persist if anomalous, suspicious, or contains rules
            if persist_anomalies and anomaly_result["classification"] != "NORMAL":
                event_ids = window.get("event_ids", [])
                anomaly_id = self.repository.save_anomaly(anomaly_result, event_ids=event_ids)
                anomaly_result["id"] = anomaly_id

            results.append(anomaly_result)

        return results

    def analyze_device_recent(
        self,
        device_id: str,
        limit_windows: int = 10
    ) -> List[Dict[str, Any]]:
        """Analyzes recent feature windows for a specific device."""
        return self.analyze_all_active_windows(limit_windows, device_id=device_id)

    def analyze_all_active_windows(self, limit: int = 200, device_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Scans feature windows across the entire system."""
        minutes = DEFAULT_WINDOW_SIZE_MINUTES
        builder = WindowBuilder(minutes)
        with self.repository.analysis_transaction():
            active = self._ensure_active_model() or {}
            version = sha256(f"{active.get('model_version', 'rules_v1.0')}:{POLICY_ID}".encode()).hexdigest()
            pending = self.repository.pending_windows(active.get("training_window_end"), version, minutes, limit, device_id)
            windows = []
            for group in pending:
                start = group["start"]
                end = start + timedelta(minutes=minutes)
                events = self.repository.get_raw_events_for_device(group["device_id"], start, end)
                window, = builder.build_windows_from_events(events, group["device_id"], group["employee_id"], start, end)
                window["id"] = self.repository.save_feature_window(window)
                windows.append(window)
            results = self.analyze_windows(windows)
            for window in windows:
                self.repository.mark_analyzed(window, version)
            return results
