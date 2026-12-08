"""
SentinelGuard Behavioral Feature Extractor
Extracts aggregated numerical features from raw endpoint telemetry events within a window.
Strict privacy guarantees:
 - Zero inspection, storage, or processing of clipboard content.
 - Zero keystroke or screen recording inspection.
"""
from datetime import datetime, timezone
from typing import List, Dict, Any, Tuple
from .feature_schema import FEATURE_COLUMNS, get_empty_feature_dict, validate_feature_dict


class BehavioralFeatureExtractor:

    def __init__(self, window_size_minutes: int = 15):
        self.window_size_minutes = max(1, window_size_minutes)

    def extract_features(
        self,
        events: List[Dict[str, Any]],
        window_start: datetime,
        window_end: datetime
    ) -> Tuple[Dict[str, float], List[str]]:
        """
        Extracts numerical behavioral features from an event list belonging to a window.
        Returns:
            (features_dict, list_of_event_ids)
        """
        features = get_empty_feature_dict()
        event_ids: List[str] = []

        if not events:
            # Set temporal features for empty windows
            features["hour_of_day"] = float(window_start.hour)
            features["is_weekend"] = 1.0 if window_start.weekday() >= 5 else 0.0
            features["is_after_hours"] = 1.0 if (window_start.hour < 8 or window_start.hour >= 19) else 0.0
            return features, []

        unique_processes = set()
        unique_usb_mounts = set()
        unique_screen_apps = set()

        for ev in events:
            ev_id = str(ev.get("id") or ev.get("eventId") or "")
            if ev_id:
                event_ids.append(ev_id)

            category = str(ev.get("category", "")).upper()
            ev_type = str(ev.get("event_type") or ev.get("eventType", "")).upper()
            details = ev.get("details_json") or ev.get("detailsJson") or ev.get("details") or {}
            if isinstance(details, str):
                import json
                try:
                    details = json.loads(details)
                except Exception:
                    details = {}

            if not isinstance(details, dict):
                details = {}
            features["total_event_count"] += 1.0

            # 1. PROCESS features
            if category == "PROCESS":
                proc_name = details.get("processName") or details.get("name")
                if proc_name:
                    unique_processes.add(str(proc_name).lower())

                if ev_type == "PROCESS_STARTED":
                    features["process_start_count"] += 1.0
                elif ev_type == "PROCESS_STOPPED":
                    features["process_stop_count"] += 1.0

            # 2. USB features
            elif category == "USB":
                mount = details.get("mountPoint") or details.get("driveLetter") or details.get("device")
                if mount:
                    unique_usb_mounts.add(str(mount).upper())

                if ev_type == "USB_CONNECTED":
                    features["usb_connect_count"] += 1.0
                elif ev_type == "USB_DISCONNECTED":
                    features["usb_disconnect_count"] += 1.0

            # 3. CLIPBOARD features (format metadata only)
            elif category == "CLIPBOARD":
                features["clipboard_change_count"] += 1.0
                fmt = str(details.get("formatCategory", "")).upper()
                if "TEXT" in fmt:
                    features["clipboard_text_count"] += 1.0
                elif "FILE" in fmt:
                    features["clipboard_files_count"] += 1.0
                elif "IMAGE" in fmt or "BITMAP" in fmt:
                    features["clipboard_image_count"] += 1.0

            # 4. SCREEN RECORDING / SHARING features
            elif category in ("SCREEN_RECORDING", "SCREEN_SHARING"):
                app_name = details.get("applicationName") or details.get("processName")
                if app_name:
                    unique_screen_apps.add(str(app_name).lower())
                features["screen_app_events"] += 1.0

        # Cardinality counts
        features["unique_process_count"] = float(len(unique_processes))
        features["unique_usb_devices"] = float(len(unique_usb_mounts))
        features["screen_app_count"] = float(len(unique_screen_apps))

        # Rates per minute
        mins = float(self.window_size_minutes)
        features["process_start_rate_per_min"] = round(features["process_start_count"] / mins, 4)
        features["clipboard_rate_per_min"] = round(features["clipboard_change_count"] / mins, 4)

        # Temporal features (UTC)
        features["hour_of_day"] = float(window_start.hour)
        features["is_weekend"] = 1.0 if window_start.weekday() >= 5 else 0.0
        features["is_after_hours"] = 1.0 if (window_start.hour < 8 or window_start.hour >= 19) else 0.0

        return validate_feature_dict(features), event_ids
