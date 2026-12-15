-- =====================================================================
-- 000_create_database.sql
-- One-time setup: create the project login and database.
--
-- Run as the PostgreSQL superuser (postgres), from the project folder:
--     psql -U postgres -f database/setup/000_create_database.sql
--
-- No password is stored in this file. You set it interactively at the
-- end (the \password prompt), then put the same password in your .env.
--
-- Safe to re-run: existing objects are left alone.
-- Schemas, tables and the other roles (etl, reader, assistant) are NOT
-- created here: they come in Module 1, Topic 1.3 (schema design).
-- =====================================================================

\set ON_ERROR_STOP on

-- 1. Project owner login (owns the database and, later, its schemas).
SELECT 'CREATE ROLE autoinsight_owner LOGIN'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'autoinsight_owner')
\gexec

-- 2. Project database, owned by that login, UTF-8 encoded.
SELECT 'CREATE DATABASE autoinsight OWNER autoinsight_owner ENCODING ''UTF8'' TEMPLATE template0'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'autoinsight')
\gexec

-- 3. Nobody else may connect by default (least privilege).
REVOKE CONNECT ON DATABASE autoinsight FROM PUBLIC;
GRANT CONNECT ON DATABASE autoinsight TO autoinsight_owner;

-- 4. Set the login's password (you'll be prompted; nothing is echoed).
\echo 'Set a password for autoinsight_owner (store it in your password manager and .env):'
\password autoinsight_owner
