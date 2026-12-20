-- 003: Fact tables in core.
-- Design and reasoning: docs/design/core_schema_design.md, C3-C6.
-- All timestamps are plant local time without a time zone (design Q1).
-- Each *_date column is computed from its timestamp and links to dim_date (Q3).
-- No range checks on sensor values: validation reports those in Topic 1.4 (Q4).

-- One row per machine per hour.
CREATE TABLE core.fact_machine_telemetry (
    machine_key   INTEGER          NOT NULL REFERENCES core.dim_machine (machine_key),
    reading_ts    TIMESTAMP        NOT NULL,
    reading_date  DATE             GENERATED ALWAYS AS (reading_ts::date) STORED
                                   REFERENCES core.dim_date (calendar_date),
    voltage       DOUBLE PRECISION NOT NULL,
    rotation      DOUBLE PRECISION NOT NULL,
    pressure      DOUBLE PRECISION NOT NULL,
    vibration     DOUBLE PRECISION NOT NULL,
    data_source   TEXT             NOT NULL
        CHECK (data_source IN ('public_synthetic', 'public_real', 'project_simulated')),
    PRIMARY KEY (machine_key, reading_ts)
);
COMMENT ON TABLE core.fact_machine_telemetry IS 'Grain: one row per machine per hour.';

-- One row per error code raised on a machine in a given hour.
CREATE TABLE core.fact_machine_error (
    machine_key  INTEGER   NOT NULL REFERENCES core.dim_machine (machine_key),
    error_ts     TIMESTAMP NOT NULL,
    error_date   DATE      GENERATED ALWAYS AS (error_ts::date) STORED
                           REFERENCES core.dim_date (calendar_date),
    error_code   TEXT      NOT NULL CHECK (error_code ~ '^error[0-9]+$'),
    data_source  TEXT      NOT NULL
        CHECK (data_source IN ('public_synthetic', 'public_real', 'project_simulated')),
    PRIMARY KEY (machine_key, error_ts, error_code)
);
COMMENT ON TABLE core.fact_machine_error IS
    'Grain: one row per error code per machine per hour. Errors do not stop the machine.';

-- One row per component replaced on a machine at a given time.
CREATE TABLE core.fact_maintenance (
    machine_key       INTEGER   NOT NULL REFERENCES core.dim_machine (machine_key),
    maintenance_ts    TIMESTAMP NOT NULL,
    maintenance_date  DATE      GENERATED ALWAYS AS (maintenance_ts::date) STORED
                                REFERENCES core.dim_date (calendar_date),
    component_key     INTEGER   NOT NULL REFERENCES core.dim_component (component_key),
    data_source       TEXT      NOT NULL
        CHECK (data_source IN ('public_synthetic', 'public_real', 'project_simulated')),
    PRIMARY KEY (machine_key, maintenance_ts, component_key)
);
COMMENT ON TABLE core.fact_maintenance IS
    'Grain: one row per component replaced per machine per time. Includes 2014 history.';

-- One row per component failure on a machine at a given time.
-- Separate from maintenance because some failures have no maintenance row (design C6).
CREATE TABLE core.fact_machine_failure (
    machine_key    INTEGER   NOT NULL REFERENCES core.dim_machine (machine_key),
    failure_ts     TIMESTAMP NOT NULL,
    failure_date   DATE      GENERATED ALWAYS AS (failure_ts::date) STORED
                             REFERENCES core.dim_date (calendar_date),
    component_key  INTEGER   NOT NULL REFERENCES core.dim_component (component_key),
    data_source    TEXT      NOT NULL
        CHECK (data_source IN ('public_synthetic', 'public_real', 'project_simulated')),
    PRIMARY KEY (machine_key, failure_ts, component_key)
);
COMMENT ON TABLE core.fact_machine_failure IS
    'Grain: one row per component failure per machine per time. Target for Module 5.';
