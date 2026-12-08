"""
SentinelGuard Explainable AI Engine
Generates transparent, factual reasons and contextual evidence for detected anomalies.
Clearly distinguishes statistical baseline deviations from machine learning score attribution.
"""
from typing import List, Dict, Any, Optional, Tuple
from ..features.feature_schema import FEATURE_COLUMNS, FEATURE_DESCRIPTIONS, CATEGORY_MAP


class ExplanationGenerator:

    @staticmethod
    def generate_explanations(
        features: Dict[str, float],
        baseline_metrics: Optional[Dict[str, Any]],
        triggered_rules: List[Dict[str, Any]],
        ml_score: Optional[float] = None
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        Builds explainable reasons and contributing factor summaries.
        Returns:
            (reasons_list, contributing_factors_dict)
        """
        reasons: List[Dict[str, Any]] = []
        category_impacts: Dict[str, float] = {
            "PROCESS": 0.0,
            "USB": 0.0,
            "CLIPBOARD": 0.0,
            "SCREEN": 0.0,
            "TEMPORAL": 0.0
        }

        # 1. Incorporate rule detections as primary explainable reasons
        for rule in triggered_rules:
            cat = rule.get("category", "PROCESS")
            reasons.append({
                "type": "BEHAVIORAL_RULE",
                "feature": rule.get("feature", "unknown"),
                "observedValue": rule.get("observed_value", 0.0),
                "baselineValue": rule.get("baseline_value", 0.0),
                "severity": rule.get("severity", "MEDIUM"),
                "description": rule.get("description", "")
            })
            if cat in category_impacts:
                category_impacts[cat] += 25.0

        # 2. Add top statistical baseline deviations
        if baseline_metrics:
            deviations = []
            for col in FEATURE_COLUMNS:
                if col in ("hour_of_day", "is_weekend", "is_after_hours"):
                    continue
                if col not in baseline_metrics:
                    continue

                observed = float(features.get(col, 0.0))
                metric = baseline_metrics.get(col, {})
                median = metric.get("median", 0.0)
                scale = max(0.5, metric.get("scale", 1.0))

                diff = observed - median
                if diff > 0 and (diff / scale) >= 2.0:
                    deviation_factor = round(diff / scale, 2)
                    cat = CATEGORY_MAP.get(col, "PROCESS")
                    deviations.append((deviation_factor, col, observed, median, cat))

            # Sort by highest deviation factor
            deviations.sort(key=lambda x: x[0], reverse=True)

            # Avoid duplicating features already explained by triggered rules
            existing_rule_features = {r.get("feature") for r in triggered_rules}

            for factor, col, observed, median, cat in deviations[:4]:
                if col not in existing_rule_features:
                    feat_desc = FEATURE_DESCRIPTIONS.get(col, col)
                    reasons.append({
                        "type": "STATISTICAL_DEVIATION",
                        "feature": col,
                        "observedValue": observed,
                        "baselineValue": median,
                        "deviationFactor": factor,
                        "severity": "HIGH" if factor >= 4.0 else "MEDIUM",
                        "description": (
                            f"{feat_desc}: Observed {observed:.1f} compared with "
                            f"baseline median {median:.1f} ({factor:.1f}x deviation)."
                        )
                    })
                    if cat in category_impacts:
                        category_impacts[cat] += min(30.0, factor * 8.0)

        # 3. Add Contextual Machine Learning Attribution Note if high
        if ml_score is not None and ml_score >= 60.0:
            if not reasons:
                reasons.append({
                    "type": "MACHINE_LEARNING",
                    "feature": "composite_telemetry_vector",
                    "observedValue": ml_score,
                    "severity": "HIGH" if ml_score >= 75.0 else "MEDIUM",
                    "description": (
                        f"Isolation Forest identified non-linear multidimensional divergence "
                        f"from baseline telemetry clusters (Anomaly Score: {ml_score:.1f}/100)."
                    )
                })

        # Normalize category impacts to percentage weights
        total_impact = sum(category_impacts.values())
        if total_impact > 0:
            contributing_factors = {
                cat: round((val / total_impact) * 100.0, 1)
                for cat, val in category_impacts.items()
            }
        else:
            contributing_factors = {cat: 0.0 for cat in category_impacts}

        return reasons, contributing_factors
