CREATE TABLE analysis_checkpoints (
    device_id UUID NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    window_start TIMESTAMP NOT NULL,
    event_count BIGINT NOT NULL,
    model_version VARCHAR(64) NOT NULL,
    PRIMARY KEY (device_id, window_start)
);

CREATE TABLE incident_reviews (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    anomaly_id UUID NOT NULL REFERENCES behavioral_anomalies(id) ON DELETE CASCADE,
    previous_status VARCHAR(32) NOT NULL,
    status VARCHAR(32) NOT NULL,
    reviewer VARCHAR(255) NOT NULL,
    reviewed_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_incident_reviews_anomaly ON incident_reviews(anomaly_id, id);
