-- H2 tests generate mapped entities with Hibernate. These operational tables are used by JDBC.
CREATE TABLE IF NOT EXISTS analysis_checkpoints (
    device_id UUID NOT NULL, window_start TIMESTAMP NOT NULL, event_count BIGINT NOT NULL,
    model_version VARCHAR(64) NOT NULL, PRIMARY KEY(device_id, window_start)
);
CREATE TABLE IF NOT EXISTS incident_reviews (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, anomaly_id UUID NOT NULL,
    previous_status VARCHAR(32) NOT NULL, status VARCHAR(32) NOT NULL, reviewer VARCHAR(255) NOT NULL, note VARCHAR(1000),
    reviewed_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);
