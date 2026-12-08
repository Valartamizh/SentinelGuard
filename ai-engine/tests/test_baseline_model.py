"""
Unit tests for Behavioral Baseline Engine
"""
import pytest
from src.models.baseline_model import BaselineModel
from src.features.feature_schema import get_empty_feature_dict


def test_empty_baseline_handling():
    baseline = BaselineModel.build_baseline(
        entity_type="DEVICE",
        entity_id="dev-empty-1",
        feature_windows=[]
    )
    assert baseline["status"] == "INSUFFICIENT_DATA"
    assert baseline["sample_count"] == 0
    assert baseline["metrics_json"] == {}


def test_robust_statistics_and_zero_variance():
    # 10 identical feature windows (zero variance)
    windows = []
    for _ in range(10):
        f = get_empty_feature_dict()
        f["process_start_count"] = 5.0
        windows.append({"features_json": f})

    baseline = BaselineModel.build_baseline(
        entity_type="DEVICE",
        entity_id="dev-const-1",
        feature_windows=windows
    )

    assert baseline["status"] == "ACTIVE"
    assert baseline["sample_count"] == 10

    metrics = baseline["metrics_json"]["process_start_count"]
    assert metrics["median"] == 5.0
    assert metrics["mad"] == 0.0
    # Scale should be protected against division by zero
    assert metrics["scale"] > 0.0

    # Test deviation calculation doesn't throw division-by-zero
    dev_normal = BaselineModel.calculate_feature_deviation(5.0, metrics)
    assert dev_normal["deviation_score"] == 0.0
    assert not dev_normal["is_elevated"]

    dev_high = BaselineModel.calculate_feature_deviation(25.0, metrics)
    assert dev_high["deviation_score"] > 2.0
    assert dev_high["is_elevated"]


def test_cold_start_thresholds():
    # 4 windows -> LIMITED_HISTORY
    windows = [{"features_json": get_empty_feature_dict()} for _ in range(4)]
    baseline = BaselineModel.build_baseline(
        entity_type="DEVICE",
        entity_id="dev-cold-1",
        feature_windows=windows
    )
    assert baseline["status"] == "LIMITED_HISTORY"
