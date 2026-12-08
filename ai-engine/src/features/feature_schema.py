"""
SentinelGuard Feature Schema Definition
Version: v1.0
Defines the numerical behavioral features extracted from raw endpoint telemetry windows.
"""
from typing import List, Dict, Any
import numpy as np

FEATURE_SCHEMA_VERSION = "v1.0"

# Ordered list of feature names used for ML model training and inference
FEATURE_COLUMNS: List[str] = [
    # Process features
    "process_start_count",
    "process_stop_count",
    "unique_process_count",
    "process_start_rate_per_min",
    # USB features
    "usb_connect_count",
    "usb_disconnect_count",
    "unique_usb_devices",
    # Clipboard features (privacy-preserving metadata only)
    "clipboard_change_count",
    "clipboard_text_count",
    "clipboard_files_count",
    "clipboard_image_count",
    "clipboard_rate_per_min",
    # Screen application features (presence detection only)
    "screen_app_count",
    "screen_app_events",
    # General & Temporal features
    "total_event_count",
    "hour_of_day",
    "is_weekend",
    "is_after_hours"
]

FEATURE_DESCRIPTIONS: Dict[str, str] = {
    "process_start_count": "Total process execution attempts detected within the window",
    "process_stop_count": "Total process terminations detected within the window",
    "unique_process_count": "Distinct executable process names observed in the window",
    "process_start_rate_per_min": "Rate of process launches per minute",
    "usb_connect_count": "Removable USB storage drive connection events",
    "usb_disconnect_count": "Removable USB storage drive disconnection events",
    "unique_usb_devices": "Distinct removable storage volumes or drive letters observed",
    "clipboard_change_count": "Sequence number increments indicating clipboard modification",
    "clipboard_text_count": "Clipboard updates indicating text or unicode content",
    "clipboard_files_count": "Clipboard updates indicating file handle copies",
    "clipboard_image_count": "Clipboard updates indicating bitmap/image format",
    "clipboard_rate_per_min": "Rate of clipboard operations per minute",
    "screen_app_count": "Distinct screen recording or collaboration applications detected",
    "screen_app_events": "Total lifecycle events for screen recording/sharing applications",
    "total_event_count": "Aggregate volume of all endpoint telemetry events in window",
    "hour_of_day": "Observation window starting hour in UTC (0-23)",
    "is_weekend": "Indicator flag for weekend activity (Saturday/Sunday)",
    "is_after_hours": "Indicator flag for activity outside normal business hours (19:00-08:00 UTC)"
}

CATEGORY_MAP = {
    "process_start_count": "PROCESS",
    "process_stop_count": "PROCESS",
    "unique_process_count": "PROCESS",
    "process_start_rate_per_min": "PROCESS",
    "usb_connect_count": "USB",
    "usb_disconnect_count": "USB",
    "unique_usb_devices": "USB",
    "clipboard_change_count": "CLIPBOARD",
    "clipboard_text_count": "CLIPBOARD",
    "clipboard_files_count": "CLIPBOARD",
    "clipboard_image_count": "CLIPBOARD",
    "clipboard_rate_per_min": "CLIPBOARD",
    "screen_app_count": "SCREEN",
    "screen_app_events": "SCREEN",
    "total_event_count": "GENERAL",
    "hour_of_day": "TEMPORAL",
    "is_weekend": "TEMPORAL",
    "is_after_hours": "TEMPORAL"
}


def get_empty_feature_dict() -> Dict[str, float]:
    """Returns a feature dictionary initialized to zero values."""
    return {col: 0.0 for col in FEATURE_COLUMNS}


def validate_feature_dict(features: Dict[str, Any]) -> Dict[str, float]:
    """
    Validates that all expected features exist and converts values to floats.
    Fills missing features with 0.0 to prevent training or inference crashes.
    """
    validated: Dict[str, float] = {}
    for col in FEATURE_COLUMNS:
        val = features.get(col, 0.0)
        try:
            val_float = float(val)
            if np.isnan(val_float) or np.isinf(val_float):
                val_float = 0.0
            validated[col] = val_float
        except (ValueError, TypeError):
            validated[col] = 0.0
    return validated


def feature_dict_to_vector(features: Dict[str, Any]) -> np.ndarray:
    """Converts a feature dictionary to an ordered 1D numpy array."""
    validated = validate_feature_dict(features)
    return np.array([validated[col] for col in FEATURE_COLUMNS], dtype=np.float64)
