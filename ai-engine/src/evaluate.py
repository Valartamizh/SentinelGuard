"""Offline leave-one-user-out evaluation on labeled, non-overlapping device windows."""
import argparse
import hashlib
import json
import math
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import sklearn
from sklearn.metrics import roc_auc_score
from .config import IF_N_ESTIMATORS, IF_RANDOM_STATE, MIN_SAMPLES_FOR_ISOLATION_FOREST, SCORE_THRESHOLD_SUSPICIOUS
from .detection.anomaly_detector import CompositeAnomalyDetector
from .features.feature_schema import FEATURE_COLUMNS, FEATURE_SCHEMA_VERSION
from .models.baseline_model import BaselineModel
from .models.isolation_forest import IsolationForestDetector


def group_windows(rows):
    groups = defaultdict(list)
    owners = {}
    seen = set()
    for row in rows:
        user, device = row["employee_id"], row["device_id"]
        if not all(isinstance(key, str) and key.strip() == key and key for key in (user, device)):
            raise ValueError("stable employee and device identifiers are required")
        if owners.setdefault(device, user) != user:
            raise ValueError("a device belongs to multiple employees")
        start = datetime.fromisoformat(row["window_start"].replace("Z", "+00:00"))
        if start.tzinfo is None:
            raise ValueError("window_start requires a UTC offset")
        start = start.astimezone(timezone.utc)
        if row.get("window_size_minutes", 15) != 15 or row.get("feature_schema_version", FEATURE_SCHEMA_VERSION) != FEATURE_SCHEMA_VERSION:
            raise ValueError("expected v1.0 features from 15-minute windows")
        if "window_end" in row and datetime.fromisoformat(row["window_end"].replace("Z", "+00:00")) != start + timedelta(minutes=15):
            raise ValueError("window end must be exactly 15 minutes after start")
        key = (device, start)
        if start.minute % 15 or start.second or start.microsecond or key in seen:
            raise ValueError("expected unique, aligned 15-minute device windows")
        seen.add(key)
        if type(row["label"]) is not int or row["label"] not in (0, 1):
            raise ValueError("label must be 0 or 1")
        features = row["features_json"]
        if set(features) != set(FEATURE_COLUMNS) or not all(
            type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in features.values()
        ):
            raise ValueError("expected finite nonnegative v1.0 window measurements")
        groups[user].append({**row, "window_start": start.isoformat()})
    if len(groups) < 2:
        raise ValueError("LOUO requires at least two employees")
    for windows in groups.values():
        windows.sort(key=lambda w: (w["window_start"], w["device_id"]))
    return groups


def summarize(counts):
    tp, fp, fn = (counts[k] for k in ("tp", "fp", "fn"))
    negatives = fp + counts["tn"]
    return {**counts, "falsePositiveRate": fp / negatives if negatives else None,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None}


def evaluate(rows, cutoff=None):
    groups = group_windows(rows)
    if cutoff is not None:
        boundary = datetime.fromisoformat(cutoff.replace("Z", "+00:00"))
        if boundary.tzinfo is None:
            raise ValueError("cutoff requires a UTC offset")
        boundary = boundary.astimezone(timezone.utc)
    folds = []
    pooled = dict.fromkeys(("tp", "tn", "fp", "fn"), 0)
    for held_out in sorted(groups):
        train = [w for user in sorted(groups) if user != held_out for w in groups[user]
                 if w["label"] == 0 and w["features_json"]["total_event_count"] > 0 and
                 (cutoff is None or datetime.fromisoformat(w["window_start"]) + timedelta(minutes=15) <= boundary)]
        if len(train) < MIN_SAMPLES_FOR_ISOLATION_FOREST:
            raise ValueError(f"insufficient training windows after holding out {held_out}")
        baseline = BaselineModel.build_baseline("GLOBAL", None, train)
        forest = IsolationForestDetector()
        forest.train([w["features_json"] for w in train], "louo")
        detector = CompositeAnomalyDetector(forest)
        counts = dict.fromkeys(pooled, 0)
        predictions = []
        for window in groups[held_out]:
            if cutoff is not None and datetime.fromisoformat(window["window_start"]) < boundary:
                continue
            result = detector.analyze_window(window, baseline)
            predicted = result["classification"] != "NORMAL"
            label = window["label"]
            outcome = ("tp" if predicted else "fn") if label else ("fp" if predicted else "tn")
            counts[outcome] += 1
            pooled[outcome] += 1
            predictions.append({"device_id": window["device_id"], "window_start": window["window_start"],
                                "label": label, "score": result["anomaly_score"], "flagged": predicted})
        if not predictions:
            raise ValueError(f"no test windows after cutoff for {held_out}")
        folds.append({"held_out": held_out, "train_windows": len(train), "test_windows": len(predictions),
                      "trainingPeers": len({w["employee_id"] for w in train}),
                      "trainingStart": min(w["window_start"] for w in train),
                      "lastTrainingWindowStart": max(w["window_start"] for w in train),
                      "metrics": summarize(counts), "predictions": predictions})
    macro = {}
    all_predictions = [p for fold in folds for p in fold["predictions"]]
    def auc(predictions):
        labels = [p["label"] for p in predictions]
        return float(roc_auc_score(labels, [p["score"] for p in predictions])) if len(set(labels)) == 2 else None
    for fold in folds:
        fold["metrics"]["rocAuc"] = auc(fold["predictions"])
    for metric in ("precision", "recall", "f1", "falsePositiveRate", "rocAuc"):
        values = [f["metrics"][metric] for f in folds if f["metrics"][metric] is not None]
        macro[metric] = {"mean": sum(values) / len(values) if values else None, "defined_folds": len(values)}
    return {"method": "LOUO", "design": "prospective" if cutoff else "cross-sectional", "cutoff": cutoff,
            "schema": FEATURE_SCHEMA_VERSION, "seed": IF_RANDOM_STATE,
            "n_estimators": IF_N_ESTIMATORS, "sklearn": sklearn.__version__,
            "threshold": SCORE_THRESHOLD_SUSPICIOUS, "folds": folds,
            "pooled": {**summarize(pooled), "rocAuc": auc(all_predictions)}, "macro": macro}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jsonl", type=Path)
    parser.add_argument("--cutoff", help="Train on complete peer windows before this ISO timestamp and evaluate held-out employees afterward")
    args = parser.parse_args()
    source = args.jsonl.read_bytes()
    report = evaluate((json.loads(line) for line in source.splitlines() if line.strip()), cutoff=args.cutoff)
    report["dataset_sha256"] = hashlib.sha256(source).hexdigest()
    print(json.dumps(report, indent=2, allow_nan=False))
