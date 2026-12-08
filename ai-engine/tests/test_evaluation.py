from datetime import datetime
import json
import subprocess
import sys
from unittest.mock import patch

import pytest

from src.evaluate import evaluate, group_windows
from src.features.feature_schema import get_empty_feature_dict
from src.features.window_builder import WindowBuilder
from src.models.isolation_forest import IsolationForestDetector
from src.models.baseline_model import BaselineModel


def samples():
    for user in range(3):
        for hour in range(12):
            features = get_empty_feature_dict()
            features.update(total_event_count=3 + user, hour_of_day=hour,
                            usb_connect_count=3 if hour == 11 else 0)
            yield {"employee_id": str(user), "device_id": f"{user}-{hour % 2}",
                   "window_start": f"2025-01-01T{hour:02}:00:00Z",
                   "label": int(hour == 11), "features_json": features}


def test_fold_isolation_and_determinism():
    rows = list(samples())
    with patch.object(IsolationForestDetector, "train", autospec=True,
                      side_effect=IsolationForestDetector.train) as fit, patch.object(
        BaselineModel, "build_baseline", wraps=BaselineModel.build_baseline
    ) as baseline:
        report = evaluate(rows)
    assert report == evaluate(reversed(rows))
    assert len(report["folds"]) == fit.call_count == baseline.call_count == 3
    for user, fold in enumerate(report["folds"]):
        expected = {3, 4, 5} - {3 + user}
        assert {f["total_event_count"] for f in fit.call_args_list[user].args[1]} == expected
        assert {w["employee_id"] for w in baseline.call_args_list[user].args[2]} == {str(i) for i in range(3) if i != user}
        assert fold["test_windows"] == 12 and fold["train_windows"] == 22
    assert sum(report["pooled"][k] for k in ("tp", "tn", "fp", "fn")) == len(rows)


def test_prospective_louo_excludes_later_peers_and_all_subject_devices():
    rows = list(samples())
    cutoff = "2025-01-01T07:00:00Z"
    with patch.object(BaselineModel, "build_baseline", wraps=BaselineModel.build_baseline) as fit:
        report = evaluate(rows, cutoff=cutoff)
    assert report["design"] == "prospective" and report["cutoff"] == cutoff
    for call, fold in zip(fit.call_args_list, report["folds"], strict=True):
        training = call.args[2]
        assert all(w["employee_id"] != fold["held_out"] for w in training)
        assert max(datetime.fromisoformat(w["window_start"]).hour for w in training) == 6
        assert fold["train_windows"] == 14 and fold["test_windows"] == 5
        assert all(datetime.fromisoformat(p["window_start"]).hour >= 7 for p in fold["predictions"])


@pytest.mark.parametrize("change", [{}, {"employee_id": "another"}, {"window_start": "2025-01-01T00:01:00Z"},
                                    {"label": None}, {"device_id": ""}])
def test_reject_ambiguous_rows(change):
    rows = list(samples())
    with pytest.raises(ValueError):
        group_windows(rows + [{**rows[0], **change}])


def test_database_rows_at_boundary_are_counted_once():
    events = [{"id": str(minute), "occurred_at": datetime(2025, 1, 1, 8, minute),
               "category": "USB", "event_type": "USB_CONNECTED",
               "details_json": {"mountPoint": "E:"}} for minute in (14, 15)]
    windows = WindowBuilder().build_windows_from_events(events, "d", "u")
    assert [w["event_ids"] for w in windows] == [["14"], ["15"]]
    assert all(w["features_json"]["unique_usb_devices"] == w["features_json"]["usb_connect_count"] == 1 for w in windows)


def test_evaluation_cli(tmp_path):
    path = tmp_path / "labeled.jsonl"
    path.write_text("\n".join(json.dumps(row) for row in samples()), encoding="utf-8")
    result = subprocess.run([sys.executable, "-m", "src.evaluate", str(path)], check=True, capture_output=True, text=True)
    report = json.loads(result.stdout)
    assert len(report["dataset_sha256"]) == 64
    assert len(report["folds"]) == 3
    assert sum(fold["test_windows"] for fold in report["folds"]) == 36
