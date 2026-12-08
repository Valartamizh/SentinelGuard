"""
SentinelGuard Event Repository
Data access layer for retrieving endpoint events, storing feature windows,
persisting baselines, and tracking anomalies using PostgreSQL.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
import json
import logging
from typing import List, Dict, Any, Optional, Tuple
import psycopg2
from psycopg2.extras import RealDictCursor, execute_values
from ..config import DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD

logger = logging.getLogger(__name__)


class EventRepository:

    def __init__(self):
        self._transaction = ContextVar("analysis_transaction", default=None)
        self.conn_params = {
            "dbname": DB_NAME,
            "user": DB_USER,
            "password": DB_PASSWORD,
            "host": DB_HOST,
            "port": DB_PORT
        }

    @contextmanager
    def get_connection(self):
        existing = self._transaction.get()
        if existing is not None:
            yield existing
            return
        conn = psycopg2.connect(**self.conn_params)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @contextmanager
    def analysis_transaction(self):
        """Serialize batch workers and publish baselines, model metadata and checkpoints atomically."""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT pg_advisory_xact_lock(7175405)")
            token = self._transaction.set(conn)
            try:
                yield
            finally:
                self._transaction.reset(token)

    def pending_windows(self, cutoff, version, minutes, limit, device_id=None):
        query = """
            WITH batches AS (
                SELECT e.device_id, d.employee_id,
                       date_bin(%s * interval '1 minute', occurred_at, timestamp '1970-01-01') AS start,
                       count(*) AS events
                FROM endpoint_events e JOIN devices d ON d.id = e.device_id
                WHERE d.status = 'ACTIVE' AND (%s::timestamp IS NULL OR occurred_at >= %s)
                  AND (%s::uuid IS NULL OR e.device_id = %s)
                GROUP BY 1, 2, 3
            )
            SELECT b.* FROM batches b
            LEFT JOIN analysis_checkpoints c ON c.device_id = b.device_id AND c.window_start = b.start
            WHERE b.start + %s * interval '1 minute' <= (now() AT TIME ZONE 'UTC')
              AND (%s::timestamp IS NULL OR b.start >= %s)
              AND (c.event_count IS DISTINCT FROM b.events OR c.model_version IS DISTINCT FROM %s)
            ORDER BY b.start, b.device_id LIMIT %s
        """
        with self.get_connection() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, (minutes, cutoff, cutoff, device_id, device_id, minutes, cutoff, cutoff, version, limit))
            return cur.fetchall()

    def mark_analyzed(self, window, version):
        with self.get_connection() as conn, conn.cursor() as cur:
            cur.execute("""
                INSERT INTO analysis_checkpoints(device_id, window_start, event_count, model_version)
                VALUES (%s, %s, %s, %s) ON CONFLICT (device_id, window_start)
                DO UPDATE SET event_count = excluded.event_count, model_version = excluded.model_version
            """, (window["device_id"], window["window_start"], window["event_count"], version))

    def peer_observations(self, window, policy):
        query = """
            SELECT w.employee_id, e.department_id, w.window_start, w.window_end, w.features_json, w.event_count
            FROM behavioral_feature_windows w JOIN employees e ON e.id = w.employee_id
            WHERE w.employee_id <> %s AND w.event_count > 0 AND w.window_end <= %s
              AND w.window_start >= %s::timestamp - %s * interval '1 day'
              AND w.window_size_minutes = %s AND w.feature_schema_version = %s
              AND (%s OR e.department_id = %s)
        """
        with self.get_connection() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, (window["employee_id"], window["window_start"], window["window_start"],
                                policy["lookbackDays"], window["window_size_minutes"], window["feature_schema_version"],
                                policy["grouping"] == "organization", window["department_id"]))
            return cur.fetchall()

    def save_decision(self, result, peer, policy_id, policy):
        with self.get_connection() as conn, conn.cursor() as cur:
            cur.execute("""
                INSERT INTO window_decisions(window_id,model_version,policy_id,policy,event_count,score,severity,reasons,peer)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING
            """, (result["window_id"], result["model_version"], policy_id, json.dumps(policy),
                  result["event_count"], result["anomaly_score"], result["severity"], json.dumps(result["reasons_json"]),
                  json.dumps(peer)))

    def retire_baselines(self):
        with self.get_connection() as conn, conn.cursor() as cur:
            cur.execute("UPDATE behavioral_baselines SET status = 'STALE' WHERE status <> 'STALE'")

    def get_active_devices(self) -> List[Dict[str, Any]]:
        """Retrieves all devices with their associated employee and department info."""
        query = """
            SELECT d.id AS device_id, d.device_code, d.hostname, d.status AS device_status,
                   e.id AS employee_id, e.employee_code, e.full_name AS employee_name,
                   dep.id AS department_id, dep.name AS department_name
            FROM devices d
            LEFT JOIN employees e ON d.employee_id = e.id
            LEFT JOIN departments dep ON e.department_id = dep.id
            WHERE d.status = 'ACTIVE'
            ORDER BY d.created_at ASC;
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query)
                return [dict(row) for row in cur.fetchall()]

    def get_device_by_id(self, device_id: str) -> Optional[Dict[str, Any]]:
        query = """
            SELECT d.id AS device_id, d.device_code, d.hostname, d.status AS device_status,
                   e.id AS employee_id, e.employee_code, e.full_name AS employee_name,
                   dep.id AS department_id, dep.name AS department_name
            FROM devices d
            LEFT JOIN employees e ON d.employee_id = e.id
            LEFT JOIN departments dep ON e.department_id = dep.id
            WHERE d.id = %s;
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, (device_id,))
                row = cur.fetchone()
                return dict(row) if row else None

    def get_employee_by_id(self, employee_id: str) -> Optional[Dict[str, Any]]:
        query = """
            SELECT e.id AS employee_id, e.employee_code, e.full_name AS employee_name,
                   dep.id AS department_id, dep.name AS department_name
            FROM employees e
            LEFT JOIN departments dep ON e.department_id = dep.id
            WHERE e.id = %s;
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, (employee_id,))
                row = cur.fetchone()
                return dict(row) if row else None

    def get_raw_events_for_device(
        self,
        device_id: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Retrieves raw telemetry events for a specific device."""
        query = """
            SELECT id, event_uuid, device_id, event_type, category, severity,
                   occurred_at, received_at, source, details_json
            FROM endpoint_events
            WHERE device_id = %s
        """
        params = [device_id]
        if start_time:
            query += " AND occurred_at >= %s"
            params.append(start_time)
        if end_time:
            query += " AND occurred_at < %s"
            params.append(end_time)
        query += " ORDER BY occurred_at ASC, id LIMIT %s;"
        params.append(limit)

        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, tuple(params))
                return [dict(row) for row in cur.fetchall()]

    def get_all_events(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 100000
    ) -> List[Dict[str, Any]]:
        """Retrieves raw events across all devices."""
        query = """
            SELECT id, event_uuid, device_id, event_type, category, severity,
                   occurred_at, received_at, source, details_json
            FROM endpoint_events
            WHERE 1=1
        """
        params = []
        if start_time:
            query += " AND occurred_at >= %s"
            params.append(start_time)
        if end_time:
            query += " AND occurred_at <= %s"
            params.append(end_time)
        query += " ORDER BY occurred_at ASC LIMIT %s;"
        params.append(limit)

        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, tuple(params))
                return [dict(row) for row in cur.fetchall()]

    def save_feature_window(self, window: Dict[str, Any]) -> str:
        """Idempotently saves or updates a behavioral feature window."""
        query = """
            INSERT INTO behavioral_feature_windows (
                device_id, employee_id, window_start, window_end,
                window_size_minutes, event_count, feature_schema_version, features_json
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (device_id, window_start, window_end)
            DO UPDATE SET
                event_count = EXCLUDED.event_count,
                features_json = EXCLUDED.features_json
            RETURNING id;
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (
                    window["device_id"],
                    window.get("employee_id"),
                    window["window_start"],
                    window["window_end"],
                    window.get("window_size_minutes", 15),
                    window.get("event_count", 0),
                    window.get("feature_schema_version", "v1.0"),
                    json.dumps(window["features_json"])
                ))
                return str(cur.fetchone()[0])

    def get_feature_windows_for_device(
        self,
        device_id: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 1000
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT id, device_id, employee_id, window_start, window_end,
                   window_size_minutes, event_count, feature_schema_version, features_json
            FROM behavioral_feature_windows
            WHERE device_id = %s
        """
        params = [device_id]
        if start_time:
            query += " AND window_start >= %s"
            params.append(start_time)
        if end_time:
            query += " AND window_end <= %s"
            params.append(end_time)
        query += " ORDER BY window_start DESC, id LIMIT %s;"
        params.append(limit)

        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, tuple(params))
                return [dict(row) for row in cur.fetchall()]

    def get_all_feature_windows(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 10000
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT id, device_id, employee_id, window_start, window_end,
                   window_size_minutes, event_count, feature_schema_version, features_json
            FROM behavioral_feature_windows
            WHERE 1=1
        """
        params = []
        if start_time:
            query += " AND window_start >= %s"
            params.append(start_time)
        if end_time:
            query += " AND window_end <= %s"
            params.append(end_time)
        query += " ORDER BY window_start DESC, id LIMIT %s;"
        params.append(limit)

        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, tuple(params))
                return [dict(row) for row in cur.fetchall()]

    def save_baseline(self, baseline: Dict[str, Any]) -> str:
        """Idempotently saves or updates a behavioral baseline."""
        query = """
            INSERT INTO behavioral_baselines (
                entity_type, entity_id, baseline_version, window_size_minutes,
                sample_count, metrics_json, status, calculated_at, updated_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, NOW(), NOW())
            ON CONFLICT (entity_type, COALESCE(entity_id, '00000000-0000-0000-0000-000000000000'::uuid), window_size_minutes)
            DO UPDATE SET
                sample_count = EXCLUDED.sample_count,
                metrics_json = EXCLUDED.metrics_json,
                status = EXCLUDED.status,
                calculated_at = NOW(),
                updated_at = NOW()
            RETURNING id;
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (
                    baseline["entity_type"],
                    baseline.get("entity_id"),
                    baseline.get("baseline_version", "v1.0"),
                    baseline.get("window_size_minutes", 15),
                    baseline.get("sample_count", 0),
                    json.dumps(baseline["metrics_json"]),
                    baseline.get("status", "ACTIVE")
                ))
                return str(cur.fetchone()[0])

    def get_baseline(
        self,
        entity_type: str,
        entity_id: Optional[str] = None,
        window_size_minutes: int = 15
    ) -> Optional[Dict[str, Any]]:
        query = """
            SELECT id, entity_type, entity_id, baseline_version, window_size_minutes,
                   sample_count, metrics_json, status, calculated_at, updated_at
            FROM behavioral_baselines
            WHERE entity_type = %s AND window_size_minutes = %s AND status <> 'STALE'
        """
        params = [entity_type, window_size_minutes]
        if entity_id:
            query += " AND entity_id = %s;"
            params.append(entity_id)
        else:
            query += " AND entity_id IS NULL;"

        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, tuple(params))
                row = cur.fetchone()
                return dict(row) if row else None

    def save_ai_model(self, model_info: Dict[str, Any]) -> str:
        """Saves AI model training metadata."""
        query = """
            INSERT INTO ai_models (
                model_version, algorithm, status, feature_schema_version,
                training_samples, training_window_start, training_window_end,
                metrics_json, artifact_path, is_active, created_at, trained_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())
            ON CONFLICT (model_version)
            DO UPDATE SET
                status = EXCLUDED.status,
                training_samples = EXCLUDED.training_samples,
                metrics_json = EXCLUDED.metrics_json,
                artifact_path = EXCLUDED.artifact_path,
                is_active = EXCLUDED.is_active,
                trained_at = NOW()
            RETURNING id;
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                if model_info.get("is_active", False):
                    # Deactivate prior active models of same algorithm
                    cur.execute(
                        "UPDATE ai_models SET is_active = FALSE WHERE algorithm = %s;",
                        (model_info.get("algorithm", "ISOLATION_FOREST"),)
                    )

                cur.execute(query, (
                    model_info["model_version"],
                    model_info.get("algorithm", "ISOLATION_FOREST"),
                    model_info.get("status", "READY"),
                    model_info.get("feature_schema_version", "v1.0"),
                    model_info.get("training_samples", 0),
                    model_info.get("training_window_start"),
                    model_info.get("training_window_end"),
                    json.dumps(model_info.get("metrics_json", {})),
                    model_info.get("artifact_path"),
                    model_info.get("is_active", True)
                ))
                return str(cur.fetchone()[0])

    def get_active_ai_model(self, algorithm: str = "ISOLATION_FOREST") -> Optional[Dict[str, Any]]:
        query = """
            SELECT id, model_version, algorithm, status, feature_schema_version,
                   training_samples, training_window_start, training_window_end,
                   metrics_json, artifact_path, is_active, created_at, trained_at
            FROM ai_models
            WHERE algorithm = %s AND is_active = TRUE
            ORDER BY trained_at DESC
            LIMIT 1;
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, (algorithm,))
                row = cur.fetchone()
                return dict(row) if row else None

    def get_all_ai_models(self) -> List[Dict[str, Any]]:
        query = """
            SELECT id, model_version, algorithm, status, feature_schema_version,
                   training_samples, training_window_start, training_window_end,
                   metrics_json, artifact_path, is_active, created_at, trained_at
            FROM ai_models
            ORDER BY created_at DESC;
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query)
                return [dict(row) for row in cur.fetchall()]

    def save_anomaly(self, anomaly: Dict[str, Any], event_ids: List[str] = None) -> str:
        """Idempotently saves a behavioral anomaly record and links related events."""
        query = """
            INSERT INTO behavioral_anomalies (
                device_id, employee_id, window_id, window_start, window_end,
                anomaly_score, classification, severity, detector,
                model_version, confidence_status, status, event_count,
                reasons_json, contributing_factors, detected_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
            ON CONFLICT (device_id, window_start, window_end, detector)
            DO UPDATE SET
                anomaly_score = EXCLUDED.anomaly_score,
                classification = EXCLUDED.classification,
                severity = EXCLUDED.severity,
                reasons_json = EXCLUDED.reasons_json,
                contributing_factors = EXCLUDED.contributing_factors,
                confidence_status = EXCLUDED.confidence_status,
                event_count = EXCLUDED.event_count,
                model_version = EXCLUDED.model_version
            WHERE behavioral_anomalies.status = 'OPEN'
            RETURNING id;
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                # Batch writers hold the analysis lock. Keep the original incident ID
                # even when a later model uses a different detector on the same window.
                detector = anomaly.get("detector", "ISOLATION_FOREST")
                cur.execute("""SELECT id, detector, status FROM behavioral_anomalies
                               WHERE device_id=%s AND window_start=%s AND window_end=%s
                               ORDER BY (detector=%s) DESC, detected_at, id LIMIT 1 FOR UPDATE""",
                            (anomaly["device_id"], anomaly["window_start"], anomaly["window_end"], detector))
                existing = cur.fetchone()
                if existing and existing[2] != "OPEN":
                    return str(existing[0])
                if existing and existing[1] != detector:
                    cur.execute("UPDATE behavioral_anomalies SET detector=%s WHERE id=%s", (detector, existing[0]))
                cur.execute(query, (
                    anomaly["device_id"],
                    anomaly.get("employee_id"),
                    anomaly.get("window_id"),
                    anomaly["window_start"],
                    anomaly["window_end"],
                    anomaly["anomaly_score"],
                    anomaly.get("classification", "NORMAL"),
                    anomaly.get("severity", "INFO"),
                    anomaly.get("detector", "ISOLATION_FOREST"),
                    anomaly.get("model_version"),
                    anomaly.get("confidence_status", "SUFFICIENT_DATA"),
                    anomaly.get("status", "OPEN"),
                    anomaly.get("event_count", 0),
                    json.dumps(anomaly.get("reasons_json", [])),
                    json.dumps(anomaly.get("contributing_factors", {}))
                ))
                row = cur.fetchone()
                if row is None:
                    # A reviewed alert is an audit record. Preserve its score and evidence.
                    cur.execute("""SELECT id FROM behavioral_anomalies WHERE device_id = %s
                                   AND window_start = %s AND window_end = %s AND detector = %s""",
                                (anomaly["device_id"], anomaly["window_start"], anomaly["window_end"],
                                 anomaly.get("detector", "ISOLATION_FOREST")))
                    return str(cur.fetchone()[0])
                anomaly_id = str(row[0])

                # Link source events for drilldown
                if not event_ids and anomaly.get("device_id") and anomaly.get("window_start") and anomaly.get("window_end"):
                    ev_query = """
                        SELECT id FROM endpoint_events 
                        WHERE device_id = %s AND occurred_at >= %s AND occurred_at < %s
                        LIMIT 100;
                    """
                    cur.execute(ev_query, (anomaly["device_id"], anomaly["window_start"], anomaly["window_end"]))
                    event_ids = [str(r[0]) for r in cur.fetchall()]

                if event_ids:
                    link_query = """
                        INSERT INTO anomaly_events (anomaly_id, event_id)
                        VALUES %s
                        ON CONFLICT DO NOTHING;
                    """
                    records = [(anomaly_id, ev_id) for ev_id in event_ids if ev_id]
                    if records:
                        execute_values(cur, link_query, records)

                return anomaly_id

    def get_anomalies(
        self,
        device_id: Optional[str] = None,
        employee_id: Optional[str] = None,
        classification: Optional[str] = None,
        severity: Optional[str] = None,
        detector: Optional[str] = None,
        min_score: Optional[float] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Tuple[List[Dict[str, Any]], int]:
        """Queries anomalies with filtering and total count for pagination."""
        base_query = """
            FROM behavioral_anomalies a
            LEFT JOIN devices d ON a.device_id = d.id
            LEFT JOIN employees e ON a.employee_id = e.id
            LEFT JOIN departments dep ON e.department_id = dep.id
            WHERE 1=1
        """
        params = []
        if device_id:
            base_query += " AND a.device_id = %s"
            params.append(device_id)
        if employee_id:
            base_query += " AND a.employee_id = %s"
            params.append(employee_id)
        if classification:
            base_query += " AND a.classification = %s"
            params.append(classification)
        if severity:
            base_query += " AND a.severity = %s"
            params.append(severity)
        if detector:
            base_query += " AND a.detector = %s"
            params.append(detector)
        if min_score is not None:
            base_query += " AND a.anomaly_score >= %s"
            params.append(min_score)
        if start_date:
            base_query += " AND a.window_start >= %s"
            params.append(start_date)
        if end_date:
            base_query += " AND a.window_end <= %s"
            params.append(end_date)

        count_query = "SELECT COUNT(*) " + base_query
        select_query = f"""
            SELECT a.id, a.device_id, d.device_code, d.hostname,
                   a.employee_id, e.employee_code, e.full_name AS employee_name, dep.name AS department_name,
                   a.window_id, a.window_start, a.window_end, a.anomaly_score,
                   a.classification, a.severity, a.detector, a.model_version,
                   a.confidence_status, a.status, a.event_count,
                   a.reasons_json, a.contributing_factors, a.detected_at
            {base_query}
            ORDER BY a.anomaly_score DESC, a.detected_at DESC
            LIMIT %s OFFSET %s;
        """

        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(count_query, tuple(params))
                total = cur.fetchone()["count"]

                fetch_params = list(params) + [limit, offset]
                cur.execute(select_query, tuple(fetch_params))
                rows = [dict(r) for r in cur.fetchall()]
                return rows, total

    def get_anomaly_by_id(self, anomaly_id: str) -> Optional[Dict[str, Any]]:
        query = """
            SELECT a.id, a.device_id, d.device_code, d.hostname,
                   a.employee_id, e.employee_code, e.full_name AS employee_name, dep.name AS department_name,
                   a.window_id, a.window_start, a.window_end, a.anomaly_score,
                   a.classification, a.severity, a.detector, a.model_version,
                   a.confidence_status, a.status, a.event_count,
                   a.reasons_json, a.contributing_factors, a.detected_at
            FROM behavioral_anomalies a
            LEFT JOIN devices d ON a.device_id = d.id
            LEFT JOIN employees e ON a.employee_id = e.id
            LEFT JOIN departments dep ON e.department_id = dep.id
            WHERE a.id = %s;
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, (anomaly_id,))
                row = cur.fetchone()
                return dict(row) if row else None

    def get_anomaly_events(self, anomaly_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Retrieves the source endpoint events that contributed to an anomaly."""
        query = """
            SELECT e.id, e.event_uuid, e.device_id, e.event_type, e.category, e.severity,
                   e.occurred_at, e.received_at, e.source, e.details_json
            FROM anomaly_events ae
            JOIN endpoint_events e ON ae.event_id = e.id
            WHERE ae.anomaly_id = %s
            ORDER BY e.occurred_at ASC
            LIMIT %s;
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, (anomaly_id, limit))
                return [dict(row) for row in cur.fetchall()]
