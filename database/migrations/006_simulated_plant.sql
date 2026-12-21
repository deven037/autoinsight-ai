-- 006: Tables for project-simulated data (production, quality, supply chain).
-- Design and reasoning: docs/design/simulator_design.md.
-- Everything loaded into these tables is labelled 'project_simulated' (ADR-001).

-- The pipeline gains a third source.
ALTER TABLE dq.load_run DROP CONSTRAINT load_run_source_check;
ALTER TABLE dq.load_run ADD CONSTRAINT load_run_source_check
    CHECK (source IN ('azure_pdm', 'ai4i', 'simulator'));

-- ---------------------------------------------------------------- dimensions

-- One row per shift of the day. A fixed plant rule, created here like dim_date.
CREATE TABLE core.dim_shift (
    shift_code       TEXT     PRIMARY KEY CHECK (shift_code IN ('early', 'late', 'night')),
    shift_order      SMALLINT NOT NULL UNIQUE CHECK (shift_order BETWEEN 1 AND 3),
    start_time       TIME     NOT NULL,
    calendar_minutes SMALLINT NOT NULL CHECK (calendar_minutes > 0)
);
COMMENT ON TABLE core.dim_shift IS
    'Grain: one row per shift. A night shift belongs to the date it STARTS on.';
INSERT INTO core.dim_shift VALUES
    ('early', 1, '06:00', 480),
    ('late',  2, '14:00', 480),
    ('night', 3, '22:00', 480);

CREATE TABLE core.dim_line (
    line_key              INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    line_code             TEXT    NOT NULL UNIQUE CHECK (line_code ~ '^L[0-9]{2}$'),
    product_name          TEXT    NOT NULL,
    ideal_cycle_time_min  NUMERIC(6, 3) NOT NULL CHECK (ideal_cycle_time_min > 0),
    data_source           TEXT    NOT NULL
        CHECK (data_source IN ('public_synthetic', 'public_real', 'project_simulated'))
);
COMMENT ON TABLE core.dim_line IS 'Grain: one production line (one product per line).';

-- Which line each machine works on. Its own table, because the machines come from
-- Azure PdM (public_synthetic) while the assignment is ours (project_simulated).
CREATE TABLE core.bridge_machine_line (
    machine_key  INTEGER PRIMARY KEY REFERENCES core.dim_machine (machine_key),
    line_key     INTEGER NOT NULL REFERENCES core.dim_line (line_key),
    data_source  TEXT    NOT NULL
        CHECK (data_source IN ('public_synthetic', 'public_real', 'project_simulated'))
);
COMMENT ON TABLE core.bridge_machine_line IS
    'Grain: one row per machine. A line stops when any of its machines is down.';

CREATE TABLE core.dim_supplier (
    supplier_key   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    supplier_code  TEXT    NOT NULL UNIQUE CHECK (supplier_code ~ '^S[0-9]{2}$'),
    supplier_name  TEXT    NOT NULL,
    data_source    TEXT    NOT NULL
        CHECK (data_source IN ('public_synthetic', 'public_real', 'project_simulated'))
);
COMMENT ON TABLE core.dim_supplier IS 'Grain: one supplier (fictional).';

CREATE TABLE core.dim_material (
    material_key   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    material_code  TEXT    NOT NULL UNIQUE CHECK (material_code ~ '^M[0-9]{2}$'),
    material_name  TEXT    NOT NULL,
    unit           TEXT    NOT NULL,
    unit_cost_eur  NUMERIC(10, 4) NOT NULL CHECK (unit_cost_eur >= 0),
    supplier_key   INTEGER NOT NULL REFERENCES core.dim_supplier (supplier_key),
    data_source    TEXT    NOT NULL
        CHECK (data_source IN ('public_synthetic', 'public_real', 'project_simulated'))
);
COMMENT ON TABLE core.dim_material IS 'Grain: one purchased material; one supplier each.';

-- ---------------------------------------------------------------- facts

-- Everything calculate_oee and the quality KPIs need, per line per shift.
CREATE TABLE core.fact_production_shift (
    line_key                    INTEGER  NOT NULL REFERENCES core.dim_line (line_key),
    production_date             DATE     NOT NULL REFERENCES core.dim_date (calendar_date),
    shift_code                  TEXT     NOT NULL REFERENCES core.dim_shift (shift_code),
    planned_minutes             SMALLINT NOT NULL CHECK (planned_minutes BETWEEN 0 AND 480),
    planned_downtime_minutes    NUMERIC(6, 1) NOT NULL CHECK (planned_downtime_minutes >= 0),
    unplanned_downtime_minutes  NUMERIC(6, 1) NOT NULL CHECK (unplanned_downtime_minutes >= 0),
    ideal_cycle_time_min        NUMERIC(6, 3) NOT NULL CHECK (ideal_cycle_time_min > 0),
    total_count                 INTEGER  NOT NULL CHECK (total_count >= 0),
    good_count                  INTEGER  NOT NULL CHECK (good_count >= 0),
    rework_count                INTEGER  NOT NULL CHECK (rework_count >= 0),
    scrap_count                 INTEGER  NOT NULL CHECK (scrap_count >= 0),
    data_source                 TEXT     NOT NULL
        CHECK (data_source IN ('public_synthetic', 'public_real', 'project_simulated')),
    PRIMARY KEY (line_key, production_date, shift_code),
    CHECK (planned_downtime_minutes + unplanned_downtime_minutes <= planned_minutes),
    CHECK (good_count + rework_count + scrap_count = total_count)
);
COMMENT ON TABLE core.fact_production_shift IS
    'Grain: one line, one shift. good = right first time; good + rework + scrap = total.';
COMMENT ON COLUMN core.fact_production_shift.planned_minutes IS
    'Planned production time: 480 calendar minutes minus a 30-minute break.';

-- One row per purchase order, each delivered once.
CREATE TABLE core.fact_delivery (
    po_number           TEXT    PRIMARY KEY,
    material_key        INTEGER NOT NULL REFERENCES core.dim_material (material_key),
    supplier_key        INTEGER NOT NULL REFERENCES core.dim_supplier (supplier_key),
    order_date          DATE    NOT NULL REFERENCES core.dim_date (calendar_date),
    promised_date       DATE    NOT NULL REFERENCES core.dim_date (calendar_date),
    delivered_date      DATE    NOT NULL REFERENCES core.dim_date (calendar_date),
    quantity_ordered    INTEGER NOT NULL CHECK (quantity_ordered > 0),
    quantity_delivered  INTEGER NOT NULL CHECK (quantity_delivered >= 0),
    quantity_rejected   INTEGER NOT NULL CHECK (quantity_rejected >= 0),
    data_source         TEXT    NOT NULL
        CHECK (data_source IN ('public_synthetic', 'public_real', 'project_simulated')),
    CHECK (promised_date >= order_date),
    CHECK (delivered_date >= order_date),
    CHECK (quantity_rejected <= quantity_delivered)
);
COMMENT ON TABLE core.fact_delivery IS 'Grain: one purchase order and its single delivery.';

-- End-of-day stock per material.
CREATE TABLE core.fact_inventory_daily (
    material_key   INTEGER NOT NULL REFERENCES core.dim_material (material_key),
    inventory_date DATE    NOT NULL REFERENCES core.dim_date (calendar_date),
    received_qty   NUMERIC(14, 2) NOT NULL CHECK (received_qty >= 0),
    consumed_qty   NUMERIC(14, 2) NOT NULL CHECK (consumed_qty >= 0),
    closing_qty    NUMERIC(14, 2) NOT NULL CHECK (closing_qty >= 0),
    data_source    TEXT    NOT NULL
        CHECK (data_source IN ('public_synthetic', 'public_real', 'project_simulated')),
    PRIMARY KEY (material_key, inventory_date)
);
COMMENT ON TABLE core.fact_inventory_daily IS
    'Grain: one material, one day. received = accepted deliveries; consumed by production.';

-- ---------------------------------------------------------------- raw landing tables

CREATE TABLE raw.sim_lines (
    load_id INTEGER NOT NULL REFERENCES dq.load_run (load_id), source_row INTEGER NOT NULL,
    line_code TEXT, product_name TEXT, ideal_cycle_time_min TEXT,
    PRIMARY KEY (load_id, source_row)
);
CREATE TABLE raw.sim_machine_lines (
    load_id INTEGER NOT NULL REFERENCES dq.load_run (load_id), source_row INTEGER NOT NULL,
    machine_id TEXT, line_code TEXT,
    PRIMARY KEY (load_id, source_row)
);
CREATE TABLE raw.sim_suppliers (
    load_id INTEGER NOT NULL REFERENCES dq.load_run (load_id), source_row INTEGER NOT NULL,
    supplier_code TEXT, supplier_name TEXT,
    PRIMARY KEY (load_id, source_row)
);
CREATE TABLE raw.sim_materials (
    load_id INTEGER NOT NULL REFERENCES dq.load_run (load_id), source_row INTEGER NOT NULL,
    material_code TEXT, material_name TEXT, unit TEXT, unit_cost_eur TEXT, supplier_code TEXT,
    PRIMARY KEY (load_id, source_row)
);
CREATE TABLE raw.sim_production (
    load_id INTEGER NOT NULL REFERENCES dq.load_run (load_id), source_row INTEGER NOT NULL,
    line_code TEXT, production_date TEXT, shift_code TEXT, planned_minutes TEXT,
    planned_downtime_minutes TEXT, unplanned_downtime_minutes TEXT, ideal_cycle_time_min TEXT,
    total_count TEXT, good_count TEXT, rework_count TEXT, scrap_count TEXT,
    PRIMARY KEY (load_id, source_row)
);
CREATE TABLE raw.sim_deliveries (
    load_id INTEGER NOT NULL REFERENCES dq.load_run (load_id), source_row INTEGER NOT NULL,
    po_number TEXT, material_code TEXT, supplier_code TEXT, order_date TEXT,
    promised_date TEXT, delivered_date TEXT, quantity_ordered TEXT,
    quantity_delivered TEXT, quantity_rejected TEXT,
    PRIMARY KEY (load_id, source_row)
);
CREATE TABLE raw.sim_inventory (
    load_id INTEGER NOT NULL REFERENCES dq.load_run (load_id), source_row INTEGER NOT NULL,
    material_code TEXT, inventory_date TEXT, received_qty TEXT, consumed_qty TEXT,
    closing_qty TEXT,
    PRIMARY KEY (load_id, source_row)
);
