-- 005: raw landing tables and data quality (dq) tables for the ingestion pipeline.
-- Design and reasoning: docs/design/ingestion_pipeline.md.
--
-- raw: every source column is TEXT, exactly as in the file (machines 1-100 for Azure PdM).
--      Each table holds the latest load only; the pipeline replaces it on every run.
-- dq:  one row per pipeline run, check results per rule, and quarantined rows.
--      dq keeps the history of every run.

-- One row per pipeline run of one source (azure_pdm or ai4i).
CREATE TABLE dq.load_run (
    load_id        INTEGER     GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source         TEXT        NOT NULL CHECK (source IN ('azure_pdm', 'ai4i')),
    started_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at    TIMESTAMPTZ,
    status         TEXT        NOT NULL DEFAULT 'running'
        CHECK (status IN ('running', 'succeeded', 'failed')),
    error_message  TEXT,
    CHECK ((status = 'running') = (finished_at IS NULL))
);
COMMENT ON TABLE dq.load_run IS 'Grain: one row per pipeline run of one source.';

-- One row per rule per table per run: how many rows it checked and how many broke it.
CREATE TABLE dq.check_result (
    load_id       INTEGER NOT NULL REFERENCES dq.load_run (load_id),
    table_name    TEXT    NOT NULL,
    rule_name     TEXT    NOT NULL,
    severity      TEXT    NOT NULL CHECK (severity IN ('error', 'warning')),
    rows_checked  INTEGER NOT NULL CHECK (rows_checked >= 0),
    rows_failed   INTEGER NOT NULL CHECK (rows_failed BETWEEN 0 AND rows_checked),
    PRIMARY KEY (load_id, table_name, rule_name)
);
COMMENT ON TABLE  dq.check_result IS 'Grain: one row per rule per table per run.';
COMMENT ON COLUMN dq.check_result.severity IS
    'error: failing rows are quarantined, not loaded. warning: reported only, rows still load.';

-- One row per (source row, broken error-rule). A row that breaks two rules appears twice.
CREATE TABLE dq.quarantine (
    load_id     INTEGER NOT NULL REFERENCES dq.load_run (load_id),
    table_name  TEXT    NOT NULL,
    source_row  INTEGER NOT NULL CHECK (source_row >= 1),
    rule_name   TEXT    NOT NULL,
    row_data    JSONB   NOT NULL,
    PRIMARY KEY (load_id, table_name, source_row, rule_name)
);
COMMENT ON TABLE  dq.quarantine IS 'Rows that broke an error rule, kept with their raw values.';
COMMENT ON COLUMN dq.quarantine.source_row IS 'Data line number in the file (1 = first row after the header).';

-- Raw tables: shared columns first (load_id, source_row), then the file's columns as text.
CREATE TABLE raw.azure_machines (
    load_id     INTEGER NOT NULL REFERENCES dq.load_run (load_id),
    source_row  INTEGER NOT NULL,
    machine_id  TEXT,
    model       TEXT,
    age         TEXT,
    PRIMARY KEY (load_id, source_row)
);

CREATE TABLE raw.azure_telemetry (
    load_id     INTEGER NOT NULL REFERENCES dq.load_run (load_id),
    source_row  INTEGER NOT NULL,
    datetime    TEXT,
    machine_id  TEXT,
    volt        TEXT,
    rotate      TEXT,
    pressure    TEXT,
    vibration   TEXT,
    PRIMARY KEY (load_id, source_row)
);

CREATE TABLE raw.azure_errors (
    load_id     INTEGER NOT NULL REFERENCES dq.load_run (load_id),
    source_row  INTEGER NOT NULL,
    datetime    TEXT,
    machine_id  TEXT,
    error_id    TEXT,
    PRIMARY KEY (load_id, source_row)
);

CREATE TABLE raw.azure_maint (
    load_id     INTEGER NOT NULL REFERENCES dq.load_run (load_id),
    source_row  INTEGER NOT NULL,
    datetime    TEXT,
    machine_id  TEXT,
    comp        TEXT,
    PRIMARY KEY (load_id, source_row)
);

CREATE TABLE raw.azure_failures (
    load_id     INTEGER NOT NULL REFERENCES dq.load_run (load_id),
    source_row  INTEGER NOT NULL,
    datetime    TEXT,
    machine_id  TEXT,
    failure     TEXT,
    PRIMARY KEY (load_id, source_row)
);

CREATE TABLE raw.ai4i (
    load_id                INTEGER NOT NULL REFERENCES dq.load_run (load_id),
    source_row             INTEGER NOT NULL,
    udi                    TEXT,
    product_id             TEXT,
    type                   TEXT,
    air_temperature_k      TEXT,
    process_temperature_k  TEXT,
    rotational_speed_rpm   TEXT,
    torque_nm              TEXT,
    tool_wear_min          TEXT,
    machine_failure        TEXT,
    twf                    TEXT,
    hdf                    TEXT,
    pwf                    TEXT,
    osf                    TEXT,
    rnf                    TEXT,
    PRIMARY KEY (load_id, source_row)
);

COMMENT ON SCHEMA raw IS 'Source files as received (all TEXT), latest load only. Azure PdM: machines 1-100.';
