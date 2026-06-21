-- postgres_setup.sql
-- Run this script to manually initialize the PostgreSQL database schema

CREATE TABLE IF NOT EXISTS exceptions (
    exception_id      TEXT PRIMARY KEY,
    type              TEXT NOT NULL,
    requester         TEXT NOT NULL,
    approver          TEXT NOT NULL,
    justification     TEXT,
    start_date        TEXT NOT NULL,
    end_date          TEXT NOT NULL,
    status            TEXT NOT NULL,
    risk_level        TEXT NOT NULL,
    current_state     TEXT DEFAULT 'ACTIVE',
    risk_score        REAL DEFAULT 0.0,
    age_days          INTEGER DEFAULT 0,
    days_to_expiry    INTEGER DEFAULT 0,
    is_overdue        INTEGER DEFAULT 0,
    renewal_count     INTEGER DEFAULT 0,
    created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS lifecycle_events (
    id                SERIAL PRIMARY KEY,
    exception_id      TEXT NOT NULL,
    from_state        TEXT,
    to_state          TEXT NOT NULL,
    event_type        TEXT NOT NULL,
    performed_by      TEXT,
    notes             TEXT,
    created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (exception_id) REFERENCES exceptions(exception_id)
);

CREATE TABLE IF NOT EXISTS risk_scores (
    id                  SERIAL PRIMARY KEY,
    exception_id        TEXT NOT NULL UNIQUE,
    base_score          REAL DEFAULT 0.0,
    duration_multiplier REAL DEFAULT 1.0,
    accumulation_bonus  REAL DEFAULT 0.0,
    final_score         REAL DEFAULT 0.0,
    anomaly_type        TEXT,
    predicted_anomaly   INTEGER DEFAULT 0,
    severity            TEXT,
    llm_narrative       TEXT,
    llm_recommendation  TEXT,
    scored_at           TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (exception_id) REFERENCES exceptions(exception_id)
);

CREATE TABLE IF NOT EXISTS alerts (
    id                SERIAL PRIMARY KEY,
    exception_id      TEXT NOT NULL,
    alert_type        TEXT NOT NULL,
    severity          TEXT NOT NULL,
    message           TEXT NOT NULL,
    is_resolved       INTEGER DEFAULT 0,
    resolved_at       TEXT,
    created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (exception_id) REFERENCES exceptions(exception_id)
);

CREATE TABLE IF NOT EXISTS audit_log (
    id                SERIAL PRIMARY KEY,
    exception_id      TEXT,
    action            TEXT NOT NULL,
    performed_by      TEXT,
    details           TEXT,
    created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS task_history (
    id                SERIAL PRIMARY KEY,
    task_id           TEXT,
    task_name         TEXT,
    status            TEXT,
    started_at        TIMESTAMP,
    completed_at      TIMESTAMP,
    duration_seconds  REAL,
    error_message     TEXT
);

CREATE INDEX IF NOT EXISTS idx_exceptions_status ON exceptions(status);
CREATE INDEX IF NOT EXISTS idx_exceptions_risk_level ON exceptions(risk_level);
CREATE INDEX IF NOT EXISTS idx_exceptions_end_date ON exceptions(end_date);
CREATE INDEX IF NOT EXISTS idx_alerts_exception_id ON alerts(exception_id);
CREATE INDEX IF NOT EXISTS idx_alerts_is_resolved ON alerts(is_resolved);
