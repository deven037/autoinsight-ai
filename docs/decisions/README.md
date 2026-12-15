# Architecture Decision Records (ADRs)

An ADR is a short note recording **one important technical decision**: the context, what we chose, what we rejected, and the consequences. Future you (and any interviewer reading the repo) can see *why* the project looks the way it does.

| # | Decision | Status |
|---|---|---|
| [ADR-001](ADR-001-hybrid-data-strategy.md) | Hybrid data: public datasets plus a documented simulator | Accepted |
| [ADR-002](ADR-002-layered-postgresql-star-schema.md) | Layered PostgreSQL schemas (raw → core → mart) with a star schema | Accepted |
| [ADR-003](ADR-003-ai-assistant-allowlisted-tools.md) | AI assistant uses the Messages API with allow-listed, read-only tools | Accepted |
| [ADR-004](ADR-004-python-project-setup.md) | Python 3.13, src layout, and supporting libraries | Accepted |

**Status values:** Proposed → Accepted (after your approval) → Superseded (when replaced by a later ADR).

Template for new ADRs: Context · Decision · Alternatives considered · Consequences.
