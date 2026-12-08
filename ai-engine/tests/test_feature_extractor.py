"""
Unit tests for Behavioral Feature Extractor
"""
from datetime import datetime, timezone
import pytest
from src.features.extractor import BehavioralFeatureExtractor
from src.features.feature_schema import FEATURE_COLUMNS


def test_empty_window_extraction():
    extractor = BehavioralFeatureExtractor(window_size_minutes=15)
    w_start = datetime(2026, 10, 15, 14, 0, 0)
    w_end = datetime(2026, 10, 15, 14, 15, 0)

    features, event_ids = extractor.extract_features([], w_start, w_end)

    assert event_ids == []
    assert features["total_event_count"] == 0.0
    assert features["process_start_count"] == 0.0
    assert features["hour_of_day"] == 14.0
    assert features["is_weekend"] == 0.0
    assert features["is_after_hours"] == 0.0  # 14:00 is business hours


def test_process_event_aggregation():
    extractor = BehavioralFeatureExtractor(window_size_minutes=15)
    w_start = datetime(2026, 10, 15, 10, 0, 0)
    w_end = datetime(2026, 10, 15, 10, 15, 0)

    events = [
        {
            "id": "e1",
            "category": "PROCESS",
            "eventType": "PROCESS_STARTED",
            "details": {"processName": "cmd.exe", "pid": 100}
        },
        {
            "id": "e2",
            "category": "PROCESS",
            "eventType": "PROCESS_STARTED",
            "details": {"processName": "powershell.exe", "pid": 101}
        },
        {
            "id": "e3",
            "category": "PROCESS",
            "eventType": "PROCESS_STOPPED",
            "details": {"processName": "cmd.exe", "pid": 100}
        }
    ]

    features, event_ids = extractor.extract_features(events, w_start, w_end)

    assert len(event_ids) == 3
    assert features["total_event_count"] == 3.0
    assert features["process_start_count"] == 2.0
    assert features["process_stop_count"] == 1.0
    assert features["unique_process_count"] == 2.0
    assert features["process_start_rate_per_min"] == round(2.0 / 15.0, 4)


def test_usb_and_clipboard_privacy():
    extractor = BehavioralFeatureExtractor(window_size_minutes=15)
    w_start = datetime(2026, 10, 15, 22, 0, 0)
    w_end = datetime(2026, 10, 15, 22, 15, 0)

    events = [
        {
            "id": "u1",
            "category": "USB",
            "eventType": "USB_CONNECTED",
            "details": {"mountPoint": "E:\\", "deviceCategory": "USB"}
        },
        {
            "id": "c1",
            "category": "CLIPBOARD",
            "eventType": "CLIPBOARD_CHANGED",
            "details": {"formatCategory": "TEXT", "sequenceNumber": 501}
        },
        {
            "id": "c2",
            "category": "CLIPBOARD",
            "eventType": "CLIPBOARD_CHANGED",
            "details": {"formatCategory": "FILES", "sequenceNumber": 502}
        }
    ]

    features, event_ids = extractor.extract_features(events, w_start, w_end)

    assert features["usb_connect_count"] == 1.0
    assert features["unique_usb_devices"] == 1.0
    assert features["clipboard_change_count"] == 2.0
    assert features["clipboard_text_count"] == 1.0
    assert features["clipboard_files_count"] == 1.0
    assert features["is_after_hours"] == 1.0  # 22:00 is after-hours
