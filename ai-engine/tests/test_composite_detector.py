"""
Unit tests for Composite Anomaly Detector
"""
from datetime import datetime
import pytest
from src.detection.anomaly_detector import CompositeAnomalyDetector
from src.features.feature_schema import get_empty_feature_dict
from src.models.isolation_forest import IsolationForestDetector


def test_detector_with_normal_window():
    detector = CompositeAnomalyDetector()
    f = get_empty_feature_dict()
    f["process_start_count"] = 2.0
    f["total_event_count"] = 5.0

    window = {
        "device_id": "dev-100",
        "features_json": f,
        "event_count": 5,
        "window_start": datetime(2026, 10, 15, 10, 0, 0),
        "window_end": datetime(2026, 10, 15, 10, 15, 0)
    }

    baseline = {
        "status": "ACTIVE",
        "metrics_json": {
            "process_start_count": {"median": 2.0, "scale": 1.0}
        }
    }

    result = detector.analyze_window(window, baseline_record=baseline)

    assert result["classification"] == "NORMAL"
    assert result["severity"] == "INFO"
    assert result["anomaly_score"] < 50.0
    assert result["confidence_status"] == "SUFFICIENT_DATA"


def test_detector_with_rule_burst():
    detector = CompositeAnomalyDetector()
    f = get_empty_feature_dict()
    f["process_start_count"] = 60.0
    f["total_event_count"] = 120.0

    window = {
        "device_id": "dev-200",
        "features_json": f,
        "event_count": 120,
        "window_start": datetime(2026, 10, 15, 10, 0, 0),
        "window_end": datetime(2026, 10, 15, 10, 15, 0)
    }

    baseline = {
        "status": "ACTIVE",
        "metrics_json": {
            "process_start_count": {"median": 5.0, "scale": 2.0}
        }
    }

    result = detector.analyze_window(window, baseline_record=baseline)

    assert result["classification"] in ("SUSPICIOUS", "ANOMALOUS")
    assert result["anomaly_score"] >= 60.0
    assert result["detector"] == "BEHAVIORAL_RULE"
    assert len(result["reasons_json"]) > 0
    assert "PROCESS" in result["contributing_factors"]


def test_detector_insufficient_data():
    detector = CompositeAnomalyDetector()
    f = get_empty_feature_dict()

    window = {
        "device_id": "dev-empty",
        "features_json": f,
        "event_count": 0,
        "window_start": datetime(2026, 10, 15, 10, 0, 0),
        "window_end": datetime(2026, 10, 15, 10, 15, 0)
    }

    baseline = {
        "status": "INSUFFICIENT_DATA",
        "metrics_json": {}
    }

    result = detector.analyze_window(window, baseline_record=baseline)

    assert result["confidence_status"] == "INSUFFICIENT_DATA"
    assert result["classification"] == "NORMAL"
def test_one_observed_event_cannot_create_a_forest_only_alert():
    from unittest.mock import Mock
    forest = Mock(is_trained=True, model_version="singleton-test")
    forest.compute_anomaly_score.return_value = 92.0
    features = {"total_event_count": 1, "process_start_count": 1}
    result = CompositeAnomalyDetector(forest).analyze_window(
        {"features_json": features}, {"metrics_json": {}, "status": "ACTIVE"})
    assert result["anomaly_score"] == 0 and result["classification"] == "NORMAL"
    assert result["reasons_json"][-1]["modelScore"] == 92
    assert any(r["type"] == "LIMITED_OBSERVATIONS" for r in result["reasons_json"])


