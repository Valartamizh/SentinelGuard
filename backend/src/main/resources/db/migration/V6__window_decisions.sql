ALTER TABLE incident_reviews ADD COLUMN note VARCHAR(1000);
CREATE TABLE window_decisions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    window_id UUID NOT NULL REFERENCES behavioral_feature_windows(id),
    model_version VARCHAR(64) NOT NULL,
    policy_id VARCHAR(32) NOT NULL,
    policy JSONB NOT NULL,
    event_count INTEGER NOT NULL,
    score NUMERIC(5,2) NOT NULL CHECK (score BETWEEN 0 AND 100),
    severity VARCHAR(20) NOT NULL,
    reasons JSONB NOT NULL,
    peer JSONB NOT NULL,
    scored_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (window_id, model_version, policy_id, event_count)
);
CREATE INDEX idx_decisions_scored ON window_decisions(scored_at DESC, id DESC);
CREATE INDEX idx_peer_window_lookup ON behavioral_feature_windows(window_end,employee_id);
