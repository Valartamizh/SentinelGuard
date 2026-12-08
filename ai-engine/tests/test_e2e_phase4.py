"""
SentinelGuard Phase 4 — End-to-End Integration Test Suite
Validates the complete behavioral analysis pipeline:
 1. Database connectivity and schema integrity
 2. Feature window extraction and privacy guarantees
 3. Statistical baseline calculation and cold-start state handling
 4. Explainable behavioral rules triggering and transparent explanation generation
 5. Composite anomaly detector evaluation
 6. Anomaly persistence and audit event linking (anomaly_events -> endpoint_events)
"""
from datetime import datetime, timezone, timedelta
import uuid
import pytest
from src.data.event_repository import EventRepository
from src.features.extractor import BehavioralFeatureExtractor
from src.features.feature_schema import FEATURE_COLUMNS, get_empty_feature_dict
from src.models.baseline_model import BaselineModel
from src.detection.behavioral_rules import BehavioralRulesEngine
from src.detection.anomaly_detector import CompositeAnomalyDetector


@pytest.fixture(scope="module")
def repo():
    return EventRepository()


def test_e2e_database_and_flyway_schema(repo):
    """Verifies that all Phase 4 tables exist and are accessible."""
    with repo.get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public' 
                  AND table_name IN (
                    'ai_models',
                    'behavioral_feature_windows',
                    'behavioral_baselines',
                    'behavioral_anomalies',
                    'anomaly_events'
                  );
            """)
            tables = {r[0] for r in cur.fetchall()}
            assert "ai_models" in tables
            assert "behavioral_feature_windows" in tables
            assert "behavioral_baselines" in tables
            assert "behavioral_anomalies" in tables
            assert "anomaly_events" in tables


def test_e2e_feature_window_and_zero_content_privacy():
    """Verifies feature extraction extracts only statistical metadata without sensitive payloads."""
    extractor = BehavioralFeatureExtractor(window_size_minutes=15)
    w_start = datetime(2026, 10, 15, 10, 0, 0, tzinfo=timezone.utc)
    w_end = datetime(2026, 10, 15, 10, 15, 0, tzinfo=timezone.utc)

    mock_events = [
        {
            "id": "ev-1",
            "category": "PROCESS",
            "eventType": "PROCESS_STARTED",
            "details": {"processName": "cmd.exe", "pid": 100}
        },
        {
            "id": "ev-2",
            "category": "CLIPBOARD",
            "eventType": "CLIPBOARD_CHANGED",
            "details": {
                "formatCategory": "TEXT",
                "sequenceNumber": 501
                # STRICT PRIVACY: Zero raw clipboard text or hashes stored
            }
        },
        {
            "id": "ev-3",
            "category": "USB",
            "eventType": "USB_CONNECTED",
            "details": {"mountPoint": "E:\\", "deviceCategory": "USB"}
        }
    ]

    features, event_ids = extractor.extract_features(mock_events, w_start, w_end)
    assert len(event_ids) == 3
    assert features["process_start_count"] == 1.0
    assert features["clipboard_change_count"] == 1.0
    assert features["clipboard_text_count"] == 1.0
    assert features["usb_connect_count"] == 1.0
    assert "clipboard_text" not in features
    assert "keystrokes" not in features
    assert len(features) == len(FEATURE_COLUMNS)


def test_e2e_cold_start_handling_insufficient_data():
    """Verifies that an entity with zero or sub-threshold history receives proper cold-start status."""
    # Zero windows -> INSUFFICIENT_DATA
    baseline_empty = BaselineModel.build_baseline("DEVICE", "dev-zero-1", [])
    assert baseline_empty["status"] == "INSUFFICIENT_DATA"
    assert baseline_empty["sample_count"] == 0

    # 4 windows -> LIMITED_HISTORY
    windows_4 = [{"features_json": get_empty_feature_dict()} for _ in range(4)]
    baseline_limited = BaselineModel.build_baseline("DEVICE", "dev-lim-1", windows_4)
    assert baseline_limited["status"] == "LIMITED_HISTORY"
    assert baseline_limited["sample_count"] == 4

    # 10 windows -> ACTIVE
    windows_10 = [{"features_json": get_empty_feature_dict()} for _ in range(10)]
    baseline_active = BaselineModel.build_baseline("DEVICE", "dev-act-1", windows_10)
    assert baseline_active["status"] == "ACTIVE"
    assert baseline_active["sample_count"] == 10


def test_e2e_explainable_rules_burst_detection():
    """Verifies that sudden telemetry bursts trigger transparent deterministic rules."""
    features = get_empty_feature_dict()
    features["process_start_count"] = 45.0  # exceeds burst
    features["usb_connect_count"] = 3.0     # exceeds frequency
    features["clipboard_burst_count"] = 1.0
    features["is_after_hours"] = 1.0
    features["total_event_count"] = 120.0

    metrics = {
        "process_start_count": {"median": 5.0, "scale": 2.0},
        "usb_connect_count": {"median": 0.0, "scale": 1.0}
    }

    triggered = BehavioralRulesEngine.evaluate_rules(features, metrics)
    rule_names = {r["rule_name"] for r in triggered}
    assert "RULE_PROCESS_BURST" in rule_names
    assert "RULE_USB_FREQUENCY" in rule_names


def test_e2e_composite_anomaly_detection_and_explanation():
    """Verifies that composite anomaly detector evaluates feature windows into calibrated scores."""
    detector = CompositeAnomalyDetector(ml_detector=None)
    f = get_empty_feature_dict()
    f["process_start_count"] = 40.0
    f["usb_connect_count"] = 3.0
    f["total_event_count"] = 85.0

    mock_window = {
        "id": str(uuid.uuid4()),
        "device_id": "test-device-uuid-99",
        "employee_id": "test-emp-uuid-99",
        "window_start": datetime.now(timezone.utc) - timedelta(minutes=15),
        "window_end": datetime.now(timezone.utc),
        "window_size_minutes": 15,
        "event_count": 85,
        "features_json": f
    }

    result = detector.analyze_window(mock_window)
    assert result["anomaly_score"] >= 50.0
    assert result["classification"] in ("ANOMALOUS", "SUSPICIOUS")
    assert result["severity"] in ("MEDIUM", "HIGH", "CRITICAL")
    assert len(result["reasons_json"]) > 0


def test_e2e_anomaly_persistence_and_audit_event_linking(repo):
    """Verifies end-to-end saving of anomaly into PostgreSQL and linking to source events."""
    # Roll back this fixture and all repository writes together, even on assertion failure.
    class RollbackFixture(Exception):
        pass
    with pytest.raises(RollbackFixture), repo.analysis_transaction(), repo.get_connection() as conn:
        with conn.cursor() as cur:
            code = uuid.uuid4().hex
            cur.execute("INSERT INTO departments(name) VALUES (%s) RETURNING id", (code,))
            cur.execute("INSERT INTO employees(employee_code,full_name,department_id) VALUES (%s,'Fixture',%s) RETURNING id",
                        (code, cur.fetchone()[0]))
            employee_id = cur.fetchone()[0]
            cur.execute("INSERT INTO devices(device_code,employee_id,hostname) VALUES (%s,%s,'Fixture') RETURNING id",
                        (code, employee_id))
            device_id = cur.fetchone()[0]
            cur.execute("""INSERT INTO endpoint_events(event_uuid,device_id,event_type,category,severity,occurred_at)
                           VALUES (gen_random_uuid(),%s,'USB_CONNECTED','USB','INFO',now() AT TIME ZONE 'UTC')""", (device_id,))
        check_persistence(repo, device_id, employee_id)
        raise RollbackFixture()

def check_persistence(repo, device_id, employee_id):
    # Retrieve real events for device
    raw_events = repo.get_raw_events_for_device(device_id, limit=10)
    assert len(raw_events) > 0
    event_ids = [str(e["id"]) for e in raw_events[:5]]

    now = datetime.now(timezone.utc)
    mock_anomaly = {
        "device_id": device_id,
        "employee_id": employee_id,
        "window_start": now - timedelta(minutes=15),
        "window_end": now,
        "anomaly_score": 88.5,
        "classification": "ANOMALOUS",
        "severity": "HIGH",
        "detector": "BEHAVIORAL_RULE",
        "model_version": "test_v1.0",
        "confidence_status": "SUFFICIENT_DATA",
        "status": "OPEN",
        "event_count": len(event_ids),
        "reasons_json": [
            {
                "type": "BEHAVIORAL_RULE",
                "severity": "HIGH",
                "description": "Integration test rule burst detected."
            }
        ],
        "contributing_factors": {"process": 80.0, "usb": 65.0}
    }

    # Save anomaly with event links
    anomaly_id = repo.save_anomaly(mock_anomaly, event_ids=event_ids)
    assert anomaly_id is not None

    # Retrieve anomaly
    persisted = repo.get_anomaly_by_id(anomaly_id)
    assert persisted is not None
    assert persisted["anomaly_score"] == 88.5
    assert persisted["severity"] == "HIGH"
    changed = {**mock_anomaly, "detector": "HYBRID", "anomaly_score": 76.0}
    assert repo.save_anomaly(changed, event_ids=event_ids) == anomaly_id
    assert repo.get_anomaly_by_id(anomaly_id)["anomaly_score"] == 76.0
    with repo.get_connection() as conn, conn.cursor() as cur:
        cur.execute("UPDATE behavioral_anomalies SET status='DISMISSED' WHERE id=%s", (anomaly_id,))
    assert repo.save_anomaly(mock_anomaly, event_ids=event_ids) == anomaly_id
    reviewed = repo.get_anomaly_by_id(anomaly_id)
    assert reviewed["status"] == "DISMISSED" and reviewed["anomaly_score"] == 76.0

    # Retrieve linked events
    linked_events = repo.get_anomaly_events(anomaly_id)
    assert len(linked_events) == len(event_ids)
    linked_ids = {str(ev["id"]) for ev in linked_events}
    for eid in event_ids:
        assert eid in linked_ids
