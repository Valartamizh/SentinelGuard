"""
SentinelGuard Explainable Behavioral Rules Engine
Detects domain-specific anomalous patterns that complement machine learning:
 - Process execution bursts
 - Abnormal USB mass storage connection rates
 - High-velocity clipboard operation bursts
 - Uncharacteristic screen recording/sharing application presence
 - Off-hours / anomalous temporal activity
"""
from typing import List, Dict, Any, Optional

RULE_SEVERITIES = {
    "RULE_PROCESS_BURST": "MEDIUM",
    "RULE_USB_FREQUENCY": "HIGH",
    "RULE_CLIPBOARD_BURST": "MEDIUM",
    "RULE_SCREEN_APP_UNUSUAL": "HIGH",
    "RULE_OFF_HOURS_ACTIVITY": "LOW"
}


class BehavioralRulesEngine:

    @staticmethod
    def evaluate_rules(
        features: Dict[str, float],
        baseline_metrics: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Evaluates heuristic behavioral rules against an observation window.
        Returns triggered rules with evidence and plain-English descriptions.
        """
        triggered: List[Dict[str, Any]] = []
        metrics = baseline_metrics or {}

        # ── Rule 1: Unusual Process Execution Burst ──────────
        # Process starts >= 15 AND exceeds baseline median + 3*scale
        proc_starts = features.get("process_start_count", 0.0)
        proc_metric = metrics.get("process_start_count", {})
        proc_median = proc_metric.get("median", 0.0)
        proc_scale = proc_metric.get("scale", 1.0)

        if proc_starts >= 15.0 and (proc_starts - proc_median) >= (3.0 * proc_scale):
            triggered.append({
                "rule_name": "RULE_PROCESS_BURST",
                "category": "PROCESS",
                "severity": RULE_SEVERITIES["RULE_PROCESS_BURST"],
                "observed_value": proc_starts,
                "baseline_value": proc_median,
                "feature": "process_start_count",
                "description": (
                    f"Process launch activity ({int(proc_starts)} starts) significantly exceeded "
                    f"the historical baseline median of {proc_median:.1f} starts per window."
                )
            })

        # ── Rule 2: Unusual USB Connection Frequency ─────────
        # USB connections >= 1 AND baseline median is 0, or exceeds baseline median + 2*scale
        usb_connects = features.get("usb_connect_count", 0.0)
        usb_metric = metrics.get("usb_connect_count", {})
        usb_median = usb_metric.get("median", 0.0)
        usb_scale = usb_metric.get("scale", 1.0)

        if usb_connects >= 1.0 and (usb_connects - usb_median) >= max(1.0, 2.0 * usb_scale):
            triggered.append({
                "rule_name": "RULE_USB_FREQUENCY",
                "category": "USB",
                "severity": RULE_SEVERITIES["RULE_USB_FREQUENCY"],
                "observed_value": usb_connects,
                "baseline_value": usb_median,
                "feature": "usb_connect_count",
                "description": (
                    f"Removable storage connection activity ({int(usb_connects)} drives) detected "
                    f"where historical baseline typical usage is {usb_median:.1f}."
                )
            })

        # ── Rule 3: Clipboard Operation Burst ────────────────
        # Clipboard changes >= 10 AND exceeds baseline median + 3*scale
        clip_changes = features.get("clipboard_change_count", 0.0)
        clip_metric = metrics.get("clipboard_change_count", {})
        clip_median = clip_metric.get("median", 0.0)
        clip_scale = clip_metric.get("scale", 1.0)

        if clip_changes >= 10.0 and (clip_changes - clip_median) >= (3.0 * clip_scale):
            triggered.append({
                "rule_name": "RULE_CLIPBOARD_BURST",
                "category": "CLIPBOARD",
                "severity": RULE_SEVERITIES["RULE_CLIPBOARD_BURST"],
                "observed_value": clip_changes,
                "baseline_value": clip_median,
                "feature": "clipboard_change_count",
                "description": (
                    f"High-frequency clipboard modifications ({int(clip_changes)} operations) exceeded "
                    f"the normal baseline rate of {clip_median:.1f}."
                )
            })

        # ── Rule 4: Unusual Screen Recording/Sharing Activity ──
        # Screen apps detected >= 1 where baseline median is 0
        screen_apps = features.get("screen_app_count", 0.0)
        screen_events = features.get("screen_app_events", 0.0)
        screen_metric = metrics.get("screen_app_count", {})
        screen_median = screen_metric.get("median", 0.0)

        if screen_metric and screen_apps >= 1.0 and screen_median == 0.0:
            triggered.append({
                "rule_name": "RULE_SCREEN_APP_UNUSUAL",
                "category": "SCREEN",
                "severity": RULE_SEVERITIES["RULE_SCREEN_APP_UNUSUAL"],
                "observed_value": screen_apps,
                "baseline_value": screen_median,
                "feature": "screen_app_count",
                "description": (
                    f"Screen recording or sharing tool presence detected ({int(screen_apps)} apps, "
                    f"{int(screen_events)} events) on an endpoint with zero baseline history for collaboration tools."
                )
            })

        # ── Rule 5: Unusual Off-Hours Endpoint Activity ──────
        is_after_hours = features.get("is_after_hours", 0.0)
        total_events = features.get("total_event_count", 0.0)
        hour = int(features.get("hour_of_day", 12))

        # Significant activity (> 25 events) during overnight hours (23:00 - 05:00 UTC)
        if is_after_hours and total_events >= 25.0 and (hour >= 23 or hour <= 5):
            triggered.append({
                "rule_name": "RULE_OFF_HOURS_ACTIVITY",
                "category": "TEMPORAL",
                "severity": RULE_SEVERITIES["RULE_OFF_HOURS_ACTIVITY"],
                "observed_value": total_events,
                "baseline_value": 0.0,
                "feature": "total_event_count",
                "description": (
                    f"Elevated endpoint activity ({int(total_events)} events) observed overnight at {hour:02d}:00 UTC, "
                    f"outside established working hours."
                )
            })

        for rule in triggered:
            if rule["feature"] not in metrics or rule["rule_name"] == "RULE_OFF_HOURS_ACTIVITY":
                rule["baseline_value"] = None
                rule["description"] = (
                    f"{rule['feature']} reached {rule['observed_value']:g} in the window, "
                    f"triggering {rule['rule_name']} under the configured review policy."
                )
        return triggered
