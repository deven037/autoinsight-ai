-- 002: Dimension tables in core.
-- Design and reasoning: docs/design/core_schema_design.md, Part B and C1-C2.

-- One row per physical machine in the plant.
CREATE TABLE core.dim_machine (
    machine_key        INTEGER  GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_machine_id  INTEGER  NOT NULL UNIQUE,
    model              TEXT     NOT NULL CHECK (model ~ '^model[0-9]+$'),
    age_years          SMALLINT NOT NULL CHECK (age_years BETWEEN 0 AND 60),
    data_source        TEXT     NOT NULL
        CHECK (data_source IN ('public_synthetic', 'public_real', 'project_simulated'))
);
COMMENT ON TABLE  core.dim_machine IS 'Grain: one row per physical machine.';
COMMENT ON COLUMN core.dim_machine.source_machine_id IS 'machineID in the Azure PdM source.';
COMMENT ON COLUMN core.dim_machine.age_years IS 'Age at the end of the source data, not per reading.';

-- One row per component type (comp1-comp4). Rows are loaded from the data in Topic 1.4.
CREATE TABLE core.dim_component (
    component_key   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    component_code  TEXT    NOT NULL UNIQUE CHECK (component_code ~ '^comp[0-9]+$'),
    data_source     TEXT    NOT NULL
        CHECK (data_source IN ('public_synthetic', 'public_real', 'project_simulated'))
);
COMMENT ON TABLE core.dim_component IS 'Grain: one row per machine component type.';

-- One row per calendar day. Generated here, not loaded, so it has no data_source.
CREATE TABLE core.dim_date (
    calendar_date   DATE     PRIMARY KEY,
    year            SMALLINT NOT NULL,
    quarter         SMALLINT NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    month           SMALLINT NOT NULL CHECK (month BETWEEN 1 AND 12),
    month_name      TEXT     NOT NULL,
    iso_year        SMALLINT NOT NULL,
    iso_week        SMALLINT NOT NULL CHECK (iso_week BETWEEN 1 AND 53),
    day_of_week     SMALLINT NOT NULL CHECK (day_of_week BETWEEN 1 AND 7),
    day_name        TEXT     NOT NULL,
    is_weekend      BOOLEAN  NOT NULL,
    is_working_day  BOOLEAN  NOT NULL
);
COMMENT ON TABLE  core.dim_date IS 'Grain: one row per calendar day, 2014-01-01 to 2016-12-31.';
COMMENT ON COLUMN core.dim_date.day_of_week IS 'ISO: 1 = Monday ... 7 = Sunday.';
COMMENT ON COLUMN core.dim_date.iso_year IS
    'Year that iso_week belongs to. Group weeks by (iso_year, iso_week), never (year, iso_week): '
    '2016-01-01 is in week 53 of ISO year 2015.';
COMMENT ON COLUMN core.dim_date.is_working_day IS 'Monday to Friday. Public holidays not included yet.';

-- Fill the calendar: one row for every day in the range.
-- 'FMMonth' / 'FMDay' give names without padding spaces ("May", not "May      ").
INSERT INTO core.dim_date
SELECT
    d::date,
    EXTRACT(YEAR    FROM d)::smallint,
    EXTRACT(QUARTER FROM d)::smallint,
    EXTRACT(MONTH   FROM d)::smallint,
    to_char(d, 'FMMonth'),
    EXTRACT(ISOYEAR FROM d)::smallint,
    EXTRACT(WEEK    FROM d)::smallint,
    EXTRACT(ISODOW  FROM d)::smallint,
    to_char(d, 'FMDay'),
    EXTRACT(ISODOW  FROM d) IN (6, 7),
    EXTRACT(ISODOW  FROM d) BETWEEN 1 AND 5
FROM generate_series(DATE '2014-01-01', DATE '2016-12-31', INTERVAL '1 day') AS d;
