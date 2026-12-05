CREATE TABLE IF NOT EXISTS detection_events (
 id BIGSERIAL PRIMARY KEY,
 vehicle_id BIGINT NOT NULL,
 vehicle_type VARCHAR(32) NOT NULL,
 color VARCHAR(32) NOT NULL DEFAULT 'unknown',
 direction VARCHAR(32) NOT NULL,
 confidence DOUBLE PRECISION,
 camera_id VARCHAR(64) NOT NULL DEFAULT 'camera-01',
 event_time TIMESTAMPTZ NOT NULL,
 created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_events_time ON detection_events(event_time DESC);
