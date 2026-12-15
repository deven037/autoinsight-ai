# ADR-002: Layered PostgreSQL schemas with a star schema core

**Status:** Accepted · **Date:** 2026-12-14

## Context
We need storage that supports SQL learning, Power BI, Python analytics, ML and the assistant, while keeping raw data recoverable and data quality visible.

## Decision
- One PostgreSQL database, split into schemas: `raw` (as received), `dq` (quarantine and check results), `core` (clean star schema), `mart` (KPI views), `ml` (models and predictions), `app` (audit log).
- `core` uses a **star schema** (fact and dimension tables) at clearly stated grains.
- Separate database roles with least privilege (owner, ETL, reader, assistant).
- Database changes are written as numbered SQL migration files in `database/migrations/`, run in order.

## Alternatives considered
- **One flat table per CSV:** simplest, but joins get messy, Power BI works poorly with it, and there's no place for quality checks.
- **Fully normalised (3NF) model:** good for transaction systems, but slow and complex for analytics.
- **A migration tool (Alembic, Flyway):** industry practice, but it adds another technology. Plain numbered SQL files teach the same idea. We may revisit this in Module 7.

## Consequences
- We can rebuild `core` from `raw` at any time.
- Power BI gets a clean star model, and DAX becomes simpler.
- The KPI logic is written once in `mart` views and reused everywhere.
