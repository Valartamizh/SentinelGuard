"""
Unit tests for Behavioral Rules Engine
"""
import pytest
from src.detection.behavioral_rules import BehavioralRulesEngine
from src.features.feature_schema import get_empty_feature_dict


def test_process_burst_rule():
    f = get_empty_feature_dict()
    f["process_start_count"] = 45.0  # Big burst

    metrics = {
        "process_start_count": {"median": 5.0, "scale": 2.0}
    }

    triggered = BehavioralRulesEngine.evaluate_rules(f, metrics)
    rule_names = [r["rule_name"] for r in triggered]

    assert "RULE_PROCESS_BURST" in rule_names
    rule = next(r for r in triggered if r["rule_name"] == "RULE_PROCESS_BURST")
    assert rule["severity"] == "MEDIUM"
    assert rule["observed_value"] == 45.0
    assert rule["baseline_value"] == 5.0


def test_usb_connection_rule():
    f = get_empty_feature_dict()
    f["usb_connect_count"] = 2.0

    metrics = {
        "usb_connect_count": {"median": 0.0, "scale": 1.0}
    }

    triggered = BehavioralRulesEngine.evaluate_rules(f, metrics)
    rule_names = [r["rule_name"] for r in triggered]

    assert "RULE_USB_FREQUENCY" in rule_names
    rule = next(r for r in triggered if r["rule_name"] == "RULE_USB_FREQUENCY")
    assert rule["severity"] == "HIGH"


def test_screen_app_unusual_rule():
    f = get_empty_feature_dict()
    f["screen_app_count"] = 1.0
    f["screen_app_events"] = 3.0

    metrics = {
        "screen_app_count": {"median": 0.0, "scale": 1.0}
    }

    triggered = BehavioralRulesEngine.evaluate_rules(f, metrics)
    rule_names = [r["rule_name"] for r in triggered]

    assert "RULE_SCREEN_APP_UNUSUAL" in rule_names


def test_off_hours_rule():
    f = get_empty_feature_dict()
    f["total_event_count"] = 50.0
    f["is_after_hours"] = 1.0
    f["hour_of_day"] = 2.0  # 02:00 AM UTC

    triggered = BehavioralRulesEngine.evaluate_rules(f, {})
    rule_names = [r["rule_name"] for r in triggered]

    assert "RULE_OFF_HOURS_ACTIVITY" in rule_names
