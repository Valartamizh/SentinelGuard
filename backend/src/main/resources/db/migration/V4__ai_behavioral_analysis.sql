-- ============================================================
-- V4__ai_behavioral_analysis.sql
-- SentinelGuard — Phase 4: AI Behavioral Analysis & Insider Threat Detection
--
-- Adds tables for AI model metadata, behavioral feature windows,
-- statistical baselines, anomaly detection results, and audit mappings.
-- All timestamps stored in UTC (TIMESTAMP without tz).
-- ============================================================

-- ── 1. AI Model Registry & Metadata ─────────────────────────
CREATE TABLE IF NOT EXISTS ai_models (
    id                     UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    model_version          VARCHAR(64)  NOT NULL UNIQUE,
    algorithm              VARCHAR(64)  NOT NULL DEFAULT 'ISOLATION_FOREST',
    status                 VARCHAR(32)  NOT NULL DEFAULT 'NOT_TRAINED'
                                        CHECK (status IN ('NOT_TRAINED', 'INSUFFICIENT_DATA', 'TRAINING', 'READY', 'FAILED', 'STALE')),
    feature_schema_version VARCHAR(32)  NOT NULL DEFAULT 'v1.0',
    training_samples       INT          NOT NULL DEFAULT 0,
    training_window_start  TIMESTAMP,
    training_window_end    TIMESTAMP,
    metrics_json           JSONB        NOT NULL DEFAULT '{}'::jsonb,
    artifact_path          VARCHAR(500),
    is_active              BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at             TIMESTAMP    NOT NULL DEFAULT NOW(),
    trained_at             TIMESTAMP
);
CREATE INDEX idx_ai_models_status   ON ai_models(status);
CREATE INDEX idx_ai_models_active   ON ai_models(is_active);
CREATE INDEX idx_ai_models_version  ON ai_models(model_version);

-- ── 2. Behavioral Feature Windows ────────────────────────────
CREATE TABLE IF NOT EXISTS behavioral_feature_windows (
    id                     UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    device_id              UUID         NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    employee_id            UUID         REFERENCES employees(id) ON DELETE SET NULL,
    window_start           TIMESTAMP    NOT NULL,
    window_end             TIMESTAMP    NOT NULL,
    window_size_minutes    INT          NOT NULL DEFAULT 15,
    event_count            INT          NOT NULL DEFAULT 0,
    feature_schema_version VARCHAR(32)  NOT NULL DEFAULT 'v1.0',
    features_json          JSONB        NOT NULL DEFAULT '{}'::jsonb,
    created_at             TIMESTAMP    NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_device_window UNIQUE (device_id, window_start, window_end)
);
CREATE INDEX idx_feature_windows_device   ON behavioral_feature_windows(device_id);
CREATE INDEX idx_feature_windows_employee ON behavioral_feature_windows(employee_id);
CREATE INDEX idx_feature_windows_time     ON behavioral_feature_windows(window_start DESC);
CREATE INDEX idx_feature_windows_range    ON behavioral_feature_windows(device_id, window_start, window_end);

-- ── 3. Behavioral Baselines ──────────────────────────────────
CREATE TABLE IF NOT EXISTS behavioral_baselines (
    id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    entity_type         VARCHAR(32)  NOT NULL
                                     CHECK (entity_type IN ('DEVICE', 'EMPLOYEE', 'DEPARTMENT', 'GLOBAL')),
    entity_id           UUID,        -- NULL for GLOBAL
    baseline_version    VARCHAR(64)  NOT NULL DEFAULT 'v1.0',
    window_size_minutes INT          NOT NULL DEFAULT 15,
    sample_count        INT          NOT NULL DEFAULT 0,
    metrics_json        JSONB        NOT NULL DEFAULT '{}'::jsonb,
    status              VARCHAR(32)  NOT NULL DEFAULT 'INSUFFICIENT_DATA'
                                     CHECK (status IN ('ACTIVE', 'STALE', 'INSUFFICIENT_DATA', 'LIMITED_HISTORY')),
    calculated_at       TIMESTAMP    NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMP    NOT NULL DEFAULT NOW()
);
CREATE UNIQUE INDEX uq_entity_baseline ON behavioral_baselines(entity_type, COALESCE(entity_id, '00000000-0000-0000-0000-000000000000'::uuid), window_size_minutes);
CREATE INDEX idx_baselines_entity ON behavioral_baselines(entity_type, entity_id);
CREATE INDEX idx_baselines_status ON behavioral_baselines(status);

-- ── 4. Behavioral Anomalies ──────────────────────────────────
CREATE TABLE IF NOT EXISTS behavioral_anomalies (
    id                  UUID          PRIMARY KEY DEFAULT gen_random_uuid(),
    device_id           UUID          NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    employee_id         UUID          REFERENCES employees(id) ON DELETE SET NULL,
    window_id           UUID          REFERENCES behavioral_feature_windows(id) ON DELETE SET NULL,
    window_start        TIMESTAMP     NOT NULL,
    window_end          TIMESTAMP     NOT NULL,
    anomaly_score       NUMERIC(5, 2) NOT NULL,
    classification      VARCHAR(32)   NOT NULL DEFAULT 'NORMAL'
                                      CHECK (classification IN ('NORMAL', 'SUSPICIOUS', 'ANOMALOUS')),
    severity            VARCHAR(20)   NOT NULL DEFAULT 'INFO'
                                      CHECK (severity IN ('INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    detector            VARCHAR(64)   NOT NULL DEFAULT 'ISOLATION_FOREST'
                                      CHECK (detector IN ('ISOLATION_FOREST', 'STATISTICAL_BASELINE', 'BEHAVIORAL_RULE', 'HYBRID')),
    model_version       VARCHAR(64),
    confidence_status   VARCHAR(32)   NOT NULL DEFAULT 'SUFFICIENT_DATA'
                                      CHECK (confidence_status IN ('SUFFICIENT_DATA', 'LIMITED_HISTORY', 'INSUFFICIENT_DATA')),
    status              VARCHAR(32)   NOT NULL DEFAULT 'OPEN'
                                      CHECK (status IN ('OPEN', 'INVESTIGATING', 'DISMISSED', 'CONFIRMED')),
    event_count         INT           NOT NULL DEFAULT 0,
    reasons_json        JSONB         NOT NULL DEFAULT '[]'::jsonb,
    contributing_factors JSONB        NOT NULL DEFAULT '{}'::jsonb,
    detected_at         TIMESTAMP     NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_anomaly_window_detector UNIQUE (device_id, window_start, window_end, detector)
);
CREATE INDEX idx_anomalies_device     ON behavioral_anomalies(device_id);
CREATE INDEX idx_anomalies_employee   ON behavioral_anomalies(employee_id);
CREATE INDEX idx_anomalies_detected   ON behavioral_anomalies(detected_at DESC);
CREATE INDEX idx_anomalies_score      ON behavioral_anomalies(anomaly_score DESC);
CREATE INDEX idx_anomalies_severity   ON behavioral_anomalies(severity);
CREATE INDEX idx_anomalies_class      ON behavioral_anomalies(classification);

-- ── 5. Anomaly to Event Audit Mapping ────────────────────────
CREATE TABLE IF NOT EXISTS anomaly_events (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    anomaly_id   UUID NOT NULL REFERENCES behavioral_anomalies(id) ON DELETE CASCADE,
    event_id     UUID NOT NULL REFERENCES endpoint_events(id) ON DELETE CASCADE,
    CONSTRAINT uq_anomaly_event UNIQUE (anomaly_id, event_id)
);
CREATE INDEX idx_anomaly_events_anomaly ON anomaly_events(anomaly_id);
CREATE INDEX idx_anomaly_events_event   ON anomaly_events(event_id);
