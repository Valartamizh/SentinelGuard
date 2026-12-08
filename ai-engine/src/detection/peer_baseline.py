"""Event-time peer comparison, with one median per eligible employee."""
from collections import defaultdict
from datetime import timedelta
from math import isfinite
from statistics import median

from ..config import ANALYSIS_POLICY

FEATURES = ("process_start_count", "usb_connect_count", "clipboard_change_count", "screen_app_events")


def compare(window, observations, policy=ANALYSIS_POLICY):
    end = window["window_start"]
    start = end - timedelta(days=policy["lookbackDays"])
    peer_rows = defaultdict(list)
    for row in observations:
        if not window.get("employee_id") or not row["employee_id"] or str(row["employee_id"]) == str(window["employee_id"]):
            continue
        if not (start <= row["window_start"] < row["window_end"] <= end):
            continue
        if policy["grouping"] == "department" and (
            not window.get("department_id") or row["department_id"] != window["department_id"]
        ):
            continue
        if row["event_count"] > 0 and all(
            type(row["features_json"].get(k)) in (int, float) and isfinite(row["features_json"][k])
            for k in FEATURES
        ):
            peer_rows[str(row["employee_id"])].append(row)
    eligible = [rows for rows in peer_rows.values() if len(rows) >= policy["minWindowsPerPeer"]]
    result = {"status": "INSUFFICIENT_PEERS", "grouping": policy["grouping"], "peerCount": len(eligible),
              "windowCount": sum(map(len, eligible)), "periodStartUtc": start.isoformat(),
              "periodEndUtc": end.isoformat(), "features": []}
    if len(eligible) < policy["minPeers"]:
        return result
    result["status"] = "AVAILABLE"
    for key in FEATURES:
        centers = [median(r["features_json"][key] for r in rows) for rows in eligible]
        center = median(centers)
        mad = median(abs(value - center) for value in centers)
        observed = window["features_json"].get(key)
        if observed is None:
            continue
        z = (observed - center) / max(1, 1.4826 * mad)
        result["features"].append({"feature": key, "observed": observed, "median": center, "mad": mad,
                                   "robustZ": round(z, 3), "unusual": abs(z) >= policy["deviationThreshold"]})
    return result
