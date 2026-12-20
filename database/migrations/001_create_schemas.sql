-- 001: Create the six schemas (docs/02_technical_architecture.md, section 2.1).
-- A schema is a folder for tables inside the database. Data flows
-- raw -> core -> mart; dq, ml and app hold supporting tables.

CREATE SCHEMA raw;
COMMENT ON SCHEMA raw  IS 'Source files loaded exactly as received, plus load metadata.';

CREATE SCHEMA dq;
COMMENT ON SCHEMA dq   IS 'Data quality: validation results, quarantined rows, DQ reports.';

CREATE SCHEMA core;
COMMENT ON SCHEMA core IS 'Cleaned, typed, related tables (star schema).';

CREATE SCHEMA mart;
COMMENT ON SCHEMA mart IS 'KPI views and aggregates for dashboards and the AI assistant.';

CREATE SCHEMA ml;
COMMENT ON SCHEMA ml   IS 'Model training data, features, predictions and the model registry.';

CREATE SCHEMA app;
COMMENT ON SCHEMA app  IS 'Application tables: assistant audit log and app settings.';
