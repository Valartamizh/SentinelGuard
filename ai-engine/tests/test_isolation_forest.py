"""
Unit tests for Isolation Forest Anomaly Detector
"""
import tempfile
import pytest
import numpy as np
from src.models.isolation_forest import IsolationForestDetector
from src.features.feature_schema import get_empty_feature_dict


def test_minimum_training_data_requirement():
    detector = IsolationForestDetector()
    few_samples = [get_empty_feature_dict() for _ in range(5)]

    with pytest.raises(ValueError, match="Insufficient training samples"):
        detector.train(few_samples, model_version="v_test_fail")


def test_isolation_forest_training_and_score_calibration():
    np.random.seed(42)
    detector = IsolationForestDetector()

    # Generate 30 normal samples (low activity)
    training_samples = []
    for _ in range(30):
        f = get_empty_feature_dict()
        f["process_start_count"] = float(np.random.randint(1, 5))
        f["total_event_count"] = float(np.random.randint(5, 15))
        training_samples.append(f)

    metrics = detector.train(training_samples, model_version="v_test_ok")
    assert detector.is_trained
    assert metrics["training_samples"] == 30

    # Normal sample test
    normal_sample = get_empty_feature_dict()
    normal_sample["process_start_count"] = 3.0
    normal_sample["total_event_count"] = 10.0
    normal_score = detector.compute_anomaly_score(normal_sample)

    # Extreme outlier sample test
    outlier_sample = get_empty_feature_dict()
    outlier_sample["process_start_count"] = 250.0
    outlier_sample["usb_connect_count"] = 10.0
    outlier_sample["clipboard_change_count"] = 150.0
    outlier_sample["total_event_count"] = 500.0
    outlier_score = detector.compute_anomaly_score(outlier_sample)

    assert 0.0 <= normal_score <= 100.0
    assert 0.0 <= outlier_score <= 100.0
    # Higher score strictly represents greater anomaly!
    assert outlier_score > normal_score
    assert outlier_score >= 60.0


def test_model_persistence_and_reloading():
    detector = IsolationForestDetector()
    training_samples = [get_empty_feature_dict() for _ in range(15)]
    detector.train(training_samples, model_version="v_persist_1")

    with tempfile.NamedTemporaryFile(suffix=".joblib", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        detector.save(tmp_path)
        loaded = IsolationForestDetector.load(tmp_path)

        assert loaded.is_trained
        assert loaded.model_version == "v_persist_1"

        # Compare inference outputs
        sample = get_empty_feature_dict()
        sample["process_start_count"] = 12.0
        score_orig = detector.compute_anomaly_score(sample)
        score_loaded = loaded.compute_anomaly_score(sample)

        assert score_orig == score_loaded
    finally:
        import os
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
