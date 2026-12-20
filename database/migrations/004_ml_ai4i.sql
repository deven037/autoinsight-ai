-- 004: AI4I 2020 observations in the ml schema.
-- Design and reasoning: docs/design/core_schema_design.md, C7 and Q5.
-- Standalone: no machine ID or timestamp links it to the core plant tables.
-- No CHECK tying machine_failure to the mode flags: the source breaks that rule
-- in 27 rows, and the table must hold the data as published (validation reports it).

CREATE TABLE ml.ai4i_observation (
    udi                    INTEGER          PRIMARY KEY,
    product_id             TEXT             NOT NULL UNIQUE,
    quality_variant        TEXT             NOT NULL CHECK (quality_variant IN ('L', 'M', 'H')),
    air_temperature_k      DOUBLE PRECISION NOT NULL,
    process_temperature_k  DOUBLE PRECISION NOT NULL,
    rotational_speed_rpm   INTEGER          NOT NULL,
    torque_nm              DOUBLE PRECISION NOT NULL,
    tool_wear_min          SMALLINT         NOT NULL,
    machine_failure        BOOLEAN          NOT NULL,
    twf                    BOOLEAN          NOT NULL,
    hdf                    BOOLEAN          NOT NULL,
    pwf                    BOOLEAN          NOT NULL,
    osf                    BOOLEAN          NOT NULL,
    rnf                    BOOLEAN          NOT NULL,
    data_source            TEXT             NOT NULL
        CHECK (data_source IN ('public_synthetic', 'public_real', 'project_simulated'))
);
COMMENT ON TABLE  ml.ai4i_observation IS
    'Grain: one row per AI4I 2020 observation (UCI #601, CC BY 4.0).';
COMMENT ON COLUMN ml.ai4i_observation.quality_variant IS 'Source column "Type": L, M or H.';
COMMENT ON COLUMN ml.ai4i_observation.twf IS 'Tool wear failure';
COMMENT ON COLUMN ml.ai4i_observation.hdf IS 'Heat dissipation failure';
COMMENT ON COLUMN ml.ai4i_observation.pwf IS 'Power failure';
COMMENT ON COLUMN ml.ai4i_observation.osf IS 'Overstrain failure';
COMMENT ON COLUMN ml.ai4i_observation.rnf IS 'Random failure';
