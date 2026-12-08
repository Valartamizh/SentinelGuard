"""
SentinelGuard Composite Anomaly Detector
Fuses Machine Learning (Isolation Forest), Statistical Baselines, and Behavioral Rules
into a unified, calibrated risk score, classification, and explainable evidence.
"""
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from ..config import (
    ANALYSIS_POLICY,
    SCORE_THRESHOLD_SUSPICIOUS,
    SCORE_THRESHOLD_ANOMALOUS,
    SCORE_THRESHOLD_CRITICAL
)
from ..models.isolation_forest import IsolationForestDetector
from ..models.baseline_model import BaselineModel
from .behavioral_rules import BehavioralRulesEngine
from .explanation import ExplanationGenerator


class CompositeAnomalyDetector:

    def __init__(
        self,
        ml_detector: Optional[IsolationForestDetector] = None,
        rules_engine: Optional[BehavioralRulesEngine] = None
    ):
        self.ml_detector = ml_detector
        self.rules_engine = rules_engine or BehavioralRulesEngine()
        self.explainer = ExplanationGenerator()

    def analyze_window(
        self,
        window: Dict[str, Any],
        baseline_record: Optional[Dict[str, Any]] = None,
        device_info: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Analyzes a single feature window and returns the anomaly detection result.
        """
        features = window.get("features_json") or window.get("features", {})
        baseline_metrics = baseline_record.get("metrics_json", {}) if baseline_record else {}
        baseline_status = baseline_record.get("status", "INSUFFICIENT_DATA") if baseline_record else "INSUFFICIENT_DATA"

        # 1. Evaluate Behavioral Rules
        triggered_rules = self.rules_engine.evaluate_rules(features, baseline_metrics)

        # 2. Evaluate Isolation Forest ML Model
        ml_score: Optional[float] = None
        ml_available = (
            self.ml_detector is not None and
            self.ml_detector.is_trained and
            baseline_status != "INSUFFICIENT_DATA"
        )

        if ml_available:
            ml_score = self.ml_detector.compute_anomaly_score(features)
        observed_events = window.get("event_count", features.get("total_event_count", 0))
        use_forest_score = ml_score is not None and observed_events >= ANALYSIS_POLICY["forestMinEventsPerWindow"]

        # 3. Fuse Scores & Determine Detector Type
        rule_score = 0.0
        if triggered_rules:
            # Calculate rule severity boost
            max_rule_sev = "LOW"
            for r in triggered_rules:
                if r["severity"] == "HIGH":
                    max_rule_sev = "HIGH"
                elif r["severity"] == "MEDIUM" and max_rule_sev != "HIGH":
                    max_rule_sev = "MEDIUM"

            if max_rule_sev == "HIGH":
                rule_score = 82.0
            elif max_rule_sev == "MEDIUM":
                rule_score = 68.0
            else:
                rule_score = 55.0

        # Composite score calculation
        if use_forest_score and triggered_rules:
            # Weighted fusion: high agreement increases score
            weight = ANALYSIS_POLICY["higherSignalWeight"]
            final_score = max(ml_score, rule_score) * weight + min(ml_score, rule_score) * (1 - weight)
            detector_label = "HYBRID"
        elif use_forest_score:
            final_score = ml_score
            detector_label = "ISOLATION_FOREST"
        elif triggered_rules:
            final_score = rule_score
            detector_label = "BEHAVIORAL_RULE"
        else:
            final_score = 0.0
            detector_label = "STATISTICAL_BASELINE"

        # Cap score in [0.0, 100.0]
        final_score = round(float(min(100.0, max(0.0, final_score))), 2)

        # 4. Classification & Severity
        if final_score >= SCORE_THRESHOLD_ANOMALOUS:
            classification = "ANOMALOUS"
        elif final_score >= SCORE_THRESHOLD_SUSPICIOUS:
            classification = "SUSPICIOUS"
        else:
            classification = "NORMAL"

        if final_score >= SCORE_THRESHOLD_CRITICAL:
            severity = "CRITICAL"
        elif final_score >= SCORE_THRESHOLD_ANOMALOUS:
            severity = "HIGH"
        elif final_score >= SCORE_THRESHOLD_SUSPICIOUS:
            severity = "MEDIUM"
        elif final_score >= 45.0:
            severity = "LOW"
        else:
            severity = "INFO"

        # 5. Explanations
        reasons, contributing_factors = self.explainer.generate_explanations(
            features,
            baseline_metrics,
            triggered_rules,
            ml_score=ml_score if use_forest_score else None
        )
        if ml_score is not None and not use_forest_score:
            reasons.append({
                "type": "LIMITED_OBSERVATIONS", "feature": "total_event_count", "observedValue": observed_events,
                "description": f"Forest score {ml_score:.2f} retained for reference. The window has "
                               f"{observed_events:g} events and requires {ANALYSIS_POLICY['forestMinEventsPerWindow']} "
                               "for the forest to contribute to review priority."
            })

        # Confidence status
        confidence_status = baseline_status if baseline_status in (
            "SUFFICIENT_DATA", "LIMITED_HISTORY", "INSUFFICIENT_DATA"
        ) else "SUFFICIENT_DATA"

        model_version = self.ml_detector.model_version if ml_score is not None else "rules_v1.0"
        reasons.append({
            "type": "SCORE_COMPONENTS", "feature": "review_priority",
            "modelScore": ml_score, "modelScoreUsed": use_forest_score, "ruleScore": rule_score if triggered_rules else None,
            "observedValue": final_score,
            "description": (
                f"Window review priority. Higher-signal weight: {ANALYSIS_POLICY['higherSignalWeight']:.0%}. "
                "A single available signal carries its own score. "
                "This score does not estimate malicious intent."
            )
        })

        # Build consistent anomaly payload
        device_id = window.get("device_id")
        employee_id = window.get("employee_id") or (device_info.get("employee_id") if device_info else None)

        return {
            "device_id": device_id,
            "employee_id": employee_id,
            "window_id": window.get("id"),
            "window_start": window.get("window_start"),
            "window_end": window.get("window_end"),
            "window_size_minutes": window.get("window_size_minutes", 15),
            "anomaly_score": final_score,
            "classification": classification,
            "severity": severity,
            "detector": detector_label,
            "model_version": model_version,
            "confidence_status": confidence_status,
            "status": "OPEN",
            "event_count": window.get("event_count", 0),
            "reasons_json": reasons,
            "contributing_factors": contributing_factors,
            "event_ids": window.get("event_ids", [])
        }
